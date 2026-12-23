from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import CompteCourant, exiger
from app.bases.magasin import get_db_magasin as get_db
from app.magasin.schemas import MouvementOut, Page, RetourIn, SortieIn
from app.magasin.services import mouvements as svc

router = APIRouter(prefix="/mouvements", tags=["magasin : mouvements"])


@router.post("/sortie", response_model=MouvementOut, status_code=201)
def sortie(
    data: SortieIn,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.mouvements")),
) -> MouvementOut:
    return svc.enregistrer_sortie(db, data, operateur)


@router.post("/{mouvement_id}/retour", response_model=MouvementOut)
def retour(
    mouvement_id: int,
    data: RetourIn,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.mouvements")),
) -> MouvementOut:
    return svc.enregistrer_retour(db, mouvement_id, data, operateur)


@router.get("", response_model=Page[MouvementOut], dependencies=[Depends(exiger("magasin.lecture"))])
def lister(
    materiel_id: int | None = None,
    emprunteur_id: int | None = None,
    en_cours: bool | None = None,
    en_retard: bool | None = None,
    date_debut: date | None = None,
    date_fin: date | None = None,
    tri: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=500),
    db: Session = Depends(get_db),
) -> Page[MouvementOut]:
    items, total, page, page_size = svc.lister(
        db,
        materiel_id=materiel_id,
        emprunteur_id=emprunteur_id,
        en_cours=en_cours,
        en_retard=en_retard,
        date_debut=date_debut,
        date_fin=date_fin,
        tri=tri,
        page=page,
        page_size=page_size,
    )
    return Page[MouvementOut](items=items, total=total, page=page, page_size=page_size)


@router.get("/en-cours", response_model=list[MouvementOut], dependencies=[Depends(exiger("magasin.lecture"))])
def en_cours(db: Session = Depends(get_db)) -> list[MouvementOut]:
    return svc.en_cours(db)


@router.get("/retards", response_model=list[MouvementOut], dependencies=[Depends(exiger("magasin.lecture"))])
def retards(db: Session = Depends(get_db)) -> list[MouvementOut]:
    return svc.retards(db)


@router.get("/{mouvement_id}", response_model=MouvementOut, dependencies=[Depends(exiger("magasin.lecture"))])
def detail(mouvement_id: int, db: Session = Depends(get_db)) -> MouvementOut:
    return svc.get(db, mouvement_id)
