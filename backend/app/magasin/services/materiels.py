"""Gestion du catalogue de matériel."""
from __future__ import annotations

from sqlalchemy import Select, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.journal import Operateur
from app.core.errors import ErreurMetier, Introuvable
from app.magasin.models import (
    Categorie,
    Emprunteur,
    Inventaire,
    Materiel,
    Mouvement,
    Reservation,
    ReservationLigne,
)
from app.magasin.schemas import MaterielCreate, MaterielDetail, MaterielOut, MaterielUpdate
from app.magasin.services import images as svc_images
from app.magasin.services import references as refs
from app.magasin.services import mouvements as svc_mouvements
from app.core.commun import paginer
from app.magasin.services.journal import differences, journaliser
from app.core.commun import appliquer_tri


def vers_out(m: Materiel) -> MaterielOut:
    return MaterielOut(
        id=m.id,
        code_barre=m.code_barre,
        reference=m.reference,
        designation=m.designation,
        categorie_id=m.categorie_id,
        categorie_nom=m.categorie.nom if m.categorie else None,
        etat=m.etat,  # type: ignore[arg-type]
        date_achat=m.date_achat,
        valeur_achat=m.valeur_achat,
        marque=m.marque,
        modele=m.modele,
        numero_serie=m.numero_serie,
        emplacement=m.emplacement,
        notes=m.notes,
        created_at=m.created_at,
    )


def _get(db: Session, materiel_id: int) -> Materiel:
    m = db.get(Materiel, materiel_id)
    if m is None:
        raise Introuvable("Matériel introuvable.")
    return m


def _verifier_code_barre(db: Session, code: str | None, exclure_id: int | None = None) -> None:
    """R10 : code-barre unique (comparaison insensible à la casse)."""
    if code is None:
        return
    requete = select(Materiel.reference).where(func.lower(Materiel.code_barre) == code.lower())
    if exclure_id is not None:
        requete = requete.where(Materiel.id != exclure_id)
    existant = db.scalar(requete)
    if existant is not None:
        raise ErreurMetier(f"Ce code-barre est déjà attribué au matériel « {existant} ».")


def _verifier_categorie(db: Session, categorie_id: int | None) -> None:
    if categorie_id is not None and db.get(Categorie, categorie_id) is None:
        raise ErreurMetier("Catégorie inexistante.")


def requete_filtree(
    *, q: str | None = None, categorie_id: int | None = None, etat: str | None = None,
    ids: list[int] | None = None,
) -> Select[tuple[Materiel]]:
    """Requête des listes (écran et export Excel) : mêmes filtres, même tri."""
    requete = select(Materiel)
    if ids:
        requete = requete.where(Materiel.id.in_(ids))
    if q and q.strip():
        motif = f"%{q.strip().lower()}%"
        requete = requete.where(
            or_(
                func.lower(Materiel.reference).like(motif),
                func.lower(Materiel.designation).like(motif),
                func.lower(Materiel.code_barre).like(motif),
                func.lower(Materiel.marque).like(motif),
                func.lower(Materiel.modele).like(motif),
                func.lower(Materiel.numero_serie).like(motif),
                # Matériel actuellement prêté à un emprunteur dont le nom correspond
                Materiel.id.in_(
                    select(Mouvement.materiel_id)
                    .join(Emprunteur, Emprunteur.id == Mouvement.emprunteur_id)
                    .where(svc_mouvements.condition_en_cours(), func.lower(Emprunteur.nom_complet).like(motif))
                ),
            )
        )
    if categorie_id is not None:
        requete = requete.where(Materiel.categorie_id == categorie_id)
    if etat:
        requete = requete.where(Materiel.etat == etat)
    return requete.order_by(Materiel.reference.asc(), Materiel.id.asc())


COLONNES_TRI = {
    "reference": Materiel.reference,
    "designation": func.lower(Materiel.designation),
    "categorie": select(func.lower(Categorie.nom)).where(Categorie.id == Materiel.categorie_id).scalar_subquery(),
    "etat": Materiel.etat,
    "emplacement": func.lower(Materiel.emplacement),
    "marque": func.lower(Materiel.marque),
    "date_achat": Materiel.date_achat,
    "valeur_achat": Materiel.valeur_achat,
    "created_at": Materiel.created_at,
}


