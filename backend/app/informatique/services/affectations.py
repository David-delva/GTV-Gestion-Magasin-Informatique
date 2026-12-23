"""Affectations, transferts, prêts, retours et réforme des équipements.

Chaque changement d'état passe par un UPDATE conditionnel (`WHERE etat = <état attendu>`) : deux
opérations simultanées sur le même équipement ne peuvent pas réussir toutes les deux. Un index unique
partiel garantit en plus une seule affectation en cours par équipement.
"""
from __future__ import annotations

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.bases import utcnow
from app.core.commun import paginer
from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur
from app.informatique.models import STATUTS_OUVERTS, Affectation, Agent, Equipement, Intervention
from app.informatique.schemas import AffectationIn, AffectationOut, PretIn, ReformeIn, RetourIn
from app.informatique.services import equipements, mouvements
from app.informatique.services.journal import journaliser
from app.core.commun import appliquer_tri

LIBELLES_ETAT = {
    "en_service": "en service",
    "en_stock": "en stock",
    "en_pret": "en prêt",
    "en_maintenance": "en maintenance",
    "reforme": "réformé",
}
EMPLACEMENT_STOCK = "Stock informatique"


def vers_out(a: Affectation) -> AffectationOut:
    maintenant = utcnow()
    return AffectationOut(
        id=a.id, type=a.type, equipement_id=a.equipement_id,  # type: ignore[arg-type]
        equipement_identifiant=a.equipement.identifiant, equipement_designation=equipements.designation(a.equipement),
        agent_id=a.agent_id, agent_nom=a.agent.nom_complet if a.agent else None, service=a.service,
        emplacement=a.emplacement, date_debut=a.date_debut, date_retour_prevue=a.date_retour_prevue,
        date_fin=a.date_fin, en_cours=a.date_fin is None,
        en_retard=a.date_fin is None and a.date_retour_prevue is not None and a.date_retour_prevue < maintenant,
        motif=a.motif, responsable_nom=a.responsable_nom, cloture_par=a.cloture_par,
    )


def en_cours(db: Session, equipement_id: int) -> Affectation | None:
    return db.scalar(select(Affectation).where(Affectation.equipement_id == equipement_id,
                                               Affectation.date_fin.is_(None)))


COLONNES_TRI = {
    "date_debut": Affectation.date_debut,
    "date_fin": Affectation.date_fin,
    "date_retour_prevue": Affectation.date_retour_prevue,
    "type": Affectation.type,
    "service": func.lower(Affectation.service),
    "equipement": select(Equipement.identifiant).where(Equipement.id == Affectation.equipement_id).scalar_subquery(),
    "agent": select(func.lower(Agent.nom_complet)).where(Agent.id == Affectation.agent_id).scalar_subquery(),
    "responsable": func.lower(Affectation.responsable_nom),
}


def lister(
    db: Session, *, equipement_id: int | None = None, agent_id: int | None = None, service: str | None = None,
    en_cours_seulement: bool | None = None, type_: str | None = None, en_retard: bool | None = None,
    tri: str | None = None, page: int = 1, page_size: int = 50,
) -> tuple[list[AffectationOut], int, int, int]:
    requete = select(Affectation)
    if equipement_id is not None:
        requete = requete.where(Affectation.equipement_id == equipement_id)
    if agent_id is not None:
        requete = requete.where(Affectation.agent_id == agent_id)
    if service:
        requete = requete.where(Affectation.service == service)
    if type_:
        requete = requete.where(Affectation.type == type_)
    if en_cours_seulement is True:
        requete = requete.where(Affectation.date_fin.is_(None))
    elif en_cours_seulement is False:
        requete = requete.where(Affectation.date_fin.is_not(None))
    if en_retard:
        requete = requete.where(Affectation.date_fin.is_(None), Affectation.date_retour_prevue.is_not(None),
                                Affectation.date_retour_prevue < utcnow())
    requete = appliquer_tri(requete.order_by(Affectation.date_debut.desc(), Affectation.id.desc()), tri,
                            COLONNES_TRI)
    items, total, page, page_size = paginer(db, requete, page, page_size)
    return [vers_out(a) for a in items], total, page, page_size


def _agent(db: Session, agent_id: int | None) -> Agent | None:
    if agent_id is None:
        return None
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise ErreurMetier("Agent inexistant.")
    if not agent.actif:
        raise ErreurMetier("Cet agent est désactivé.")
    return agent


