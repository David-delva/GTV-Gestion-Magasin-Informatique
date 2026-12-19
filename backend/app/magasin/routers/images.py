from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.deps import CompteCourant, exiger
from app.core.errors import ErreurMetier
from app.bases.magasin import get_db_magasin as get_db
from app.magasin.schemas import ImageOut
from app.magasin.services import images as svc

router = APIRouter(prefix="/materiels/{materiel_id}/images", tags=["magasin : images"])


@router.get("", response_model=list[ImageOut], dependencies=[Depends(exiger("magasin.lecture"))])
def lister(materiel_id: int, db: Session = Depends(get_db)) -> list[ImageOut]:
    return svc.lister(db, materiel_id)


@router.post("", response_model=ImageOut, status_code=201)
async def ajouter(
    materiel_id: int,
    request: Request,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.gestion")),
) -> ImageOut:
    """Corps de la requête = contenu binaire de l'image (JPEG, PNG ou WebP, 5 Mo max)."""
    longueur = request.headers.get("content-length")
    if longueur and longueur.isdigit() and int(longueur) > svc.TAILLE_MAX:
        raise ErreurMetier("Image trop volumineuse (5 Mo maximum).", 413)
    donnees = bytearray()
    async for morceau in request.stream():
        donnees.extend(morceau)
        if len(donnees) > svc.TAILLE_MAX:
            raise ErreurMetier("Image trop volumineuse (5 Mo maximum).", 413)
    return svc.ajouter(db, materiel_id, bytes(donnees), operateur)


@router.get("/{nom}", dependencies=[Depends(exiger("magasin.lecture"))])
def fichier(materiel_id: int, nom: str, db: Session = Depends(get_db)) -> FileResponse:
    chemin, mime = svc.chemin(db, materiel_id, nom)
    return FileResponse(chemin, media_type=mime, headers={"Cache-Control": "private, max-age=86400"})


@router.delete("/{nom}", status_code=204)
def supprimer(
    materiel_id: int, nom: str, db: Session = Depends(get_db), operateur: CompteCourant = Depends(exiger("magasin.gestion"))
) -> Response:
    svc.supprimer(db, materiel_id, nom, operateur)
    return Response(status_code=204)