def lister(
    db: Session,
    *,
    q: str | None = None,
    categorie_id: int | None = None,
    etat: str | None = None,
    tri: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[MaterielOut], int, int, int]:
    requete = appliquer_tri(requete_filtree(q=q, categorie_id=categorie_id, etat=etat), tri, COLONNES_TRI)
    items, total, page, page_size = paginer(db, requete, page, page_size)
    return [vers_out(m) for m in items], total, page, page_size


def detail(db: Session, materiel_id: int) -> MaterielDetail:
    m = _get(db, materiel_id)
    en_cours = svc_mouvements.mouvement_en_cours_du_materiel(db, m.id)
    derniers = svc_mouvements.derniers_du_materiel(db, m.id, 10)
    return MaterielDetail(
        **vers_out(m).model_dump(),
        mouvement_en_cours=svc_mouvements.vers_out(en_cours) if en_cours else None,
        derniers_mouvements=svc_mouvements.vers_out_liste(derniers),
    )


def par_code_barre(db: Session, code: str) -> MaterielOut:
    code = code.strip()
    m = db.scalar(select(Materiel).where(func.lower(Materiel.code_barre) == code.lower()))
    if m is None:
        raise Introuvable(f"Aucun matériel ne porte le code-barre « {code} ».")
    return vers_out(m)


CHAMPS_SUIVIS = (
    "reference", "designation", "categorie_id", "code_barre", "etat", "date_achat", "valeur_achat",
    "marque", "modele", "numero_serie", "emplacement", "notes",
)


def _instantane(m: Materiel) -> dict[str, object]:
    return {c: getattr(m, c) for c in CHAMPS_SUIVIS}


def creer(db: Session, data: MaterielCreate, operateur: Operateur | None = None) -> MaterielOut:
    """Référence auto (série de la catégorie) si vide ; code-barre EAN-13 interne auto si vide."""
    _verifier_code_barre(db, data.code_barre)
    _verifier_categorie(db, data.categorie_id)
    reference_saisie = data.reference or None
    if reference_saisie and refs.reference_existe(db, reference_saisie):
        raise ErreurMetier(f"La référence « {reference_saisie} » est déjà utilisée.")
    champs = data.model_dump(exclude={"reference"})

    for _ in range(5):
        reference = reference_saisie or refs.prochaine_reference(db, data.categorie_id)
        m = Materiel(reference=reference, **champs)
        db.add(m)
        try:
            db.flush()  # obtient l'identifiant, nécessaire au code-barre
            if m.code_barre is None:
                m.code_barre = refs.generer_code_barre(db, m)
            journaliser(
                db, operateur, "MATERIEL_CREE", "materiel", m.id,
                {"reference": m.reference, "designation": m.designation, "code_barre": m.code_barre},
            )
            db.commit()
        except IntegrityError:
            # Deux créations simultanées dans la même série : on recalcule le numéro.
            db.rollback()
            if reference_saisie:
                raise ErreurMetier(f"La référence « {reference_saisie} » est déjà utilisée.") from None
            continue
        db.refresh(m)
        return vers_out(m)
    raise ErreurMetier("Impossible d'attribuer une référence unique : réessayez.")


def prochaine_reference(db: Session, categorie_id: int | None) -> tuple[str, str]:
    return refs.prochaine_reference(db, categorie_id), refs.prefixe_pour(db, categorie_id)


def generer_code_barre(db: Session, materiel_id: int, operateur: Operateur | None = None) -> MaterielOut:
    return vers_out(refs.attribuer_code_barre(db, materiel_id, operateur))


def modifier(db: Session, materiel_id: int, data: MaterielUpdate, operateur: Operateur | None = None) -> MaterielOut:
    m = _get(db, materiel_id)
    champs = data.model_dump(exclude_unset=True)
    for requis in ("reference", "designation"):
        if requis in champs and not champs[requis]:
            raise ErreurMetier("La référence et la désignation sont obligatoires.")
    if "reference" in champs and refs.reference_existe(db, champs["reference"], exclure_id=m.id):
        raise ErreurMetier(f"La référence « {champs['reference']} » est déjà utilisée.")
    if "code_barre" in champs:
        _verifier_code_barre(db, champs["code_barre"], exclure_id=m.id)
    if "categorie_id" in champs:
        _verifier_categorie(db, champs["categorie_id"])
    if "etat" in champs:
        if champs["etat"] is None:
            del champs["etat"]
        elif m.etat == "en_pret" and champs["etat"] != "en_pret":
            raise ErreurMetier("Ce matériel est en prêt : son état changera lors de l'enregistrement du retour.")
    avant = _instantane(m)
    for cle, valeur in champs.items():
        setattr(m, cle, valeur)
    modifs = differences(avant, {c: v for c, v in _instantane(m).items() if c in champs})
    if modifs:
        journaliser(db, operateur, "MATERIEL_MODIFIE", "materiel", m.id, {"reference": m.reference, **modifs})
    db.commit()
    db.refresh(m)
    return vers_out(m)


