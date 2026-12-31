"""Pièces jointes (factures, bons de livraison, rapports, photos) des équipements et interventions.

Fichiers dans <racine>\\files\\informatique\\pieces_jointes\\<equipement_id>\\<uuid>.<ext>. Le type réel
est contrôlé par le contenu (signature), jamais par l'extension annoncée.
"""
from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import dossier_pieces_jointes
from app.core.errors import ErreurMetier, Introuvable
from app.core.fichiers import NOM_FICHIER, TAILLE_MAX, TYPES_MIME, detecter_format, nom_affiche
from app.core.journal import Operateur
from app.informatique.models import PieceJointe
from app.informatique.schemas import PieceJointeOut
from app.informatique.services import equipements, interventions
from app.informatique.services.journal import journaliser

NB_MAX = 20  # par équipement ou intervention


def _cible(db: Session, entite: str, entite_id: int) -> tuple[int, str]:
    """(dossier équipement, libellé) de l'entité ; vérifie qu'elle existe."""
    if entite == "equipement":
        e = equipements.get(db, entite_id)
        return e.id, e.identifiant
    if entite == "intervention":
        i = interventions.get(db, entite_id)
        return i.equipement_id, i.numero
    raise Introuvable("Ressource introuvable.")


def vers_out(p: PieceJointe) -> PieceJointeOut:
    return PieceJointeOut(id=p.id, entite=p.entite, entite_id=p.entite_id,  # type: ignore[arg-type]
                          nom_original=p.nom_original, type_mime=p.type_mime, taille=p.taille,
                          ajoute_le=p.ajoute_le, ajoute_par=p.ajoute_par)


def lister(db: Session, entite: str, entite_id: int) -> list[PieceJointeOut]:
    _cible(db, entite, entite_id)
    return [vers_out(p) for p in db.scalars(select(PieceJointe).where(
        PieceJointe.entite == entite, PieceJointe.entite_id == entite_id).order_by(PieceJointe.ajoute_le))]


def ajouter(db: Session, entite: str, entite_id: int, nom: str | None, donnees: bytes,
            operateur: Operateur | None) -> PieceJointeOut:
    equipement_id, libelle = _cible(db, entite, entite_id)
    if not donnees:
        raise ErreurMetier("Fichier vide.")
    if len(donnees) > TAILLE_MAX:
        raise ErreurMetier("Fichier trop volumineux (10 Mo maximum).", 413)
    fmt = detecter_format(donnees)
    if fmt is None:
        raise ErreurMetier("Format non pris en charge : PDF, JPEG, PNG, WebP, texte, Word (.doc, .docx) ou Excel (.xlsx).")
    nb = db.scalar(select(func.count()).select_from(PieceJointe).where(
        PieceJointe.entite == entite, PieceJointe.entite_id == entite_id)) or 0
    if nb >= NB_MAX:
        raise ErreurMetier(f"Nombre maximal de pièces jointes atteint ({NB_MAX}).")
    dossier = dossier_pieces_jointes() / str(equipement_id)
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / f"{uuid.uuid4().hex}.{fmt}"
    temporaire = fichier.with_suffix(".tmp")
    temporaire.write_bytes(donnees)
    temporaire.replace(fichier)
    p = PieceJointe(entite=entite, entite_id=entite_id, equipement_id=equipement_id, fichier=fichier.name,
                    nom_original=nom_affiche(nom, fmt), type_mime=TYPES_MIME[fmt], taille=len(donnees),
                    ajoute_par=operateur.nom_complet if operateur else None)
    db.add(p)
    try:
        db.flush()
        journaliser(db, operateur, "PIECE_JOINTE_AJOUTEE", entite, entite_id,
                    {"objet": libelle, "fichier": p.nom_original, "taille": p.taille})
        db.commit()
    except Exception:
        db.rollback()
        fichier.unlink(missing_ok=True)
        raise
    return vers_out(p)


def get(db: Session, piece_id: int) -> tuple[PieceJointe, Path]:
    p = db.get(PieceJointe, piece_id)
    if p is None or not NOM_FICHIER.match(p.fichier):
        raise Introuvable("Pièce jointe introuvable.")
    chemin = dossier_pieces_jointes() / str(p.equipement_id) / p.fichier
    if not chemin.is_file():
        raise Introuvable("Fichier de la pièce jointe introuvable sur le disque.")
    return p, chemin


def supprimer(db: Session, piece_id: int, operateur: Operateur | None) -> None:
    p, chemin = get(db, piece_id)
    journaliser(db, operateur, "PIECE_JOINTE_SUPPRIMEE", p.entite, p.entite_id, {"fichier": p.nom_original})
    db.delete(p)
    db.commit()
    chemin.unlink(missing_ok=True)


def supprimer_dossier(equipement_id: int) -> None:
    shutil.rmtree(dossier_pieces_jointes() / str(equipement_id), ignore_errors=True)
