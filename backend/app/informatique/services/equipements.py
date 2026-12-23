"""Équipements du parc informatique : fiche, recherche, identifiant et code-barre."""
from __future__ import annotations

from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.commun import aujourd_hui_local, paginer
from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur, differences
from app.informatique.models import (
    Affectation,
    Agent,
    Equipement,
    InstallationLogiciel,
    Intervention,
    MouvementInfo,
    PieceJointe,
    Pointage,
    TypeEquipement,
)
from app.informatique.schemas import EquipementCreate, EquipementOut, EquipementUpdate
from app.informatique.services import mouvements, references
from app.informatique.services.journal import journaliser
from app.core.commun import appliquer_tri

CHAMPS_SUIVIS = (
    "identifiant", "type_id", "marque", "modele", "numero_serie", "configuration", "date_acquisition",
    "fournisseur", "valeur_achat", "fin_garantie", "emplacement", "service", "observations",
)


def designation(e: Equipement) -> str:
    morceaux = [m for m in (e.marque, e.modele) if m]
    return " ".join(morceaux) if morceaux else e.type.nom


def age_annees(e: Equipement, aujourd_hui: date | None = None) -> float | None:
    if e.date_acquisition is None:
        return None
    jours = ((aujourd_hui or aujourd_hui_local()) - e.date_acquisition).days
    return round(max(jours, 0) / 365.25, 1)


def vers_out(e: Equipement) -> EquipementOut:
    aujourd_hui = aujourd_hui_local()
    return EquipementOut(
        id=e.id, identifiant=e.identifiant, code_barre=e.code_barre, type_id=e.type_id, type_nom=e.type.nom,
        marque=e.marque, modele=e.modele, designation=designation(e), numero_serie=e.numero_serie,
        configuration=e.configuration, date_acquisition=e.date_acquisition, fournisseur=e.fournisseur,
        valeur_achat=e.valeur_achat, fin_garantie=e.fin_garantie,
        garantie_active=None if e.fin_garantie is None else e.fin_garantie >= aujourd_hui,
        age_annees=age_annees(e, aujourd_hui), etat=e.etat,  # type: ignore[arg-type]
        emplacement=e.emplacement, service=e.service, agent_id=e.agent_id,
        agent_nom=e.agent.nom_complet if e.agent else None, observations=e.observations,
        cree_le=e.cree_le, modifie_le=e.modifie_le,
    )


def get(db: Session, equipement_id: int) -> Equipement:
    e = db.get(Equipement, equipement_id)
    if e is None:
        raise Introuvable("Équipement introuvable.")
    return e


def par_code(db: Session, code: str) -> Equipement:
    """Recherche par code-barre, identifiant ou numéro de série (scan ou saisie)."""
    valeur = code.strip()
    if not valeur:
        raise Introuvable("Équipement introuvable.")
    e = db.scalar(select(Equipement).where(or_(
        Equipement.code_barre == valeur,
        func.upper(Equipement.identifiant) == valeur.upper(),
        func.upper(Equipement.numero_serie) == valeur.upper(),
    )).limit(1))
    if e is None:
        raise Introuvable(f"Aucun équipement ne correspond au code « {valeur} ».")
    return e


COLONNES_TRI = {
    "identifiant": Equipement.identifiant,
    "type": select(func.lower(TypeEquipement.nom)).where(TypeEquipement.id == Equipement.type_id).scalar_subquery(),
    "marque": func.lower(Equipement.marque),
    "modele": func.lower(Equipement.modele),
    "etat": Equipement.etat,
    "service": func.lower(Equipement.service),
    "agent": func.lower(Agent.nom_complet),
    "emplacement": func.lower(Equipement.emplacement),
    "fin_garantie": Equipement.fin_garantie,
    "date_acquisition": Equipement.date_acquisition,
    "valeur_achat": Equipement.valeur_achat,
}


