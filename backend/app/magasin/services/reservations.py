"""Réservations de matériel et planning du Magasin.

Une réservation bloque un ou plusieurs matériels pour un emprunteur sur une période (tournage, émission).
Règles :
- deux réservations confirmées ne peuvent pas se chevaucher sur un même matériel (des périodes qui se
  touchent sont acceptées : l'une finit quand l'autre commence) ;
- un matériel en réparation ou hors service ne peut pas être réservé ;
- un matériel en prêt dont le retour est prévu après le début de la réservation (ou en retard) donne un
  avertissement, sans bloquer ;
- « honorer » sort le matériel en réutilisant la sortie normale (mêmes gardes, même journal), avec un
  retour prévu à la fin de la réservation ;
- une sortie ordinaire d'un matériel réservé par un autre emprunteur sur la période est refusée ;
- « non honorée » n'est jamais stocké : confirmée, rien de sorti, début dépassé de 24 h.
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, timedelta

from sqlalchemy import Select, and_, exists, func, or_, select
from sqlalchemy.orm import Session

from app.bases import utcnow
from app.core.commun import (
    appliquer_tri,
    aujourd_hui_local,
    debut_jour_utc,
    fin_jour_utc,
    fuseau_local,
    paginer,
)
from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur
from app.magasin.models import Categorie, Emprunteur, Materiel, Mouvement, Reservation, ReservationLigne
from app.magasin.schemas import (
    DisponibiliteOut,
    ErreurLigne,
    HonorerIn,
    HonorerOut,
    PlanningBarre,
    PlanningMateriel,
    PlanningOut,
    ReservationIn,
    ReservationLigneOut,
    ReservationOut,
    SortieIn,
)
from app.magasin.services import mouvements as svc_mouvements
from app.magasin.services.journal import journaliser

DELAI_NON_HONOREE = timedelta(hours=24)
# Une réservation peut être honorée (préparée et sortie) jusqu'à 2 jours avant son début
AVANCE_HONORER = timedelta(days=2)
DUREE_MAX = timedelta(days=90)
PLANNING_JOURS_MAX = 62
PLANNING_MATERIELS_MAX = 400

COLONNES_TRI = {
    "numero": Reservation.numero,
    "date_debut": Reservation.date_debut,
    "date_fin": Reservation.date_fin,
    "statut": Reservation.statut,
    "motif": func.lower(Reservation.motif),
    "emprunteur": select(func.lower(Emprunteur.nom_complet))
    .where(Emprunteur.id == Reservation.emprunteur_id)
    .scalar_subquery(),
    "created_at": Reservation.created_at,
}


# ---------- Outils ----------
def _local(d: datetime) -> str:
    return d.astimezone(fuseau_local()).strftime("%d/%m/%Y %H:%M")


def _periode(debut: datetime, fin: datetime) -> str:
    return f"du {_local(debut)} au {_local(fin)}"


def est_non_honoree(r: Reservation, maintenant: datetime | None = None) -> bool:
    maintenant = maintenant or utcnow()
    return (
        r.statut == "confirmee"
        and not any(ligne.mouvement_id for ligne in r.lignes)
        and r.date_debut + DELAI_NON_HONOREE < maintenant
    )


def statut_calcule(r: Reservation, maintenant: datetime | None = None) -> str:
    return "non_honoree" if est_non_honoree(r, maintenant) else r.statut


def condition_non_honoree(maintenant: datetime):  # type: ignore[no-untyped-def]
    return and_(
        Reservation.statut == "confirmee",
        Reservation.date_debut < maintenant - DELAI_NON_HONOREE,
        ~exists().where(ReservationLigne.reservation_id == Reservation.id, ReservationLigne.mouvement_id.is_not(None)),
    )


def vers_out(r: Reservation, avertissements: list[str] | None = None) -> ReservationOut:
    lignes = [
        ReservationLigneOut(
            id=ligne.id,
            materiel_id=ligne.materiel_id,
            reference=ligne.materiel.reference,
            designation=ligne.materiel.designation,
            categorie=ligne.materiel.categorie.nom if ligne.materiel.categorie else None,
            emplacement=ligne.materiel.emplacement,
            etat=ligne.materiel.etat,
            code_barre=ligne.materiel.code_barre,
            mouvement_id=ligne.mouvement_id,
        )
        for ligne in r.lignes
    ]
    return ReservationOut(
        id=r.id,
        numero=r.numero,
        emprunteur_id=r.emprunteur_id,
        emprunteur_nom=r.emprunteur.nom_complet,
        emprunteur_service=r.emprunteur.service,
        emprunteur_telephone=r.emprunteur.telephone,
        motif=r.motif,
        date_debut=r.date_debut,
        date_fin=r.date_fin,
        statut=r.statut,  # type: ignore[arg-type]
        statut_calcule=statut_calcule(r),  # type: ignore[arg-type]
        remarque=r.remarque,
        cree_par=r.cree_par,
        created_at=r.created_at,
        annulee_par=r.annulee_par,
        motif_annulation=r.motif_annulation,
        lignes=lignes,
        nb_lignes=len(lignes),
        nb_sorties=sum(1 for ligne in lignes if ligne.mouvement_id),
        avertissements=avertissements or [],
    )


def get(db: Session, reservation_id: int) -> Reservation:
    r = db.get(Reservation, reservation_id)
    if r is None:
        raise Introuvable("Réservation introuvable.")
    return r


def _prochain_numero(db: Session, annee: int) -> str:
    prefixe = f"RES-{annee}-"
    dernier = db.scalar(select(func.max(Reservation.numero)).where(Reservation.numero.like(f"{prefixe}%")))
    rang = int(dernier.rsplit("-", 1)[1]) + 1 if dernier else 1
    return f"{prefixe}{rang:04d}"


def _controler_periode(debut: datetime, fin: datetime, *, creation: bool) -> None:
    if debut.tzinfo is None or fin.tzinfo is None:
        raise ErreurMetier("Les dates de la réservation doivent préciser le fuseau horaire.")
    if fin <= debut:
        raise ErreurMetier("La fin de la réservation doit être postérieure à son début.")
    if fin - debut > DUREE_MAX:
        raise ErreurMetier("Une réservation ne peut pas dépasser 90 jours.")
    if creation and fin <= utcnow():
        raise ErreurMetier("La période de la réservation est déjà passée.")


# ---------- Conflits ----------
def reservations_concurrentes(
    db: Session, materiel_ids: Iterable[int], debut: datetime, fin: datetime, *,
    exclure_reservation_id: int | None = None, exclure_emprunteur_id: int | None = None,
) -> list[tuple[ReservationLigne, Reservation]]:
    """Lignes confirmées, pas encore sorties, dont la période chevauche [debut, fin[."""
    requete = (
        select(ReservationLigne, Reservation)
        .join(Reservation, Reservation.id == ReservationLigne.reservation_id)
        .where(
            ReservationLigne.materiel_id.in_(list(materiel_ids)),
            ReservationLigne.mouvement_id.is_(None),
            Reservation.statut == "confirmee",
            Reservation.date_debut < fin,
            Reservation.date_fin > debut,
        )
        .order_by(Reservation.date_debut)
    )
    if exclure_reservation_id is not None:
        requete = requete.where(Reservation.id != exclure_reservation_id)
    if exclure_emprunteur_id is not None:
        requete = requete.where(Reservation.emprunteur_id != exclure_emprunteur_id)
    return [(ligne, r) for ligne, r in db.execute(requete).unique().all()]


def disponibilite(
    db: Session, materiel_ids: list[int], debut: datetime, fin: datetime, exclure_reservation_id: int | None = None,
) -> list[DisponibiliteOut]:
    _controler_periode(debut, fin, creation=False)
    ids = list(dict.fromkeys(materiel_ids))
    materiels = {m.id: m for m in db.scalars(select(Materiel).where(Materiel.id.in_(ids))).unique()}
    absents = [i for i in ids if i not in materiels]
    if absents:
        raise Introuvable(f"Matériel introuvable (id {', '.join(map(str, absents))}).")
    conflits: dict[int, Reservation] = {}
    for ligne, r in reservations_concurrentes(db, ids, debut, fin, exclure_reservation_id=exclure_reservation_id):
        conflits.setdefault(ligne.materiel_id, r)
    prets = {
        m.materiel_id: m
        for m in db.scalars(
            select(Mouvement).where(Mouvement.materiel_id.in_(ids), svc_mouvements.condition_en_cours())
        ).unique()
    }
    maintenant = utcnow()
    sortie: list[DisponibiliteOut] = []
    for i in ids:
        m = materiels[i]
        statut, message = "libre", None
        if m.etat in ("en_reparation", "hors_service"):
            statut = "indisponible"
            message = f"« {m.reference} » est {svc_mouvements.LIBELLES_ETAT[m.etat]} : il ne peut pas être réservé."
        elif i in conflits:
            r = conflits[i]
            statut = "conflit"
            message = (f"« {m.reference} » est déjà réservé par {r.emprunteur.nom_complet} ({r.numero}, "
                       f"{_periode(r.date_debut, r.date_fin)}).")
        elif i in prets:
            pret = prets[i]
            prevu = pret.date_retour_prevue
            if prevu is None or prevu > debut or prevu < maintenant:
                statut = "avertissement"
                retard = prevu is not None and prevu < maintenant
                message = (f"« {m.reference} » est en prêt chez {pret.emprunteur.nom_complet}"
                           + (f", en retard depuis le {_local(prevu)}" if retard and prevu
                              else f", retour prévu le {_local(prevu)}" if prevu else "")
                           + " : vérifiez son retour avant le début de la réservation.")
        sortie.append(DisponibiliteOut(materiel_id=i, reference=m.reference, designation=m.designation,
                                       statut=statut, message=message))  # type: ignore[arg-type]
    return sortie


def _valider_materiels(db: Session, data: ReservationIn, exclure: int | None) -> list[str]:
    """Refuse la réservation au premier conflit ; renvoie les avertissements."""
    resultat = disponibilite(db, data.materiel_ids, data.date_debut, data.date_fin, exclure)
    bloquants = [d.message for d in resultat if d.statut in ("conflit", "indisponible") and d.message]
    if bloquants:
        raise ErreurMetier("Réservation impossible : " + " ".join(bloquants))
    return [d.message for d in resultat if d.statut == "avertissement" and d.message]


def garde_sortie(db: Session, materiel: Materiel, emprunteur_id: int, debut: datetime, fin: datetime) -> None:
    """Appelée par la sortie ordinaire : refuse un matériel réservé par un autre emprunteur sur la période."""
    concurrentes = reservations_concurrentes(db, [materiel.id], debut, fin, exclure_emprunteur_id=emprunteur_id)
    if concurrentes:
        _, r = concurrentes[0]
        raise ErreurMetier(
            f"Sortie impossible : « {materiel.reference} » est réservé par {r.emprunteur.nom_complet} "
            f"({r.numero}, {_periode(r.date_debut, r.date_fin)}). Raccourcissez le prêt, sortez-le au nom "
            "de cet emprunteur ou annulez la réservation."
        )


# ---------- Écritures ----------
def _emprunteur_actif(db: Session, emprunteur_id: int) -> Emprunteur:
    e = db.get(Emprunteur, emprunteur_id)
    if e is None:
        raise Introuvable("Emprunteur introuvable.")
    if not e.actif:
        raise ErreurMetier("Cet emprunteur est désactivé : impossible de lui réserver du matériel.")
    return e


def creer(db: Session, data: ReservationIn, operateur: Operateur) -> ReservationOut:
    _controler_periode(data.date_debut, data.date_fin, creation=True)
    emprunteur = _emprunteur_actif(db, data.emprunteur_id)
    avertissements = _valider_materiels(db, data, None)
    try:
        r = Reservation(
            numero=_prochain_numero(db, data.date_debut.astimezone(fuseau_local()).year),
            emprunteur_id=emprunteur.id,
            motif=data.motif,
            date_debut=data.date_debut,
            date_fin=data.date_fin,
            statut="confirmee",
            remarque=data.remarque,
            cree_par=operateur.nom_complet,
        )
        r.lignes = [ReservationLigne(materiel_id=i) for i in data.materiel_ids]
        db.add(r)
        db.flush()
        journaliser(db, operateur, "RESERVATION_CREEE", "reservation", r.id, {
            "numero": r.numero,
            "emprunteur": emprunteur.nom_complet,
            "periode": _periode(r.date_debut, r.date_fin),
            "materiels": len(data.materiel_ids),
            "motif": data.motif,
        })
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(r)
    return vers_out(r, avertissements)


def modifier(db: Session, reservation_id: int, data: ReservationIn, operateur: Operateur) -> ReservationOut:
    r = get(db, reservation_id)
    if r.statut != "confirmee":
        raise ErreurMetier("Seule une réservation confirmée peut être modifiée.")
    if any(ligne.mouvement_id for ligne in r.lignes):
        raise ErreurMetier("Cette réservation est déjà en partie sortie : elle ne peut plus être modifiée.")
    _controler_periode(data.date_debut, data.date_fin, creation=False)
    emprunteur = _emprunteur_actif(db, data.emprunteur_id) if data.emprunteur_id != r.emprunteur_id else r.emprunteur
    avertissements = _valider_materiels(db, data, r.id)
    avant = {
        "emprunteur": r.emprunteur.nom_complet,
        "periode": _periode(r.date_debut, r.date_fin),
        "materiels": sorted(ligne.materiel.reference for ligne in r.lignes),
        "motif": r.motif,
    }
    try:
        r.emprunteur_id = emprunteur.id
        r.motif = data.motif
        r.date_debut = data.date_debut
        r.date_fin = data.date_fin
        r.remarque = data.remarque
        gardes = {ligne.materiel_id: ligne for ligne in r.lignes}
        r.lignes = [gardes.get(i) or ReservationLigne(materiel_id=i) for i in data.materiel_ids]
        db.flush()
        db.refresh(r)
        apres = {
            "emprunteur": emprunteur.nom_complet,
            "periode": _periode(r.date_debut, r.date_fin),
            "materiels": sorted(ligne.materiel.reference for ligne in r.lignes),
            "motif": r.motif,
        }
        changements = {k: {"avant": avant[k], "apres": apres[k]} for k in avant if avant[k] != apres[k]}
        journaliser(db, operateur, "RESERVATION_MODIFIEE", "reservation", r.id,
                    {"numero": r.numero, **changements})
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(r)
    return vers_out(r, avertissements)


def annuler(db: Session, reservation_id: int, motif: str | None, operateur: Operateur) -> ReservationOut:
    r = get(db, reservation_id)
    if r.statut != "confirmee":
        raise ErreurMetier("Seule une réservation confirmée peut être annulée.")
    try:
        r.statut = "annulee"
        r.annulee_par = operateur.nom_complet
        r.motif_annulation = (motif or "").strip() or None
        journaliser(db, operateur, "RESERVATION_ANNULEE", "reservation", r.id, {
            "numero": r.numero,
            "emprunteur": r.emprunteur.nom_complet,
            "motif": r.motif_annulation or "",
            "deja_sortis": sum(1 for ligne in r.lignes if ligne.mouvement_id),
        })
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(r)
    return vers_out(r)


def honorer(db: Session, reservation_id: int, data: HonorerIn, operateur: Operateur) -> HonorerOut:
    """Sort le matériel réservé : une sortie ordinaire par matériel, retour prévu à la fin de la réservation."""
    r = get(db, reservation_id)
    if r.statut != "confirmee":
        raise ErreurMetier("Seule une réservation confirmée peut être sortie.")
    maintenant = utcnow()
    if r.date_fin <= maintenant:
        raise ErreurMetier("La période de cette réservation est terminée : modifiez ses dates avant de la sortir.")
    if r.date_debut - AVANCE_HONORER > maintenant:
        raise ErreurMetier(f"Trop tôt : la réservation commence le {_local(r.date_debut)} "
                           "(sortie possible 2 jours avant au plus tôt).")
    a_sortir = [ligne for ligne in r.lignes if ligne.mouvement_id is None]
    if data.materiel_ids is not None:
        voulus = set(data.materiel_ids)
        a_sortir = [ligne for ligne in a_sortir if ligne.materiel_id in voulus]
    if not a_sortir:
        raise ErreurMetier("Tout le matériel demandé de cette réservation est déjà sorti.")
    numero, reservation_pk = r.numero, r.id
    cibles = [(ligne.id, ligne.materiel_id, ligne.materiel.reference) for ligne in a_sortir]
    mouvements: list[int] = []
    erreurs: list[ErreurLigne] = []
    for ligne_id, materiel_id, reference in cibles:
        try:
            mv = svc_mouvements.enregistrer_sortie(db, SortieIn(
                materiel_id=materiel_id,
                emprunteur_id=r.emprunteur_id,
                motif=f"{r.motif} ({numero})",
                date_retour_prevue=r.date_fin,
                etat_sortie=data.etat_sortie,
                remarque=r.remarque,
            ), operateur)
        except (ErreurMetier, Introuvable) as e:
            erreurs.append(ErreurLigne(materiel_id=materiel_id, reference=reference, message=e.message))
            continue
        ligne = db.get(ReservationLigne, ligne_id)
        assert ligne is not None
        ligne.mouvement_id = mv.id
        db.commit()
        mouvements.append(mv.id)
    db.expire_all()
    r = get(db, reservation_pk)
    if mouvements:
        complet = all(ligne.mouvement_id for ligne in r.lignes)
        try:
            if complet:
                r.statut = "honoree"
            journaliser(db, operateur, "RESERVATION_HONOREE", "reservation", r.id, {
                "numero": r.numero,
                "emprunteur": r.emprunteur.nom_complet,
                "sortis": len(mouvements),
                "restants": sum(1 for ligne in r.lignes if not ligne.mouvement_id),
            })
            db.commit()
        except Exception:
            db.rollback()
            raise
        db.refresh(r)
    return HonorerOut(reservation=vers_out(r), mouvements=mouvements, erreurs=erreurs)


# ---------- Lectures ----------
def requete_filtree(
    *,
    statut: str | None = None,
    emprunteur_id: int | None = None,
    materiel_id: int | None = None,
    du: date | None = None,
    au: date | None = None,
    q: str | None = None,
    a_venir: bool | None = None,
    maintenant: datetime | None = None,
) -> Select[tuple[Reservation]]:
    maintenant = maintenant or utcnow()
    requete = select(Reservation)
    if statut == "non_honoree":
        requete = requete.where(condition_non_honoree(maintenant))
    elif statut == "confirmee":
        requete = requete.where(Reservation.statut == "confirmee", ~condition_non_honoree(maintenant))
    elif statut:
        requete = requete.where(Reservation.statut == statut)
    if emprunteur_id is not None:
        requete = requete.where(Reservation.emprunteur_id == emprunteur_id)
    if materiel_id is not None:
        requete = requete.where(
            exists().where(ReservationLigne.reservation_id == Reservation.id, ReservationLigne.materiel_id == materiel_id)
        )
    if du is not None:
        requete = requete.where(Reservation.date_fin > debut_jour_utc(du))
    if au is not None:
        requete = requete.where(Reservation.date_debut < fin_jour_utc(au))
    if du and au and du > au:
        raise ErreurMetier("La date de début doit précéder la date de fin.")
    if a_venir:
        requete = requete.where(Reservation.statut == "confirmee", Reservation.date_fin > maintenant)
    if q and q.strip():
        motif = f"%{q.strip().lower()}%"
        requete = requete.where(or_(
            func.lower(Reservation.numero).like(motif),
            func.lower(Reservation.motif).like(motif),
            Reservation.emprunteur_id.in_(select(Emprunteur.id).where(func.lower(Emprunteur.nom_complet).like(motif))),
            exists().where(
                ReservationLigne.reservation_id == Reservation.id,
                ReservationLigne.materiel_id.in_(select(Materiel.id).where(or_(
                    func.lower(Materiel.reference).like(motif),
                    func.lower(Materiel.designation).like(motif),
                    func.lower(Materiel.code_barre).like(motif),
                ))),
            ),
        ))
    ordre = (Reservation.date_debut.asc(), Reservation.id.asc()) if a_venir else (
        Reservation.date_debut.desc(), Reservation.id.desc())
    return requete.order_by(*ordre)


def lister(db: Session, *, page: int = 1, page_size: int = 20, tri: str | None = None,
           **filtres: object) -> tuple[list[ReservationOut], int, int, int]:
    requete = appliquer_tri(requete_filtree(**filtres), tri, COLONNES_TRI)  # type: ignore[arg-type]
    items, total, page, page_size = paginer(db, requete, page, page_size)
    return [vers_out(r) for r in items], total, page, page_size


def a_preparer(db: Session) -> list[ReservationOut]:
    """Réservations confirmées qui commencent aujourd'hui (heure locale) ou ont commencé sans être sorties."""
    maintenant = utcnow()
    fin_jour = fin_jour_utc(aujourd_hui_local())
    requete = (
        select(Reservation)
        .where(
            Reservation.statut == "confirmee",
            Reservation.date_debut < fin_jour,
            Reservation.date_fin > maintenant,
            ~condition_non_honoree(maintenant),
        )
        .order_by(Reservation.date_debut, Reservation.id)
    )
    return [vers_out(r) for r in db.scalars(requete).unique()]


def compteurs(db: Session) -> dict[str, int]:
    maintenant = utcnow()
    aujourd_hui = aujourd_hui_local()
    return {
        "a_preparer": len(a_preparer(db)),
        "non_honorees": db.scalar(select(func.count(Reservation.id)).where(condition_non_honoree(maintenant))) or 0,
        "a_venir": db.scalar(select(func.count(Reservation.id)).where(
            Reservation.statut == "confirmee", Reservation.date_debut >= fin_jour_utc(aujourd_hui))) or 0,
    }


def planning(
    db: Session, du: date, au: date, *, categorie_id: int | None = None, q: str | None = None,
    occupes_seulement: bool = False,
) -> PlanningOut:
    if au < du:
        raise ErreurMetier("La date de fin du planning doit suivre sa date de début.")
    if (au - du).days + 1 > PLANNING_JOURS_MAX:
        raise ErreurMetier(f"Le planning couvre au plus {PLANNING_JOURS_MAX} jours.")
    debut, fin = debut_jour_utc(du), fin_jour_utc(au)
    maintenant = utcnow()

    reservations = list(db.scalars(
        select(Reservation).where(
            Reservation.statut.in_(("confirmee", "honoree")),
            Reservation.date_debut < fin,
            Reservation.date_fin > debut,
        )
    ).unique())
    prets = list(db.scalars(
        select(Mouvement).where(
            Mouvement.type_mouvement == "SORTIE",
            Mouvement.date_mouvement < fin,
            or_(
                Mouvement.date_retour_effective > debut,
                and_(Mouvement.date_retour_effective.is_(None),
                     or_(Mouvement.date_retour_prevue > debut, Mouvement.date_retour_prevue < maintenant,
                         Mouvement.date_retour_prevue.is_(None))),
            ),
        )
    ).unique())

    barres: list[PlanningBarre] = []
    for r in reservations:
        non_honoree = est_non_honoree(r, maintenant)
        for ligne in r.lignes:
            if ligne.mouvement_id:
                continue  # le prêt issu de la réservation est dessiné à sa place
            barres.append(PlanningBarre(
                type="reservation", materiel_id=ligne.materiel_id, debut=r.date_debut, fin=r.date_fin,
                libelle=r.emprunteur.nom_complet, detail=f"{r.numero} · {r.motif}", reservation_id=r.id,
                statut="non_honoree" if non_honoree else r.statut,
            ))
    for m in prets:
        en_cours = svc_mouvements.est_en_cours(m)
        en_retard = svc_mouvements.est_en_retard(m, maintenant)
        if m.date_retour_effective is not None:
            fin_barre = m.date_retour_effective
        else:
            fin_barre = max(m.date_retour_prevue or maintenant, maintenant) if en_retard else (
                m.date_retour_prevue or maintenant)
        barres.append(PlanningBarre(
            type="pret", materiel_id=m.materiel_id, debut=m.date_mouvement, fin=fin_barre,
            libelle=m.emprunteur.nom_complet, detail=m.motif, mouvement_id=m.id,
            statut="en_cours" if en_cours else "rendu", en_retard=en_retard,
        ))

    occupes = {b.materiel_id for b in barres}
    requete = select(Materiel).outerjoin(Categorie, Categorie.id == Materiel.categorie_id)
    if categorie_id is not None:
        requete = requete.where(Materiel.categorie_id == categorie_id)
    if q and q.strip():
        motif = f"%{q.strip().lower()}%"
        requete = requete.where(or_(
            func.lower(Materiel.reference).like(motif),
            func.lower(Materiel.designation).like(motif),
            func.lower(Materiel.code_barre).like(motif),
        ))
    if occupes_seulement:
        requete = requete.where(Materiel.id.in_(occupes or {-1}))
    else:
        # Le matériel hors service n'apparaît que s'il a une barre sur la période
        requete = requete.where(or_(Materiel.etat != "hors_service", Materiel.id.in_(occupes or {-1})))
    total = db.scalar(select(func.count()).select_from(requete.order_by(None).subquery())) or 0
    materiels = list(db.scalars(
        requete.order_by(func.lower(func.coalesce(Categorie.nom, "~")), Materiel.reference)
        .limit(PLANNING_MATERIELS_MAX)
    ).unique())
    visibles = {m.id for m in materiels}
    return PlanningOut(
        du=du, au=au, total_materiels=total,
        materiels=[PlanningMateriel(id=m.id, reference=m.reference, designation=m.designation,
                                    categorie=m.categorie.nom if m.categorie else None, etat=m.etat)
                   for m in materiels],
        barres=sorted((b for b in barres if b.materiel_id in visibles), key=lambda b: (b.materiel_id, b.debut)),
    )
