from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.deps import CompteCourant, exiger
from app.bases.magasin import get_db_magasin as get_db
from app.magasin.schemas import CategorieIn, CategorieOut
from app.magasin.services import categories as svc

router = APIRouter(prefix="/categories", tags=["magasin : catégories"])


@router.get("", response_model=list[CategorieOut], dependencies=[Depends(exiger("magasin.lecture"))])
def lister(db: Session = Depends(get_db)) -> list[CategorieOut]:
    return svc.lister(db)


@router.post("", response_model=CategorieOut, status_code=201)
def creer(
    data: CategorieIn, db: Session = Depends(get_db), operateur: CompteCourant = Depends(exiger("magasin.gestion"))
) -> CategorieOut:
    return svc.creer(db, data, operateur)


@router.put("/{categorie_id}", response_model=CategorieOut)
def modifier(
    categorie_id: int,
    data: CategorieIn,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.gestion")),
) -> CategorieOut:
    return svc.modifier(db, categorie_id, data, operateur)


@router.delete("/{categorie_id}", status_code=204)
def supprimer(
    categorie_id: int, db: Session = Depends(get_db), operateur: CompteCourant = Depends(exiger("magasin.administration"))
) -> Response:
    svc.supprimer(db, categorie_id, operateur)
    return Response(status_code=204)
