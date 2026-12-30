"""Historique de la direction : qui a dirigé la chaîne, depuis la RTG.

Portraits : <racine>\\files\\rh\\portraits\\<id>\\<uuid>.jpg. Une personne reliée à sa fiche du personnel
et sans portrait propre apparaît avec la photo de cette fiche.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.bases import utcnow
from app.config import dossier_portraits_rh
from app.core import photos
from app.core.errors import Introuvable
from app.core.journal import Operateur
from app.rh.models import Agent, Dirigeant
from app.rh.schemas import DirigeantIn, DirigeantOut
from app.rh.services import agents
from app.rh.services.journal import journaliser


def _dossier(dirigeant_id: int) -> Path:
    return dossier_portraits_rh() / str(dirigeant_id)


def get(db: Session, dirigeant_id: int) -> Dirigeant:
    d = db.get(Dirigeant, dirigeant_id)
    if d is None or d.supprime_le is not None:
        raise Introuvable("Dirigeant introuvable.")
    return d


def vers_out(db: Session, d: Dirigeant) -> DirigeantOut:
    agent = db.get(Agent, d.agent_id) if d.agent_id is not None else None
    if agent is not None and agent.supprime_le is not None:
        agent = None
    return DirigeantOut(
        id=d.id, nom=d.nom, fonction=d.fonction, epoque=d.epoque, periode=d.periode,  # type: ignore[arg-type]
        annee_debut=d.annee_debut, note=d.note, en_fonction=d.en_fonction, a_confirmer=d.a_confirmer,
        agent_id=d.agent_id, agent_nom=agent.nom_complet if agent else None,
        agent_photo=agent.photo if agent else None, photo=d.photo,
    )


def lister(db: Session) -> list[DirigeantOut]:
    """Du plus récent au plus ancien ; à année égale, le dernier ajouté d'abord."""
    lignes = db.scalars(
        select(Dirigeant).where(Dirigeant.supprime_le.is_(None))
        .order_by(Dirigeant.en_fonction.desc(), Dirigeant.annee_debut.desc().nulls_last(), Dirigeant.id.desc())
    )
    return [vers_out(db, d) for d in lignes]


def creer(db: Session, data: DirigeantIn, operateur: Operateur) -> DirigeantOut:
    if data.agent_id is not None:
        agents.get(db, data.agent_id)
    d = Dirigeant(**data.model_dump())
    db.add(d)
    db.flush()
    journaliser(db, operateur, "DIRIGEANT_AJOUTE", "dirigeant", d.id, {"dirigeant": d.nom})
    db.commit()
    return vers_out(db, d)


def modifier(db: Session, dirigeant_id: int, data: DirigeantIn, operateur: Operateur) -> DirigeantOut:
    d = get(db, dirigeant_id)
    # Un lien inchangé est gardé même si la fiche est momentanément à la corbeille
    if data.agent_id is not None and data.agent_id != d.agent_id:
        agents.get(db, data.agent_id)
    for champ, valeur in data.model_dump().items():
        setattr(d, champ, valeur)
    journaliser(db, operateur, "DIRIGEANT_MODIFIE", "dirigeant", d.id, {"dirigeant": d.nom})
    db.commit()
    return vers_out(db, d)


def mettre_a_la_corbeille(db: Session, dirigeant_id: int, operateur: Operateur) -> None:
    d = get(db, dirigeant_id)
    d.supprime_le = utcnow()
    d.supprime_par = operateur.nom_complet
    journaliser(db, operateur, "CORBEILLE_AJOUT", "dirigeant", d.id, {"element": d.nom})
    db.commit()


# ---------- Portrait ----------
def portrait(db: Session, dirigeant_id: int) -> bytes:
    d = get(db, dirigeant_id)
    return photos.lire(d, _dossier(d.id))


def enregistrer_portrait(db: Session, dirigeant_id: int, donnees: bytes, operateur: Operateur) -> DirigeantOut:
    d = get(db, dirigeant_id)
    photos.poser(db, d, _dossier(d.id), donnees,
                 lambda: journaliser(db, operateur, "PORTRAIT_AJOUTE", "dirigeant", d.id, {"dirigeant": d.nom}))
    return vers_out(db, d)


def retirer_portrait(db: Session, dirigeant_id: int, operateur: Operateur) -> None:
    d = get(db, dirigeant_id)
    photos.enlever(db, d, _dossier(d.id),
                   lambda: journaliser(db, operateur, "PORTRAIT_SUPPRIME", "dirigeant", d.id, {"dirigeant": d.nom}))


def supprimer_dossier(dirigeant_id: int) -> None:
    """Appelé après la suppression définitive d'une entrée."""
    shutil.rmtree(_dossier(dirigeant_id), ignore_errors=True)
