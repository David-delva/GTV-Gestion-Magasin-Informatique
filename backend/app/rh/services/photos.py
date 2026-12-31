"""Photos des agents : <racine>\\files\\rh\\photos\\<agent_id>\\<uuid>.jpg (voir app/core/photos.py)."""
from __future__ import annotations

import shutil
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import dossier_photos_rh
from app.core import photos
from app.core.journal import Operateur
from app.rh.schemas import AgentRhOut
from app.rh.services import agents
from app.rh.services.journal import journaliser


def _dossier(agent_id: int) -> Path:
    return dossier_photos_rh() / str(agent_id)


def contenu(db: Session, agent_id: int) -> bytes:
    a = agents.get(db, agent_id)
    return photos.lire(a, _dossier(a.id))


def enregistrer(db: Session, agent_id: int, donnees: bytes, operateur: Operateur) -> AgentRhOut:
    a = agents.get(db, agent_id)
    photos.poser(db, a, _dossier(a.id), donnees,
                 lambda: journaliser(db, operateur, "PHOTO_AJOUTEE", "agent", a.id, {"agent": a.nom_complet}))
    db.refresh(a)
    return agents.vers_out(db, a)


def retirer(db: Session, agent_id: int, operateur: Operateur) -> None:
    a = agents.get(db, agent_id)
    photos.enlever(db, a, _dossier(a.id),
                   lambda: journaliser(db, operateur, "PHOTO_SUPPRIMEE", "agent", a.id, {"agent": a.nom_complet}))


def supprimer_dossier(agent_id: int) -> None:
    """Appelé après la suppression définitive d'un agent."""
    shutil.rmtree(_dossier(agent_id), ignore_errors=True)
