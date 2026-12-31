"""Supervision (Super Admin) : tableau de bord général, journaux consolidés, alerte d'horloge."""
from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.admin.schemas import TableauBordGeneral
from app.admin.services import journaux, tableau_bord
from app.auth.schemas import ActionJournal, JournalOut
from app.auth.services import horloge
from app.bases.auth import get_db_auth
from app.bases.informatique import get_db_info
from app.bases.magasin import get_db_magasin
from app.bases.rh import get_db_rh
from app.core.deps import exiger
from app.core.schemas import Page

router = APIRouter(tags=["administration : supervision"])


@router.get("/tableau-bord", response_model=TableauBordGeneral, dependencies=[Depends(exiger("admin.tableau_bord"))])
def tableau(
    db_auth: Session = Depends(get_db_auth), db_magasin: Session = Depends(get_db_magasin),
    db_info: Session = Depends(get_db_info),
) -> TableauBordGeneral:
    return tableau_bord.calculer(db_auth, db_magasin, db_info)


@router.get("/journaux", response_model=Page[JournalOut], dependencies=[Depends(exiger("admin.journaux"))])
def lister_journaux(
    secteur: Literal["securite", "magasin", "informatique", "rh"] | None = None,
    date_debut: date | None = None, date_fin: date | None = None, utilisateur_id: int | None = None,
    action: str | None = None, q: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
    db_auth: Session = Depends(get_db_auth), db_magasin: Session = Depends(get_db_magasin),
    db_info: Session = Depends(get_db_info), db_rh: Session = Depends(get_db_rh),
) -> Page[JournalOut]:
    items, total, page, page_size = journaux.lister(
        {"securite": db_auth, "magasin": db_magasin, "informatique": db_info, "rh": db_rh}, secteur=secteur,
        date_debut=date_debut, date_fin=date_fin, utilisateur_id=utilisateur_id, action=action, q=q,
        page=page, page_size=page_size)
    return Page[JournalOut](items=items, total=total, page=page, page_size=page_size)


@router.get("/journaux/actions", response_model=list[ActionJournal], dependencies=[Depends(exiger("admin.journaux"))])
def actions_journaux() -> list[ActionJournal]:
    return journaux.actions()


@router.post("/horloge/acquitter", status_code=204, dependencies=[Depends(exiger("admin.parametres"))])
def acquitter_horloge(db: Session = Depends(get_db_auth)) -> Response:
    """Le Super Admin a vérifié la date et l'heure du poste : l'alerte disparaît."""
    horloge.acquitter(db)
    return Response(status_code=204)
