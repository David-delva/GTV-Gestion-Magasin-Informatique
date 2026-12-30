"""Photos de personnes, communes aux secteurs : <dossier>\\<uuid>.jpg.

L'image reçue n'est jamais conservée telle quelle : elle est redressée, réduite et réenregistrée en JPEG,
sans ses métadonnées (date, appareil, position). L'enregistrement qui la porte a un attribut « photo »
(nom du fichier).
"""
from __future__ import annotations

import io
import re
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from app.core.errors import ErreurMetier, Introuvable
from app.core.fichiers import TAILLE_MAX, detecter_format

NOM_PHOTO = re.compile(r"^[0-9a-f]{32}\.jpg$")
DIMENSIONS_MAX = (1000, 1200)
PIXELS_MAX = 40_000_000
REFUS = "Photo illisible : utilisez une image JPEG, PNG ou WebP."


def normaliser(donnees: bytes) -> bytes:
    """Contrôle l'image reçue et la réenregistre : redressée, réduite, sans métadonnées."""
    if not donnees:
        raise ErreurMetier("Fichier vide.")
    if len(donnees) > TAILLE_MAX:
        raise ErreurMetier("Photo trop volumineuse (10 Mo maximum).", 413)
    if detecter_format(donnees) not in ("jpg", "png", "webp"):
        raise ErreurMetier(REFUS)
    try:
        with Image.open(io.BytesIO(donnees), formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > PIXELS_MAX:
                raise ErreurMetier("Photo trop grande (40 mégapixels maximum).", 413)
            droite = ImageOps.exif_transpose(image).convert("RGBA")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise ErreurMetier(REFUS) from None
    # Fond blanc sous les zones transparentes (le JPEG n'a pas de transparence)
    fond = Image.new("RGB", droite.size, "white")
    fond.paste(droite, mask=droite.getchannel("A"))
    fond.thumbnail(DIMENSIONS_MAX, Image.Resampling.LANCZOS)
    sortie = io.BytesIO()
    fond.save(sortie, "JPEG", quality=88, optimize=True)
    return sortie.getvalue()


def _ecrire(dossier: Path, image: bytes) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / f"{uuid.uuid4().hex}.jpg"
    temporaire = fichier.with_suffix(".tmp")
    temporaire.write_bytes(image)
    temporaire.replace(fichier)
    return fichier


def _effacer(dossier: Path, nom: str | None) -> None:
    if nom and NOM_PHOTO.match(nom):
        (dossier / nom).unlink(missing_ok=True)


def lire(objet: Any, dossier: Path) -> bytes:
    if objet.photo is None:
        raise Introuvable("Aucune photo.")
    fichier = dossier / objet.photo
    if not NOM_PHOTO.match(objet.photo) or not fichier.is_file():
        raise Introuvable("Fichier introuvable sur le disque.")
    return fichier.read_bytes()


def poser(db: Session, objet: Any, dossier: Path, donnees: bytes, noter: Callable[[], None]) -> None:
    """Enregistre la nouvelle photo ; l'ancienne n'est effacée qu'une fois la base à jour."""
    fichier = _ecrire(dossier, normaliser(donnees))
    ancienne = objet.photo
    objet.photo = fichier.name
    try:
        noter()
        db.commit()
    except Exception:
        db.rollback()
        fichier.unlink(missing_ok=True)
        raise
    _effacer(dossier, ancienne)


def enlever(db: Session, objet: Any, dossier: Path, noter: Callable[[], None]) -> None:
    if objet.photo is None:
        raise Introuvable("Aucune photo.")
    ancienne = objet.photo
    objet.photo = None
    noter()
    db.commit()
    _effacer(dossier, ancienne)
