"""Photos des matériels : fichiers stockés dans <racine>\\files\\magasin\\photos\\<materiel_id>\\.

Pas de table dédiée : le dossier du matériel fait foi.
"""
from __future__ import annotations

import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import dossier_photos_magasin
from app.core.journal import Operateur
from app.core.errors import ErreurMetier, Introuvable
from app.magasin.models import Materiel
from app.magasin.schemas import ImageOut
from app.magasin.services.journal import journaliser

TAILLE_MAX = 5 * 1024 * 1024  # 5 Mo par image
NB_MAX = 10  # images par matériel
NOM_VALIDE = re.compile(r"^[0-9a-f]{32}\.(jpg|png|webp)$")
TYPES_MIME = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


def dossier_images(materiel_id: int) -> Path:
    return dossier_photos_magasin() / str(materiel_id)


def detecter_format(donnees: bytes) -> str | None:
    """Identifie le format réel par la signature du fichier (pas par l'extension annoncée)."""
    if donnees.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if donnees.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(donnees) >= 12 and donnees[:4] == b"RIFF" and donnees[8:12] == b"WEBP":
        return "webp"
    return None


def _verifier_materiel(db: Session, materiel_id: int) -> Materiel:
    m = db.get(Materiel, materiel_id)
    if m is None:
        raise Introuvable("Matériel introuvable.")
    return m


def _fichiers(materiel_id: int) -> list[Path]:
    dossier = dossier_images(materiel_id)
    if not dossier.is_dir():
        return []
    fichiers = [f for f in dossier.iterdir() if f.is_file() and NOM_VALIDE.match(f.name)]
    return sorted(fichiers, key=lambda f: (f.stat().st_mtime, f.name))


def _vers_out(f: Path) -> ImageOut:
    stat = f.stat()
    return ImageOut(
        nom=f.name,
        taille=stat.st_size,
        ajoute_le=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
    )


def lister(db: Session, materiel_id: int) -> list[ImageOut]:
    _verifier_materiel(db, materiel_id)
    return [_vers_out(f) for f in _fichiers(materiel_id)]


def ajouter(db: Session, materiel_id: int, donnees: bytes, operateur: Operateur | None = None) -> ImageOut:
    m = _verifier_materiel(db, materiel_id)
    if not donnees:
        raise ErreurMetier("Fichier vide.")
    if len(donnees) > TAILLE_MAX:
        raise ErreurMetier("Image trop volumineuse (5 Mo maximum).", 413)
    fmt = detecter_format(donnees)
    if fmt is None:
        raise ErreurMetier("Format non pris en charge : utilisez une image JPEG, PNG ou WebP.")
    if len(_fichiers(materiel_id)) >= NB_MAX:
        raise ErreurMetier(f"Nombre maximal d'images atteint ({NB_MAX} par matériel).")
    dossier = dossier_images(materiel_id)
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / f"{uuid.uuid4().hex}.{fmt}"
    temporaire = fichier.with_suffix(".tmp")
    temporaire.write_bytes(donnees)
    temporaire.replace(fichier)
    journaliser(db, operateur, "PHOTO_AJOUTEE", "materiel", materiel_id, {"reference": m.reference, "fichier": fichier.name})
    db.commit()
    return _vers_out(fichier)


def chemin(db: Session, materiel_id: int, nom: str) -> tuple[Path, str]:
    """Chemin d'une image existante + type MIME. Le nom est validé (aucune traversée de dossier)."""
    _verifier_materiel(db, materiel_id)
    if not NOM_VALIDE.match(nom):
        raise Introuvable("Image introuvable.")
    fichier = dossier_images(materiel_id) / nom
    if not fichier.is_file():
        raise Introuvable("Image introuvable.")
    return fichier, TYPES_MIME[nom.rsplit(".", 1)[1]]


def supprimer(db: Session, materiel_id: int, nom: str, operateur: Operateur | None = None) -> None:
    fichier, _ = chemin(db, materiel_id, nom)
    fichier.unlink()
    m = db.get(Materiel, materiel_id)
    journaliser(db, operateur, "PHOTO_SUPPRIMEE", "materiel", materiel_id,
                {"reference": m.reference if m else None, "fichier": nom})
    db.commit()


def supprimer_toutes(materiel_id: int) -> None:
    """Appelé après la suppression d'un matériel."""
    shutil.rmtree(dossier_images(materiel_id), ignore_errors=True)
