from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.bases.magasin import get_db_magasin as get_db
from app.core.deps import CompteCourant, exiger
from app.magasin.schemas import EmprunteurCreate, EmprunteurOut, EmprunteurUpdate, Page
from app.magasin.services import emprunteurs as svc

router = APIRouter(prefix="/emprunteurs", tags=["magasin : emprunteurs"])


@router.get("", response_model=Page[EmprunteurOut], dependencies=[Depends(exiger("magasin.lecture"))])
def lister(
    actif: bool | None = None,
    q: str | None = None,
    tri: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=500),
    db: Session = Depends(get_db),
) -> Page[EmprunteurOut]:
    items, total, page, page_size = svc.lister(db, actif=actif, q=q, tri=tri, page=page, page_size=page_size)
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
