"""Qui voit quoi : le seul endroit où le périmètre d'un chef de service est calculé."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import CompteCourant
from app.rh.models import Agent, Service


def agent_du_compte(db: Session, compte_id: int) -> Agent | None:
    """Dossier d'agent relié à ce compte (hors corbeille)."""
    return db.scalar(select(Agent).where(Agent.compte_id == compte_id, Agent.supprime_le.is_(None)))


def services_visibles(db: Session, compte: CompteCourant) -> list[int] | None:
    """None : tout le personnel. Sinon les services dont ce compte est le chef (liste vide : aucun)."""
    if compte.peut("rh.lecture"):
        return None
    requete = (
        select(Service.id)
        .join(Agent, Agent.id == Service.chef_agent_id)
        .where(Agent.compte_id == compte.id, Agent.actif.is_(True), Agent.supprime_le.is_(None),
               Service.actif.is_(True))
        .order_by(Service.nom)
    )
    return list(db.scalars(requete))
