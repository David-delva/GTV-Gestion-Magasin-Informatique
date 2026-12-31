"""Agents : personnes à qui les équipements sont affectés."""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.config import dossier_photos_agents_info
from app.core import photos
from app.core.commun import paginer
from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur, differences
from app.informatique.models import Agent, Equipement
from app.informatique.schemas import AgentIn, AgentOut, AgentUpdate
from app.informatique.services.journal import journaliser
from app.core.commun import appliquer_tri


def vers_out(db: Session, a: Agent) -> AgentOut:
    nb = db.scalar(select(func.count()).select_from(Equipement).where(Equipement.agent_id == a.id)) or 0
    return AgentOut(
        id=a.id, nom_complet=a.nom_complet, matricule=a.matricule, service=a.service, fonction=a.fonction,
        bureau=a.bureau, email=a.email, telephone=a.telephone, actif=a.actif, nb_equipements=nb, photo=a.photo,
    )


def get(db: Session, agent_id: int) -> Agent:
    a = db.get(Agent, agent_id)
    if a is None:
        raise Introuvable("Agent introuvable.")
    return a


COLONNES_TRI = {
    "nom_complet": func.lower(Agent.nom_complet),
    "matricule": Agent.matricule,
    "service": func.lower(Agent.service),
    "fonction": func.lower(Agent.fonction),
    "actif": Agent.actif,
}


def lister(
    db: Session, *, q: str | None = None, service: str | None = None, actif: bool | None = None,
    tri: str | None = None, page: int = 1, page_size: int = 50,
) -> tuple[list[AgentOut], int, int, int]:
    requete = select(Agent)
    if actif is not None:
        requete = requete.where(Agent.actif == actif)
    if service:
        requete = requete.where(func.lower(Agent.service) == service.strip().lower())
    if q and q.strip():
        motif = f"%{q.strip().lower()}%"
        requete = requete.where(or_(
            func.lower(Agent.nom_complet).like(motif), func.lower(Agent.matricule).like(motif),
            func.lower(Agent.service).like(motif), func.lower(Agent.fonction).like(motif),
        ))
    items, total, page, page_size = paginer(
        db, appliquer_tri(requete.order_by(Agent.nom_complet, Agent.id), tri, COLONNES_TRI), page, page_size)
    return [vers_out(db, a) for a in items], total, page, page_size


def _verifier_matricule(db: Session, matricule: str | None, exclure: int | None = None) -> None:
    if not matricule:
        return
    req = select(Agent.id).where(func.upper(Agent.matricule) == matricule.upper())
    if exclure is not None:
        req = req.where(Agent.id != exclure)
    if db.scalar(req) is not None:
        raise ErreurMetier("Ce matricule est déjà attribué à un autre agent.")


def creer(db: Session, data: AgentIn, operateur: Operateur | None) -> AgentOut:
    _verifier_matricule(db, data.matricule)
    a = Agent(**data.model_dump())
    db.add(a)
    db.flush()
    journaliser(db, operateur, "AGENT_CREE", "agent", a.id, {"nom": a.nom_complet, "service": a.service})
    db.commit()
    return vers_out(db, a)


def modifier(db: Session, agent_id: int, data: AgentUpdate, operateur: Operateur | None) -> AgentOut:
    a = get(db, agent_id)
    champs = data.model_dump(exclude_unset=True)
    if "nom_complet" in champs and not champs["nom_complet"]:
        raise ErreurMetier("Le nom complet est obligatoire.")
    if champs.get("actif") is False and db.scalar(select(Equipement.id).where(Equipement.agent_id == a.id).limit(1)):
        raise ErreurMetier("Cet agent détient encore des équipements : enregistrez d'abord leur retour.")
    _verifier_matricule(db, champs.get("matricule"), exclure=a.id)
    avant = {k: getattr(a, k) for k in champs}
    for cle, valeur in champs.items():
        setattr(a, cle, valeur)
    modifs = differences(avant, champs)
    if modifs:
        journaliser(db, operateur, "AGENT_MODIFIE", "agent", a.id, {"nom": a.nom_complet, **modifs})
    db.commit()
    return vers_out(db, a)


# ---------- Photo ----------
def _dossier(agent_id: int) -> Path:
    return dossier_photos_agents_info() / str(agent_id)


def photo(db: Session, agent_id: int) -> bytes:
    a = get(db, agent_id)
    return photos.lire(a, _dossier(a.id))


def enregistrer_photo(db: Session, agent_id: int, donnees: bytes, operateur: Operateur) -> AgentOut:
    a = get(db, agent_id)
    photos.poser(db, a, _dossier(a.id), donnees,
                 lambda: journaliser(db, operateur, "PHOTO_AJOUTEE", "agent", a.id, {"nom": a.nom_complet}))
    return vers_out(db, a)


def retirer_photo(db: Session, agent_id: int, operateur: Operateur) -> None:
    a = get(db, agent_id)
    photos.enlever(db, a, _dossier(a.id),
                   lambda: journaliser(db, operateur, "PHOTO_SUPPRIMEE", "agent", a.id, {"nom": a.nom_complet}))