def lister(
    db: Session,
    *,
    q: str | None = None,
    etat: str | None = None,
    type_id: int | None = None,
    service: str | None = None,
    agent_id: int | None = None,
    garantie_avant: date | None = None,
    inclure_reformes: bool = True,
    ids: list[int] | None = None,
    tri: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[EquipementOut], int, int, int]:
    requete = select(Equipement).outerjoin(Agent, Equipement.agent_id == Agent.id)
    if ids:
        requete = requete.where(Equipement.id.in_(ids))
    if etat:
        requete = requete.where(Equipement.etat == etat)
    elif not inclure_reformes:
        requete = requete.where(Equipement.etat != "reforme")
    if type_id is not None:
        requete = requete.where(Equipement.type_id == type_id)
    if service:
        requete = requete.where(func.lower(Equipement.service) == service.strip().lower())
    if agent_id is not None:
        requete = requete.where(Equipement.agent_id == agent_id)
    if garantie_avant is not None:
        requete = requete.where(Equipement.fin_garantie.is_not(None), Equipement.fin_garantie <= garantie_avant)
    if q and q.strip():
        motif = f"%{q.strip().lower()}%"
        requete = requete.where(or_(
            func.lower(Equipement.identifiant).like(motif), func.lower(Equipement.code_barre).like(motif),
            func.lower(Equipement.marque).like(motif), func.lower(Equipement.modele).like(motif),
            func.lower(Equipement.numero_serie).like(motif), func.lower(Equipement.service).like(motif),
            func.lower(Equipement.emplacement).like(motif), func.lower(Agent.nom_complet).like(motif),
        ))
    requete = appliquer_tri(requete.order_by(Equipement.identifiant), tri, COLONNES_TRI)
    items, total, page, page_size = paginer(db, requete, page, page_size)
    return [vers_out(e) for e in items], total, page, page_size


def _verifier_unicite(db: Session, identifiant: str | None, numero_serie: str | None, code_barre: str | None,
                      exclure: int | None = None) -> None:
    if identifiant and references.identifiant_existe(db, identifiant, exclure):
        raise ErreurMetier(f"L'identifiant {identifiant} est déjà attribué.")
    if numero_serie:
        req = select(Equipement.identifiant).where(func.upper(Equipement.numero_serie) == numero_serie.upper())
        if exclure is not None:
            req = req.where(Equipement.id != exclure)
        if (autre := db.scalar(req)) is not None:
            raise ErreurMetier(f"Ce numéro de série est déjà enregistré ({autre}).")
    if code_barre:
        req = select(Equipement.identifiant).where(Equipement.code_barre == code_barre)
        if exclure is not None:
            req = req.where(Equipement.id != exclure)
        if (autre := db.scalar(req)) is not None:
            raise ErreurMetier(f"Ce code-barre est déjà utilisé ({autre}).")


def _verifier_garantie(date_acquisition: date | None, fin_garantie: date | None) -> None:
    if date_acquisition and fin_garantie and fin_garantie < date_acquisition:
        raise ErreurMetier("La fin de garantie ne peut pas précéder la date d'acquisition.")


def _verifier_type(db: Session, type_id: int) -> TypeEquipement:
    t = db.get(TypeEquipement, type_id)
    if t is None:
        raise ErreurMetier("Type d'équipement inexistant.")
    return t


def creer(db: Session, data: EquipementCreate, operateur: Operateur | None) -> EquipementOut:
    """Nouvel équipement, en stock. Identifiant et code-barre attribués s'ils ne sont pas fournis."""
    if not _verifier_type(db, data.type_id).actif:
        raise ErreurMetier("Ce type d'équipement est désactivé : choisissez un type actif.")
    identifiant = data.identifiant or references.prochain_identifiant(db, data.type_id)
    _verifier_unicite(db, identifiant, data.numero_serie, data.code_barre)
    if data.date_acquisition and data.date_acquisition > aujourd_hui_local():
        raise ErreurMetier("La date d'acquisition ne peut pas être dans le futur.")
    _verifier_garantie(data.date_acquisition, data.fin_garantie)
    champs = data.model_dump(exclude={"identifiant", "code_barre"})
    e = Equipement(identifiant=identifiant, code_barre=data.code_barre, etat="en_stock", **champs)
    db.add(e)
    try:
        db.flush()
        if not e.code_barre:
            e.code_barre = references.generer_code_barre(db, e.id)
            db.flush()
        db.refresh(e)
        mouvements.enregistrer(db, e, "entree", operateur, etat_avant=None, motif="Création de la fiche")
        journaliser(db, operateur, "EQUIPEMENT_CREE", "equipement", e.id,
                    {"identifiant": e.identifiant, "designation": designation(e), "numero_serie": e.numero_serie})
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ErreurMetier("Identifiant, numéro de série ou code-barre déjà utilisé.") from exc
    db.refresh(e)
    return vers_out(e)