def supprimer(db: Session, materiel_id: int, operateur: Operateur | None = None) -> None:
    """R7 : suppression interdite si historique de mouvements, si en prêt ou si déjà réservé."""
    m = _get(db, materiel_id)
    if m.etat == "en_pret":
        raise ErreurMetier("Suppression impossible : ce matériel est actuellement en prêt.")
    nb = db.scalar(select(func.count(Mouvement.id)).where(Mouvement.materiel_id == m.id)) or 0
    if nb:
        raise ErreurMetier(
            "Suppression impossible : ce matériel possède un historique de mouvements. "
            "Passez-le plutôt à l'état « hors service »."
        )
    # Même annulée, une réservation garde la liste de son matériel.
    numero = db.scalar(
        select(Reservation.numero)
        .join(ReservationLigne, ReservationLigne.reservation_id == Reservation.id)
        .where(ReservationLigne.materiel_id == m.id)
        .order_by(Reservation.id.desc())
        .limit(1)
    )
    if numero:
        raise ErreurMetier(
            f"Suppression impossible : ce matériel figure dans la réservation {numero}. "
            "Passez-le plutôt à l'état « hors service »."
        )
    journaliser(db, operateur, "MATERIEL_SUPPRIME", "materiel", m.id, {"reference": m.reference, "designation": m.designation})
    # Les pointages d'inventaire du matériel disparaissent avec lui (pas d'historique de prêt, R7).
    db.execute(delete(Inventaire).where(Inventaire.materiel_id == m.id))
    db.delete(m)
    db.commit()
    svc_images.supprimer_toutes(materiel_id)


ETATS_MASSE = ("disponible", "en_reparation", "hors_service")
CHAMP_MASSE = {"etat": "etat", "emplacement": "emplacement", "categorie": "categorie_id"}


def action_masse(db: Session, ids: list[int], action: str, valeur: object, operateur: Operateur | None) -> tuple[int, int]:
    """Modification groupée en une seule transaction : tout ou rien, une entrée de journal par matériel."""
    ids = list(dict.fromkeys(ids))
    materiels = list(db.scalars(select(Materiel).where(Materiel.id.in_(ids))).unique())
    if len(materiels) != len(ids):
        raise Introuvable("Une partie du matériel sélectionné n'existe plus : actualisez la liste.")
    if action == "etat":
        if valeur not in ETATS_MASSE:
            raise ErreurMetier("État invalide : disponible, en réparation ou hors service.")
        en_pret = [m.reference for m in materiels if m.etat == "en_pret" and valeur != "en_pret"]
        if en_pret:
            raise ErreurMetier("Modification impossible : matériel en prêt (son état changera au retour) : "
                               + ", ".join(sorted(en_pret)[:10]) + ("…" if len(en_pret) > 10 else "") + ".")
    elif action == "emplacement":
        valeur = (str(valeur).strip() or None) if valeur is not None else None
        if valeur and len(str(valeur)) > 150:
            raise ErreurMetier("Emplacement trop long (150 caractères au plus).")
    elif action == "categorie":
        if valeur in ("", None):
            valeur = None
        else:
            try:
                valeur = int(valeur)  # type: ignore[arg-type]
            except (TypeError, ValueError) as e:
                raise ErreurMetier("Catégorie invalide.") from e
        _verifier_categorie(db, valeur)  # type: ignore[arg-type]
    else:
        raise ErreurMetier("Action inconnue.")
    champ = CHAMP_MASSE[action]
    modifies = 0
    try:
        for m in materiels:
            avant = getattr(m, champ)
            if avant == valeur:
                continue
            setattr(m, champ, valeur)
            modifies += 1
            journaliser(db, operateur, "MATERIEL_MASSE", "materiel", m.id,
                        {"reference": m.reference, **differences({champ: avant}, {champ: valeur})})
        db.commit()
    except Exception:
        db.rollback()
        raise
    return modifies, len(materiels) - modifies
