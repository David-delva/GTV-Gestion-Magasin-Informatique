"""Sorties et retours de matériel (règles R1 à R6)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import ColumnElement, Select, and_, func, select, update
from sqlalchemy.orm import Session

from app.core.journal import Operateur
from app.core.errors import ErreurMetier, Introuvable
from app.bases import utcnow
from app.magasin.models import Emprunteur, Materiel, Mouvement
from app.magasin.schemas import MouvementOut, RetourIn, SortieIn
from app.core.commun import debut_jour_utc, fin_jour_utc, fuseau_local, paginer
from app.magasin.services.journal import journaliser
from app.core.commun import appliquer_tri

TOLERANCE_FUTUR = timedelta(minutes=1)
ANTERIORITE_MAX = timedelta(days=90)

LIBELLES_ETAT = {
    "disponible": "disponible",
    "en_pret": "déjà en prêt",
    "en_reparation": "en réparation",
    "hors_service": "hors service",
}


# ---------- Conditions calculées (R6 : jamais stocké) ----------
def condition_en_cours() -> ColumnElement[bool]:
    return and_(Mouvement.type_mouvement == "SORTIE", Mouvement.date_retour_effective.is_(None))


def condition_en_retard(maintenant: datetime) -> ColumnElement[bool]:
    return and_(condition_en_cours(), Mouvement.date_retour_prevue < maintenant)


def est_en_cours(m: Mouvement) -> bool:
    return m.type_mouvement == "SORTIE" and m.date_retour_effective is None


def est_en_retard(m: Mouvement, maintenant: datetime | None = None) -> bool:
    maintenant = maintenant or utcnow()
    return est_en_cours(m) and m.date_retour_prevue is not None and m.date_retour_prevue < maintenant


def vers_out(m: Mouvement, maintenant: datetime | None = None) -> MouvementOut:
    maintenant = maintenant or utcnow()
    return MouvementOut(
        id=m.id,
        materiel_id=m.materiel_id,
        materiel_reference=m.materiel.reference,
        materiel_designation=m.materiel.designation,
        materiel_code_barre=m.materiel.code_barre,
        emprunteur_id=m.emprunteur_id,
        emprunteur_nom=m.emprunteur.nom_complet,
        emprunteur_service=m.emprunteur.service,
        emprunteur_telephone=m.emprunteur.telephone,
        type_mouvement=m.type_mouvement,  # type: ignore[arg-type]
        date_mouvement=m.date_mouvement,
        motif=m.motif,
        etat_sortie=m.etat_sortie,
        etat_retour=m.etat_retour,
        date_retour_prevue=m.date_retour_prevue,
        date_retour_effective=m.date_retour_effective,
        remarque=m.remarque,
        valide_par=m.valide_par,
        en_cours=est_en_cours(m),
        en_retard=est_en_retard(m, maintenant),
    )


def vers_out_liste(mouvements: list[Mouvement]) -> list[MouvementOut]:
    maintenant = utcnow()
    return [vers_out(m, maintenant) for m in mouvements]


# ---------- Écritures ----------
def enregistrer_sortie(db: Session, data: SortieIn, operateur: Operateur) -> MouvementOut:
    """R1-R3 : sortie atomique, uniquement si le matériel est disponible."""
    materiel = db.get(Materiel, data.materiel_id)
    if materiel is None:
        raise Introuvable("Matériel introuvable.")
    emprunteur = db.get(Emprunteur, data.emprunteur_id)
    if emprunteur is None:
        raise Introuvable("Emprunteur introuvable.")
    if not emprunteur.actif:
        raise ErreurMetier("Cet emprunteur est désactivé : impossible de lui prêter du matériel.")

    maintenant = utcnow()
    date_prevue = data.date_retour_prevue
    if date_prevue.tzinfo is None:
        raise ErreurMetier("La date de retour prévue doit préciser le fuseau horaire.")
    date_sortie = maintenant
    a_posteriori = False
    if data.date_sortie is not None:
        if data.date_sortie.tzinfo is None:
            raise ErreurMetier("La date de sortie doit préciser le fuseau horaire.")
        if data.date_sortie > maintenant + TOLERANCE_FUTUR:
            raise ErreurMetier("La date de sortie ne peut pas être dans le futur.")
        if data.date_sortie < maintenant - ANTERIORITE_MAX:
            raise ErreurMetier("La date de sortie ne peut pas remonter à plus de 90 jours.")
        if data.date_sortie < maintenant - TOLERANCE_FUTUR:
            a_posteriori = True
            date_sortie = data.date_sortie
    if date_prevue <= date_sortie:
        raise ErreurMetier("La date de retour prévue doit être postérieure à la date de sortie.")
    if a_posteriori:
        dernier_retour = db.scalar(
            select(func.max(Mouvement.date_retour_effective)).where(Mouvement.materiel_id == data.materiel_id)
        )
        if dernier_retour is not None and dernier_retour.replace(tzinfo=None) > date_sortie.astimezone(
            timezone.utc
        ).replace(tzinfo=None):
            raise ErreurMetier(
                "La date de sortie est antérieure au dernier retour de ce matériel "
                f"({dernier_retour.replace(tzinfo=timezone.utc).astimezone(fuseau_local()):%d/%m/%Y %H:%M})."
            )

    # Matériel réservé par un autre emprunteur sur la période du prêt : refusé
    from app.magasin.services.reservations import garde_sortie

    garde_sortie(db, materiel, data.emprunteur_id, date_sortie, date_prevue)

    try:
        # R1 : garde atomique (pas de SELECT FOR UPDATE en SQLite)
        resultat = db.execute(
            update(Materiel)
            .where(Materiel.id == data.materiel_id, Materiel.etat == "disponible")
            .values(etat="en_pret")
            .execution_options(synchronize_session=False)
        )
        if resultat.rowcount != 1:  # type: ignore[attr-defined]
            db.rollback()
            db.refresh(materiel)
            libelle = LIBELLES_ETAT.get(materiel.etat, materiel.etat)
            raise ErreurMetier(f"Sortie impossible : le matériel « {materiel.reference} » est {libelle}.")

        mouvement = Mouvement(
            materiel_id=data.materiel_id,
            emprunteur_id=data.emprunteur_id,
            type_mouvement="SORTIE",
            date_mouvement=date_sortie,
            motif=data.motif,
            etat_sortie=data.etat_sortie,
            date_retour_prevue=date_prevue,
            remarque=data.remarque,
            valide_par=operateur.nom_complet,  # R2
        )
        db.add(mouvement)
        db.flush()
        details: dict[str, object] = {
            "reference": materiel.reference,
            "emprunteur": emprunteur.nom_complet,
            "motif": data.motif,
            "retour_prevu": date_prevue.astimezone(fuseau_local()).strftime("%d/%m/%Y %H:%M"),
        }
        if a_posteriori:
            details["saisie"] = "a posteriori"
            details["date_sortie"] = date_sortie.astimezone(fuseau_local()).strftime("%d/%m/%Y %H:%M")
        journaliser(db, operateur, "SORTIE", "mouvement", mouvement.id, details)
        db.commit()  # R2 : une seule transaction (mouvement + état + journal)
    except ErreurMetier:
        raise
    except Exception:
        db.rollback()
        raise
    db.refresh(materiel)
    db.refresh(mouvement)
    return vers_out(mouvement)


def enregistrer_retour(
    db: Session, mouvement_id: int, data: RetourIn, operateur: Operateur | None = None
) -> MouvementOut:
    """R4-R5 : clôture d'un prêt en cours et mise à jour de l'état du matériel."""
    mouvement = db.get(Mouvement, mouvement_id)
    if mouvement is None:
        raise Introuvable("Mouvement introuvable.")
    if not est_en_cours(mouvement):
        raise ErreurMetier("Retour impossible : ce prêt est déjà clôturé.")

    maintenant = utcnow()
    nouvel_etat = "disponible" if data.etat_retour == "bon" else "en_reparation"
    # La remarque de retour complète celle de la sortie (elle ne l'efface pas).
    remarque = mouvement.remarque
    if data.remarque:
        remarque = f"{remarque}\nRetour : {data.remarque}" if remarque else f"Retour : {data.remarque}"
    try:
        resultat = db.execute(
            update(Mouvement)
            .where(Mouvement.id == mouvement_id, Mouvement.date_retour_effective.is_(None))
            .values(date_retour_effective=maintenant, etat_retour=data.etat_retour, remarque=remarque)
            .execution_options(synchronize_session=False)
        )
        if resultat.rowcount != 1:  # type: ignore[attr-defined]
            db.rollback()
            raise ErreurMetier("Retour impossible : ce prêt est déjà clôturé.")
        db.execute(
            update(Materiel)
            .where(Materiel.id == mouvement.materiel_id)
            .values(etat=nouvel_etat)
            .execution_options(synchronize_session=False)
        )
        journaliser(
            db, operateur, "RETOUR", "mouvement", mouvement_id,
            {
                "reference": mouvement.materiel.reference,
                "emprunteur": mouvement.emprunteur.nom_complet,
                "etat_retour": data.etat_retour,
                "nouvel_etat": nouvel_etat,
            },
        )
        db.commit()
    except ErreurMetier:
        raise
    except Exception:
        db.rollback()
        raise
    db.expire_all()
    mouvement = db.get(Mouvement, mouvement_id)
    assert mouvement is not None
    return vers_out(mouvement)


# ---------- Lectures ----------
def _base() -> Select[tuple[Mouvement]]:
    return select(Mouvement)


def get(db: Session, mouvement_id: int) -> MouvementOut:
    mouvement = db.get(Mouvement, mouvement_id)
    if mouvement is None:
        raise Introuvable("Mouvement introuvable.")
    return vers_out(mouvement)


def requete_filtree(
    *,
    materiel_id: int | None = None,
    emprunteur_id: int | None = None,
    en_cours: bool | None = None,
    en_retard: bool | None = None,
    date_debut: date | None = None,
    date_fin: date | None = None,
    maintenant: datetime | None = None,
) -> Select[tuple[Mouvement]]:
    """Requête des listes (écran et export Excel) : mêmes filtres, même tri."""
    maintenant = maintenant or utcnow()
    requete = _base()
    if materiel_id is not None:
        requete = requete.where(Mouvement.materiel_id == materiel_id)
    if emprunteur_id is not None:
        requete = requete.where(Mouvement.emprunteur_id == emprunteur_id)
    if en_cours is True:
        requete = requete.where(condition_en_cours())
    elif en_cours is False:
        requete = requete.where(~condition_en_cours())
    if en_retard is True:
        requete = requete.where(condition_en_retard(maintenant))
    elif en_retard is False:
        requete = requete.where(~condition_en_retard(maintenant))
    if date_debut is not None:
        requete = requete.where(Mouvement.date_mouvement >= debut_jour_utc(date_debut))
    if date_fin is not None:
        requete = requete.where(Mouvement.date_mouvement < fin_jour_utc(date_fin))
    if date_debut and date_fin and date_debut > date_fin:
        raise ErreurMetier("La date de début doit précéder la date de fin.")
    return requete.order_by(Mouvement.date_mouvement.desc(), Mouvement.id.desc())


COLONNES_TRI = {
    "id": Mouvement.id,
    "date_mouvement": Mouvement.date_mouvement,
    "materiel": select(Materiel.reference).where(Materiel.id == Mouvement.materiel_id).scalar_subquery(),
    "emprunteur": select(func.lower(Emprunteur.nom_complet))
    .where(Emprunteur.id == Mouvement.emprunteur_id).scalar_subquery(),
    "motif": func.lower(Mouvement.motif),
    "date_retour_prevue": Mouvement.date_retour_prevue,
    "date_retour_effective": Mouvement.date_retour_effective,
}


def lister(
    db: Session,
    *,
    materiel_id: int | None = None,
    emprunteur_id: int | None = None,
    en_cours: bool | None = None,
    en_retard: bool | None = None,
    date_debut: date | None = None,
    date_fin: date | None = None,
    tri: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[MouvementOut], int, int, int]:
    maintenant = utcnow()
    requete = requete_filtree(
        materiel_id=materiel_id,
        emprunteur_id=emprunteur_id,
        en_cours=en_cours,
        en_retard=en_retard,
        date_debut=date_debut,
        date_fin=date_fin,
        maintenant=maintenant,
    )
    requete = appliquer_tri(requete, tri, COLONNES_TRI)
    items, total, page, page_size = paginer(db, requete, page, page_size)
    return [vers_out(m, maintenant) for m in items], total, page, page_size


def en_cours(db: Session) -> list[MouvementOut]:
    requete = _base().where(condition_en_cours()).order_by(Mouvement.date_retour_prevue.asc())
    return vers_out_liste(list(db.scalars(requete).unique()))


def retards(db: Session) -> list[MouvementOut]:
    requete = _base().where(condition_en_retard(utcnow())).order_by(Mouvement.date_retour_prevue.asc())
    return vers_out_liste(list(db.scalars(requete).unique()))


def mouvement_en_cours_du_materiel(db: Session, materiel_id: int) -> Mouvement | None:
    return db.scalar(
        _base()
        .where(Mouvement.materiel_id == materiel_id, condition_en_cours())
        .order_by(Mouvement.date_mouvement.desc())
        .limit(1)
    )


def derniers_du_materiel(db: Session, materiel_id: int, limite: int = 10) -> list[Mouvement]:
    return list(
        db.scalars(
            _base()
            .where(Mouvement.materiel_id == materiel_id)
            .order_by(Mouvement.date_mouvement.desc(), Mouvement.id.desc())
            .limit(limite)
        ).unique()
    )
