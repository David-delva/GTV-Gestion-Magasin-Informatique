from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.bases.magasin import get_db_magasin as get_db
from app.core.deps import CompteCourant, exiger
from app.core.fichiers import TAILLE_MAX
from app.informatique.routers.commun import lire_corps, piece
from app.magasin.schemas import EmprunteurCreate, EmprunteurOut, EmprunteurUpdate, Page
from app.magasin.services import emprunteurs as svc

router = APIRouter(prefix="/emprunteurs", tags=["magasin : emprunteurs"])


@router.get("", response_model=Page[EmprunteurOut], dependencies=[Depends(exiger("magasin.lecture"))])
def lister(
    actif: bool | None = None,
    q: str | None = None,
    service: str | None = None,
    tri: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=500),
    db: Session = Depends(get_db),
) -> Page[EmprunteurOut]:
    items, total, page, page_size = svc.lister(db, actif=actif, q=q, service=service, tri=tri, page=page, page_size=page_size)
    return Page[EmprunteurOut](items=items, total=total, page=page, page_size=page_size)


@router.get("/{emprunteur_id}", response_model=EmprunteurOut, dependencies=[Depends(exiger("magasin.lecture"))])
def detail(emprunteur_id: int, db: Session = Depends(get_db)) -> EmprunteurOut:
    return svc.get(db, emprunteur_id)


@router.post("", response_model=EmprunteurOut, status_code=201)
def creer(
    data: EmprunteurCreate,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.emprunteurs")),
) -> EmprunteurOut:
    return svc.creer(db, data, operateur)


@router.put("/{emprunteur_id}", response_model=EmprunteurOut)
def modifier(
    emprunteur_id: int,
    data: EmprunteurUpdate,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.emprunteurs")),
) -> EmprunteurOut:
    return svc.modifier(db, emprunteur_id, data, operateur)


# ---------- Photo ----------
@router.get("/{emprunteur_id}/photo", dependencies=[Depends(exiger("magasin.lecture"))])
def photo(emprunteur_id: int, db: Session = Depends(get_db)) -> Response:
    return piece(svc.photo(db, emprunteur_id), "image/jpeg", f"emprunteur_{emprunteur_id}.jpg", True)


@router.put("/{emprunteur_id}/photo", response_model=EmprunteurOut)
async def enregistrer_photo(
    emprunteur_id: int,
    request: Request,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.emprunteurs")),
) -> EmprunteurOut:
    """Corps = contenu binaire de l'image (JPEG, PNG ou WebP, 10 Mo max)."""
    donnees = await lire_corps(request, TAILLE_MAX, "Photo trop volumineuse (10 Mo maximum).")
    return svc.enregistrer_photo(db, emprunteur_id, donnees, operateur)


@router.delete("/{emprunteur_id}/photo", status_code=204)
def retirer_photo(
    emprunteur_id: int,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.emprunteurs")),
) -> Response:
    svc.retirer_photo(db, emprunteur_id, operateur)
    return Response(status_code=204)
