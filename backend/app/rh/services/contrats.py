"""Contrats : échéances, renouvellement chaîné, corbeille."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import Select, exists, func, nulls_last, or_, select
from sqlalchemy.orm import Session, aliased

from app.bases import utcnow
from app.core.commun import appliquer_tri, aujourd_hui_local, paginer
from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur, differences
from app.rh.models import Agent, Contrat, Service
from app.rh.schemas import ContratIn, ContratOut
from app.rh.services import agents
from app.rh.services.journal import journaliser

SEUIL_JOURS = 90
LIBELLES_TYPE = {
    "cdi": "CDI", "cdd": "CDD", "stage": "Stage", "pige": "Pige", "detachement": "Détachement", "autre": "Autre",
}


def etat(c: Contrat, renouvele: bool, aujourd_hui: date) -> tuple[str, int | None]:
    if renouvele:
        return "renouvele", None
    reste = (c.date_fin - aujourd_hui).days if c.date_fin is not None else None
    if c.date_debut > aujourd_hui:
        return "a_venir", reste
    if reste is None:
        return "en_cours", None
    if reste < 0:
        return "expire", reste
    return ("echeance" if reste <= SEUIL_JOURS else "en_cours"), reste


def _est_renouvele():  # type: ignore[no-untyped-def]
    """Vrai pour un contrat qui a un successeur (hors corbeille) : il n'alerte plus."""
    suivant = aliased(Contrat)
    return exists(select(suivant.id).where(suivant.remplace_id == Contrat.id, suivant.supprime_le.is_(None)))


def _renouveles(db: Session, ids: list[int]) -> set[int]:
    requete = select(Contrat.remplace_id).where(Contrat.remplace_id.in_(ids), Contrat.supprime_le.is_(None))
    return set(db.scalars(requete))  # type: ignore[arg-type]


def vers_liste(db: Session, contrats: list[Contrat]) -> list[ContratOut]:
    renouveles = _renouveles(db, [c.id for c in contrats])
    aujourd_hui = aujourd_hui_local()
    sortie: list[ContratOut] = []
    for c in contrats:
        code, reste = etat(c, c.id in renouveles, aujourd_hui)
        a = c.agent
        sortie.append(ContratOut(
            id=c.id, agent_id=c.agent_id, agent_nom=a.nom_complet, matricule=a.matricule,
            service_nom=a.service.nom if a.service else None, type=c.type,  # type: ignore[arg-type]
            reference=c.reference, date_debut=c.date_debut, date_fin=c.date_fin, note=c.note,
            etat=code, jours_restants=reste, remplace_id=c.remplace_id,  # type: ignore[arg-type]
        ))
    return sortie


def vers_out(db: Session, c: Contrat) -> ContratOut:
    return vers_liste(db, [c])[0]


def get(db: Session, contrat_id: int) -> Contrat:
    c = db.get(Contrat, contrat_id)
    if c is None or c.supprime_le is not None or c.agent.supprime_le is not None:
        raise Introuvable("Contrat introuvable.")
    return c


def requete_echeance(echeance: str) -> Select[tuple[Contrat]]:
    """Contrats à surveiller : « expire » ou fin dans les 30, 60 ou 90 jours (non renouvelés, agent présent)."""
    aujourd_hui = aujourd_hui_local()
    requete = (
        select(Contrat)
        .join(Agent, Agent.id == Contrat.agent_id)
        .where(Contrat.supprime_le.is_(None), Agent.supprime_le.is_(None), Agent.actif.is_(True),
               Contrat.date_fin.is_not(None), ~_est_renouvele())
        .order_by(Contrat.date_fin, Contrat.id)
    )
    if echeance == "expire":
        return requete.where(Contrat.date_fin < aujourd_hui)
    return requete.where(Contrat.date_fin >= aujourd_hui,
                         Contrat.date_fin <= aujourd_hui + timedelta(days=int(echeance)))


