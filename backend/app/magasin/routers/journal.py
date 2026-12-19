from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import exiger
from app.bases.magasin import get_db_magasin as get_db
from app.magasin.schemas import ActionJournal, JournalOut, Page
from app.magasin.services import journal as svc

router = APIRouter(prefix="/journal", tags=["magasin : journal"], dependencies=[Depends(exiger("magasin.administration"))])


@router.get("", response_model=Page[JournalOut])
def lister(
    date_debut: date | None = None,
    date_fin: date | None = None,
    utilisateur_id: int | None = None,
    action: str | None = None,
    entite: str | None = None,
    q: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> Page[JournalOut]:
    items, total, page, page_size = svc.lister(
        db,
        date_debut=date_debut,
        date_fin=date_fin,
        utilisateur_id=utilisateur_id,
        action=action,
        entite=entite,
        q=q,
        page=page,
        page_size=page_size,
    )
    return Page[JournalOut](items=items, total=total, page=page, page_size=page_size)


@router.get("/actions", response_model=list[ActionJournal])
def actions() -> list[ActionJournal]:
    return [ActionJournal(code=c, libelle=l) for c, l in svc.LIBELLES_ACTIONS.items()]
