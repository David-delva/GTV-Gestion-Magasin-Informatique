"""Sauvegardes, restauration et destination externe.

Créer et lister : Super Admin et administrateurs de secteur. Tout le reste : Super Admin.
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.admin.schemas import EtatSauvegardesOut, ResultatRestauration, SauvegardeOut
from app.admin.services import sauvegardes as svc
from app.core.deps import CompteCourant, exiger
from app.core.errors import ErreurMetier

router = APIRouter(prefix="/sauvegardes", tags=["administration : sauvegardes"])


class ConfirmationIn(BaseModel):
    confirmation: str = Field(min_length=1, max_length=20)


class DestinationIn(BaseModel):
    destination: str = Field(min_length=1, max_length=400)


def _confirmer(texte: str) -> None:
    if texte.strip().upper() != "RESTAURER":
        raise ErreurMetier("Confirmation manquante : tapez RESTAURER pour confirmer la restauration.")


@router.get("", response_model=EtatSauvegardesOut, dependencies=[Depends(exiger("admin.creer_sauvegarde"))])
def etat() -> EtatSauvegardesOut:
    return svc.etat()


@router.post("", response_model=SauvegardeOut, status_code=201)
async def creer(operateur: CompteCourant = Depends(exiger("admin.creer_sauvegarde"))) -> SauvegardeOut:
    return await asyncio.to_thread(svc.creer, "manuelle", operateur)


@router.post("/tester-destination", dependencies=[Depends(exiger("admin.sauvegardes"))])
def tester_destination(data: DestinationIn) -> dict[str, str]:
    return {"detail": svc.tester_destination(data.destination)}


@router.get("/{nom}")
def telecharger(nom: str, operateur: CompteCourant = Depends(exiger("admin.sauvegardes"))) -> FileResponse:
    svc.journaliser_telechargement(operateur, nom)
    return FileResponse(svc.chemin(nom), media_type="application/zip", filename=nom)


@router.delete("/{nom}", status_code=204)
def supprimer(nom: str, operateur: CompteCourant = Depends(exiger("admin.sauvegardes"))) -> Response:
    svc.supprimer(nom, operateur)
    return Response(status_code=204)


@router.post("/{nom}/copier-externe", response_model=SauvegardeOut)
async def copier_externe(nom: str, operateur: CompteCourant = Depends(exiger("admin.sauvegardes"))) -> SauvegardeOut:
    archive = svc.chemin(nom)
    resultat = await asyncio.to_thread(svc.copier_vers_externe, archive, operateur)
    if resultat is None:
        raise ErreurMetier("Aucune destination externe n'est configurée (Paramètres).")
    sortie = svc.vers_out(archive)
    sortie.copie_externe = resultat
    if not resultat:
        raise ErreurMetier(svc.etat().copie_externe.message or "Copie externe impossible.")
    return sortie


@router.post("/{nom}/restaurer", response_model=ResultatRestauration)
async def restaurer(
    nom: str, data: ConfirmationIn, operateur: CompteCourant = Depends(exiger("admin.sauvegardes"))
) -> ResultatRestauration:
    _confirmer(data.confirmation)
    archive = svc.chemin(nom)
    return await asyncio.to_thread(svc.restaurer, archive, operateur, nom)


@router.post("/restaurer-fichier", response_model=ResultatRestauration)
async def restaurer_fichier(
    request: Request, confirmation: str = "", operateur: CompteCourant = Depends(exiger("admin.sauvegardes"))
) -> ResultatRestauration:
    """Corps de la requête = contenu binaire d'une archive de sauvegarde (.zip) ; ?confirmation=RESTAURER."""
    _confirmer(confirmation)
    temporaire = svc.fichier_import_temporaire()
    try:
        await _recevoir(request, temporaire)
        return await asyncio.to_thread(svc.restaurer, temporaire, operateur, "fichier importé")
    finally:
        temporaire.unlink(missing_ok=True)


async def _recevoir(request: Request, cible) -> None:  # type: ignore[no-untyped-def]
    taille = 0
    with cible.open("wb") as f:
        async for morceau in request.stream():
            taille += len(morceau)
            if taille > svc.TAILLE_MAX_IMPORT:
                raise ErreurMetier("Fichier trop volumineux.", 413)
            f.write(morceau)
    if taille == 0:
        raise ErreurMetier("Fichier vide.")