def lister(
    db: Session, *, echeance: str | None = None, q: str | None = None, service_id: int | None = None,
    type_: str | None = None, agent_id: int | None = None, tri: str | None = None, page: int = 1,
    page_size: int = 50,
) -> tuple[list[ContratOut], int, int, int]:
    if echeance:
        requete = requete_echeance(echeance).outerjoin(Service, Service.id == Agent.service_id)
    else:
        requete = (
            select(Contrat)
            .join(Agent, Agent.id == Contrat.agent_id)
            .outerjoin(Service, Service.id == Agent.service_id)
            .where(Contrat.supprime_le.is_(None), Agent.supprime_le.is_(None))
            .order_by(nulls_last(Contrat.date_fin.asc()), func.lower(Agent.nom_complet), Contrat.id)
        )
    if service_id is not None:
        requete = requete.where(Agent.service_id == service_id)
    if agent_id is not None:
        requete = requete.where(Contrat.agent_id == agent_id)
    if type_:
        requete = requete.where(Contrat.type == type_)
    if q and q.strip():
        motif = f"%{q.strip().lower()}%"
        requete = requete.where(or_(
            func.lower(Agent.nom_complet).like(motif), func.lower(Agent.matricule).like(motif),
            func.lower(Contrat.reference).like(motif),
        ))
    colonnes = {
        "agent": func.lower(Agent.nom_complet), "service": func.lower(Service.nom), "type": Contrat.type,
        "date_debut": Contrat.date_debut, "date_fin": Contrat.date_fin,
    }
    items, total, page, page_size = paginer(db, appliquer_tri(requete, tri, colonnes), page, page_size)
    return vers_liste(db, items), total, page, page_size


def creer(db: Session, agent_id: int, data: ContratIn, operateur: Operateur) -> ContratOut:
    a = agents.get(db, agent_id)
    c = Contrat(agent_id=a.id, **data.model_dump())
    db.add(c)
    db.flush()
    journaliser(db, operateur, "CONTRAT_CREE", "contrat", c.id,
                {"agent": a.nom_complet, "type": LIBELLES_TYPE[c.type], "debut": c.date_debut, "fin": c.date_fin})
    db.commit()
    db.refresh(c)
    return vers_out(db, c)


def modifier(db: Session, contrat_id: int, data: ContratIn, operateur: Operateur) -> ContratOut:
    c = get(db, contrat_id)
    champs = data.model_dump()
    avant = {k: getattr(c, k) for k in champs}
    for cle, valeur in champs.items():
        setattr(c, cle, valeur)
    modifs = differences(avant, champs)
    if modifs:
        journaliser(db, operateur, "CONTRAT_MODIFIE", "contrat", c.id, {"agent": c.agent.nom_complet, **modifs})
    db.commit()
    return vers_out(db, c)


def renouveler(db: Session, contrat_id: int, data: ContratIn, operateur: Operateur) -> ContratOut:
    ancien = get(db, contrat_id)
    if _renouveles(db, [ancien.id]):
        raise ErreurMetier("Ce contrat a déjà été renouvelé.")
    if data.date_debut <= ancien.date_debut:
        raise ErreurMetier("Le nouveau contrat doit commencer après le début de l'ancien.")
    nouveau = Contrat(agent_id=ancien.agent_id, remplace_id=ancien.id, **data.model_dump())
    db.add(nouveau)
    db.flush()
    journaliser(db, operateur, "CONTRAT_RENOUVELE", "contrat", nouveau.id,
                {"agent": ancien.agent.nom_complet, "ancienne fin": ancien.date_fin, "debut": nouveau.date_debut,
                 "fin": nouveau.date_fin})
    db.commit()
    db.refresh(nouveau)
    return vers_out(db, nouveau)


def mettre_a_la_corbeille(db: Session, contrat_id: int, operateur: Operateur) -> None:
    c = get(db, contrat_id)
    c.supprime_le = utcnow()
    c.supprime_par = operateur.nom_complet
    journaliser(db, operateur, "CORBEILLE_AJOUT", "contrat", c.id,
                {"agent": c.agent.nom_complet, "type": LIBELLES_TYPE[c.type]})
    db.commit()