def modifier(db: Session, equipement_id: int, data: EquipementUpdate, operateur: Operateur | None) -> EquipementOut:
    """Modifie la fiche. L'état et le détenteur changent seulement par les actions (affecter, retour…)."""
    e = get(db, equipement_id)
    champs = data.model_dump(exclude_unset=True)
    if "identifiant" in champs and not champs["identifiant"]:
        raise ErreurMetier("L'identifiant est obligatoire.")
    if "type_id" in champs:
        if champs["type_id"] is None:
            raise ErreurMetier("Le type est obligatoire.")
        if not _verifier_type(db, champs["type_id"]).actif and champs["type_id"] != e.type_id:
            raise ErreurMetier("Ce type d'équipement est désactivé : choisissez un type actif.")
    if champs.get("date_acquisition") and champs["date_acquisition"] > aujourd_hui_local():
        raise ErreurMetier("La date d'acquisition ne peut pas être dans le futur.")
    _verifier_garantie(champs.get("date_acquisition", e.date_acquisition), champs.get("fin_garantie", e.fin_garantie))
    _verifier_unicite(db, champs.get("identifiant"), champs.get("numero_serie"), None, exclure=e.id)
    avant = {k: getattr(e, k) for k in champs if k in CHAMPS_SUIVIS}
    for cle, valeur in champs.items():
        setattr(e, cle, valeur)
    modifs = differences(avant, {k: v for k, v in champs.items() if k in CHAMPS_SUIVIS})
    if modifs:
        journaliser(db, operateur, "EQUIPEMENT_MODIFIE", "equipement", e.id, {"identifiant": e.identifiant, **modifs})
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ErreurMetier("Identifiant ou numéro de série déjà utilisé.") from exc
    db.refresh(e)
    return vers_out(e)


def supprimer(db: Session, equipement_id: int, operateur: Operateur | None) -> None:
    """Suppression d'une fiche sans historique (saisie erronée). Sinon, il faut le réformer."""
    e = get(db, equipement_id)
    historique = (
        db.scalar(select(func.count()).select_from(Affectation).where(Affectation.equipement_id == e.id))
        or db.scalar(select(func.count()).select_from(Intervention).where(Intervention.equipement_id == e.id))
    )
    if historique:
        raise ErreurMetier("Cet équipement a un historique (affectations, interventions) : réformez-le plutôt "
                           "que de le supprimer.")
    from app.informatique.services import pieces_jointes

    for modele in (MouvementInfo, InstallationLogiciel, Pointage):
        for ligne in db.scalars(select(modele).where(modele.equipement_id == e.id)):
            db.delete(ligne)
    for piece in db.scalars(select(PieceJointe).where(PieceJointe.equipement_id == e.id)):
        db.delete(piece)
    journaliser(db, operateur, "EQUIPEMENT_SUPPRIME", "equipement", e.id,
                {"identifiant": e.identifiant, "designation": designation(e)})
    db.delete(e)
    db.commit()
    pieces_jointes.supprimer_dossier(equipement_id)


CHAMP_MASSE = {"emplacement": "emplacement", "service": "service", "type": "type_id"}


def action_masse(db: Session, ids: list[int], action: str, valeur: object, operateur: Operateur | None) -> tuple[int, int]:
    """Modification groupée en une seule transaction : tout ou rien, une entrée de journal par équipement."""
    ids = list(dict.fromkeys(ids))
    equipements = list(db.scalars(select(Equipement).where(Equipement.id.in_(ids))).unique())
    if len(equipements) != len(ids):
        raise Introuvable("Une partie des équipements sélectionnés n'existe plus : actualisez la liste.")
    if action in ("emplacement", "service"):
        valeur = (str(valeur).strip() or None) if valeur is not None else None
        limite = 150 if action == "emplacement" else 100
        if valeur and len(str(valeur)) > limite:
            raise ErreurMetier(f"Valeur trop longue ({limite} caractères au plus).")
    elif action == "type":
        try:
            valeur = int(valeur)  # type: ignore[arg-type]
        except (TypeError, ValueError) as e:
            raise ErreurMetier("Type d'équipement invalide.") from e
        if not _verifier_type(db, valeur).actif:
            raise ErreurMetier("Ce type d'équipement est désactivé : choisissez un type actif.")
    else:
        raise ErreurMetier("Action inconnue.")
    champ = CHAMP_MASSE[action]
    modifies = 0
    try:
        for e in equipements:
            avant = getattr(e, champ)
            if avant == valeur:
                continue
            setattr(e, champ, valeur)
            modifies += 1
            journaliser(db, operateur, "EQUIPEMENT_MASSE", "equipement", e.id,
                        {"identifiant": e.identifiant, **differences({champ: avant}, {champ: valeur})})
        db.commit()
    except Exception:
        db.rollback()
        raise
    return modifies, len(equipements) - modifies
