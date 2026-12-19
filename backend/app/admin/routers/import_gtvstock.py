"""Import de GTV Stock 1.1.0 : depuis l'assistant de premier lancement ou par le Super Admin."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.admin.schemas import RapportImport
from app.admin.services import import_gtvstock as svc
from app.admin.services import sauvegardes
from app.auth.services import installation
from app.bases.auth import get_db_auth
from app.core.deps import CompteCourant, exiger
from app.core.errors import ErreurMetier

router = APIRouter(prefix="/import-gtvstock", tags=["administration : import GTV Stock"])
router_assistant = APIRouter(prefix="/auth/installation", tags=["authentification"])


class SourceDetecteeIn(BaseModel):
    """L'import lit uniquement le dossier GTV Stock détecté sur ce poste (jamais un chemin envoyé)."""

    confirmation: bool


def _source_detectee():  # type: ignore[no-untyped-def]
    source = svc.source_detectee()
    if source is None:
        raise ErreurMetier("Aucune installation de GTV Stock n'a été trouvée sur ce poste (gtv_stock.db absent).", 404)
    return source


def _confirmer(data: SourceDetecteeIn) -> None:
    if not data.confirmation:
        raise ErreurMetier("Confirmez l'import des données de GTV Stock.")


async def _depuis_fichier(request: Request, operateur: CompteCourant | None) -> RapportImport:
    temporaire = sauvegardes.fichier_import_temporaire()
    try:
        taille = 0
        with temporaire.open("wb") as f:
            async for morceau in request.stream():
                taille += len(morceau)
                if taille > sauvegardes.TAILLE_MAX_IMPORT:
                    raise ErreurMetier("Fichier trop volumineux.", 413)
                f.write(morceau)
        if taille == 0:
            raise ErreurMetier("Fichier vide.")
        return await asyncio.to_thread(svc.importer, temporaire, operateur)
    finally:
        temporaire.unlink(missing_ok=True)


def _avant_installation(db: Session) -> None:
    if installation.est_installe(db):
        raise ErreurMetier("L'application est déjà installée : l'import se fait depuis Administration > "
                           "Sauvegardes, avec le compte Super Admin.", 409)


# ---------- Assistant de premier lancement (aucun compte encore) ----------
@router_assistant.post("/import-gtvstock", response_model=RapportImport)
async def assistant_import(data: SourceDetecteeIn, db: Session = Depends(get_db_auth)) -> RapportImport:
    _avant_installation(db)
    db.close()
    _confirmer(data)
    return await asyncio.to_thread(svc.importer, _source_detectee(), None)


@router_assistant.post("/import-gtvstock-fichier", response_model=RapportImport)
async def assistant_import_fichier(request: Request, db: Session = Depends(get_db_auth)) -> RapportImport:
    """Corps = archive .zip de sauvegarde GTV Stock."""
    _avant_installation(db)
    db.close()
    return await _depuis_fichier(request, None)


# ---------- Super Admin (base Magasin encore vide) ----------
@router.post("", response_model=RapportImport)
async def importer(data: SourceDetecteeIn,
                   operateur: CompteCourant = Depends(exiger("admin.sauvegardes"))) -> RapportImport:
    _confirmer(data)
    return await asyncio.to_thread(svc.importer, _source_detectee(), operateur)


@router.post("/fichier", response_model=RapportImport)
async def importer_fichier(request: Request,
                           operateur: CompteCourant = Depends(exiger("admin.sauvegardes"))) -> RapportImport:
    return await _depuis_fichier(request, operateur)