def _changer_etat(db: Session, equipement_id: int, attendus: tuple[str, ...], valeurs: dict[str, object],
                  action: str) -> str:
    """UPDATE conditionnel ; renvoie l'état d'avant. Message clair si l'état ne permet pas l'action."""
    e = equipements.get(db, equipement_id)
    etat_avant = e.etat
    resultat = db.execute(
        update(Equipement)
        .where(Equipement.id == equipement_id, Equipement.etat.in_(attendus))
        .values(**valeurs, modifie_le=utcnow())
        .execution_options(synchronize_session=False)
    )
    if resultat.rowcount != 1:  # type: ignore[attr-defined]
        db.rollback()
        e = equipements.get(db, equipement_id)
        attendu = " ou ".join(LIBELLES_ETAT[a] for a in attendus)
        raise ErreurMetier(
            f"{action} impossible : l'équipement {e.identifiant} est {LIBELLES_ETAT.get(e.etat, e.etat)} "
            f"(il doit être {attendu})."
        )
    db.expire(e)
    return etat_avant


def _valider(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ErreurMetier("Cet équipement vient d'être affecté par une autre opération. Rechargez la fiche.") from exc


def affecter(db: Session, equipement_id: int, data: AffectationIn, operateur: Operateur | None) -> AffectationOut:
    """Équipement en stock → en service, chez un agent et/ou dans un service."""
    agent = _agent(db, data.agent_id)
    service = data.service or (agent.service if agent else None)
    etat_avant = _changer_etat(db, equipement_id, ("en_stock",),
                               {"etat": "en_service", "agent_id": data.agent_id, "service": service,
                                "emplacement": data.emplacement}, "Affectation")
    a = Affectation(equipement_id=equipement_id, type="affectation", agent_id=data.agent_id, service=service,
                    emplacement=data.emplacement, motif=data.motif,
                    responsable_id=operateur.id if operateur else None,
                    responsable_nom=operateur.nom_complet if operateur else None)
    db.add(a)
    db.flush()
    e = equipements.get(db, equipement_id)
    mouvements.enregistrer(db, e, "affectation", operateur, etat_avant=etat_avant, motif=data.motif,
                           agent_nom=agent.nom_complet if agent else None, affectation_id=a.id)
    journaliser(db, operateur, "AFFECTATION", "equipement", equipement_id, {
        "identifiant": e.identifiant, "agent": agent.nom_complet if agent else None, "service": service,
        "emplacement": data.emplacement})
    _valider(db)
    db.refresh(a)
    return vers_out(a)


def transferer(db: Session, equipement_id: int, data: AffectationIn, operateur: Operateur | None) -> AffectationOut:
    """Équipement en service : change de détenteur, de service ou d'emplacement (l'historique est conservé)."""
    agent = _agent(db, data.agent_id)
    service = data.service or (agent.service if agent else None)
    actuelle = en_cours(db, equipement_id)
    e = equipements.get(db, equipement_id)
    if (e.etat == "en_service" and e.agent_id == data.agent_id and e.service == service
            and (e.emplacement or None) == data.emplacement):
        raise ErreurMetier("Transfert inutile : l'équipement a déjà ce détenteur, ce service et cet emplacement.")
    etat_avant = _changer_etat(db, equipement_id, ("en_service",),
                               {"agent_id": data.agent_id, "service": service, "emplacement": data.emplacement},
                               "Transfert")
    maintenant = utcnow()
    ancien = None
    if actuelle is not None:
        ancien = actuelle.agent.nom_complet if actuelle.agent else actuelle.service
        actuelle.date_fin = maintenant
        actuelle.cloture_par = operateur.nom_complet if operateur else None
        db.flush()
    a = Affectation(equipement_id=equipement_id, type="affectation", agent_id=data.agent_id, service=service,
                    emplacement=data.emplacement, motif=data.motif, date_debut=maintenant,
                    responsable_id=operateur.id if operateur else None,
                    responsable_nom=operateur.nom_complet if operateur else None)
    db.add(a)
    db.flush()
    e = equipements.get(db, equipement_id)
    mouvements.enregistrer(db, e, "transfert", operateur, etat_avant=etat_avant, motif=data.motif,
                           agent_nom=agent.nom_complet if agent else None, affectation_id=a.id)
    journaliser(db, operateur, "TRANSFERT", "equipement", equipement_id, {
        "identifiant": e.identifiant, "de": ancien, "vers": agent.nom_complet if agent else service})
    _valider(db)
    db.refresh(a)
    return vers_out(a)


def preter(db: Session, equipement_id: int, data: PretIn, operateur: Operateur | None) -> AffectationOut:
    """Prêt temporaire d'un équipement en stock, avec date de retour prévue."""
    agent = _agent(db, data.agent_id)
    assert agent is not None
    retour = data.date_retour_prevue
    if retour.tzinfo is None:
        raise ErreurMetier("La date de retour prévue doit préciser le fuseau horaire.")
    if retour <= utcnow():
        raise ErreurMetier("La date de retour prévue doit être dans le futur.")
    etat_avant = _changer_etat(db, equipement_id, ("en_stock",),
                               {"etat": "en_pret", "agent_id": agent.id, "service": agent.service,
                                "emplacement": data.emplacement}, "Prêt")
    a = Affectation(equipement_id=equipement_id, type="pret", agent_id=agent.id, service=agent.service,
                    emplacement=data.emplacement, motif=data.motif, date_retour_prevue=retour,
                    responsable_id=operateur.id if operateur else None,
                    responsable_nom=operateur.nom_complet if operateur else None)
    db.add(a)
    db.flush()
    e = equipements.get(db, equipement_id)
    mouvements.enregistrer(db, e, "pret", operateur, etat_avant=etat_avant, motif=data.motif,
                           agent_nom=agent.nom_complet, affectation_id=a.id)
    journaliser(db, operateur, "PRET", "equipement", equipement_id, {
        "identifiant": e.identifiant, "agent": agent.nom_complet, "retour_prevu": retour.isoformat()})
    _valider(db)
    db.refresh(a)
    return vers_out(a)


def _cloturer_en_cours(db: Session, equipement_id: int, operateur: Operateur | None) -> Affectation | None:
    actuelle = en_cours(db, equipement_id)
    if actuelle is not None:
        actuelle.date_fin = utcnow()
        actuelle.cloture_par = operateur.nom_complet if operateur else None
    return actuelle


def retourner(db: Session, equipement_id: int, data: RetourIn, operateur: Operateur | None) -> AffectationOut | None:
    """Retour en stock (fin d'affectation ou de prêt) ou mise en réserve."""
    e = equipements.get(db, equipement_id)
    pret = e.etat == "en_pret"
    emplacement = data.emplacement or EMPLACEMENT_STOCK
    etat_avant = _changer_etat(db, equipement_id, ("en_service", "en_pret"),
                               {"etat": "en_stock", "agent_id": None, "service": None,
                                "emplacement": emplacement},
                               "Retour")
    actuelle = _cloturer_en_cours(db, equipement_id, operateur)
    detenteur = None
    if actuelle is not None:
        detenteur = actuelle.agent.nom_complet if actuelle.agent else actuelle.service
    db.flush()
    e = equipements.get(db, equipement_id)
    type_mvt = "fin_pret" if pret else data.type
    mouvements.enregistrer(db, e, type_mvt, operateur, etat_avant=etat_avant, motif=data.motif, agent_nom=detenteur,
                           affectation_id=actuelle.id if actuelle else None)
    action = "MISE_EN_RESERVE" if data.type == "mise_en_reserve" and not pret else "RETOUR"
    journaliser(db, operateur, action, "equipement", equipement_id, {
        "identifiant": e.identifiant, "detenteur": detenteur, "emplacement": emplacement})
    _valider(db)
    if actuelle is None:
        return None
    db.refresh(actuelle)
    return vers_out(actuelle)


def reformer(db: Session, equipement_id: int, data: ReformeIn, operateur: Operateur | None) -> None:
    """Sortie définitive du parc. L'équipement doit être en stock (retour enregistré au préalable)."""
    e = equipements.get(db, equipement_id)
    ouvertes = db.scalar(select(Intervention.numero).where(
        Intervention.equipement_id == equipement_id, Intervention.statut.in_(STATUTS_OUVERTS)).limit(1))
    if ouvertes:
        raise ErreurMetier(f"L'intervention {ouvertes} est encore ouverte : clôturez-la d'abord.")
    etat_avant = _changer_etat(db, equipement_id, ("en_stock",), {"etat": "reforme", "agent_id": None},
                               "Réforme")
    e = equipements.get(db, equipement_id)
    mouvements.enregistrer(db, e, "reforme", operateur, etat_avant=etat_avant, motif=data.motif)
    journaliser(db, operateur, "REFORME", "equipement", equipement_id,
                {"identifiant": e.identifiant, "motif": data.motif})
    _valider(db)


def get(db: Session, affectation_id: int) -> AffectationOut:
    a = db.get(Affectation, affectation_id)
    if a is None:
        raise Introuvable("Affectation introuvable.")
    return vers_out(a)
