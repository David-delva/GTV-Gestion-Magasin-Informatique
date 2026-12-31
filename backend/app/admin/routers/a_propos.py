"""Informations techniques : version, emplacement des données, bases, sauvegardes, journal technique."""
from __future__ import annotations

import sqlite3
import sys

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from app import __version__
from app.admin.schemas import AProposOut
from app.admin.services import sauvegardes as svc_sauvegardes
from app.bases import version_schema_fichier
from app.bases.registre import TOUTES
from app.config import (
    APP_NAME,
    dossier_documents_rh,
    dossier_photos_magasin,
    dossier_pieces_jointes,
    get_data_dir,
    get_log_path,
    is_frozen,
)
from app.core.deps import get_compte_courant
from app.core.errors import Introuvable
from app.core.deps import exiger

router = APIRouter(tags=["à propos"])


@router.get("/a-propos", response_model=AProposOut, dependencies=[Depends(get_compte_courant)])
def a_propos() -> AProposOut:
    bases: dict[str, int] = {}
    versions: dict[str, int] = {}
    for base in TOUTES:
        chemin = base.chemin
        bases[base.nom] = sum(
            f.stat().st_size for f in (chemin, chemin.with_name(chemin.name + "-wal")) if f.exists()
        )
        versions[base.nom] = version_schema_fichier(chemin) if chemin.exists() else 0
    photos = [f for f in dossier_photos_magasin().rglob("*") if f.is_file()]
    pieces = [f for f in dossier_pieces_jointes().rglob("*") if f.is_file()]
    documents = [f for f in dossier_documents_rh().rglob("*") if f.is_file()]
    sauvegardes = svc_sauvegardes.lister()
    return AProposOut(
        application=APP_NAME,
        version=__version__,
        dossier_donnees=str(get_data_dir()),
        bases=bases,
        versions_schemas=versions,
        nb_photos=len(photos),
        nb_pieces_jointes=len(pieces),
        nb_documents_rh=len(documents),
        taille_fichiers=sum(f.stat().st_size for f in photos + pieces + documents),
        nb_sauvegardes=len(sauvegardes),
        derniere_sauvegarde=sauvegardes[0].date if sauvegardes else None,
        fichier_journal=str(get_log_path()),
        python=sys.version.split()[0],
        sqlite=sqlite3.sqlite_version,
        mode="exe" if is_frozen() else "developpement",
    )


@router.get("/a-propos/journal-technique", dependencies=[Depends(exiger("admin.journaux"))])
def journal_technique() -> FileResponse:
    chemin = get_log_path()
    if not chemin.is_file():
        raise Introuvable("Aucun journal technique pour l'instant.")
    return FileResponse(chemin, media_type="text/plain; charset=utf-8", filename="gtvgestion.log")
