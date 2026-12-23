"""Gestion des comptes, des rôles et des paramètres (Super Admin)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.auth.schemas import (
    CompteCreate,
    CompteOut,
    CompteUpdate,
    MatriceOut,
    MotDePasseProvisoireIn,
    ParametresIn,
    ParametresOut,
    RoleOut,
)
from app.auth.services import comptes as svc
from app.auth.services import parametres
from app.bases.auth import get_db_auth
from app.core.deps import CompteCourant, exiger
from app.core.permissions import LIBELLES_ROLES, MATRICE, PERMISSIONS
from app.magasin.schemas import Page

router = APIRouter(prefix="/admin", tags=["administration"])


@router.get("/comptes", response_model=Page[CompteOut], dependencies=[Depends(exiger("admin.comptes"))])
def lister(
    q: str | None = None,
    actif: bool | None = None,
    tri: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db_auth),
) -> Page[CompteOut]:
    items, total, page, page_size = svc.lister(db, q=q, actif=actif, tri=tri, page=page, page_size=page_size)
    return Page[CompteOut](items=items, total=total, page=page, page_size=page_size)


@router.post("/comptes", response_model=CompteOut, status_code=201)
def creer(
    data: CompteCreate, db: Session = Depends(get_db_auth), operateur: CompteCourant = Depends(exiger("admin.comptes"))
) -> CompteOut:
    return svc.vers_out(svc.creer(db, data, operateur))


@router.put("/comptes/{compte_id}", response_model=CompteOut)
def modifier(
    compte_id: int,
    data: CompteUpdate,
    db: Session = Depends(get_db_auth),
    operateur: CompteCourant = Depends(exiger("admin.comptes")),
) -> CompteOut:
    return svc.modifier(db, compte_id, data, operateur)


@router.put("/comptes/{compte_id}/mot-de-passe", status_code=204)
def mot_de_passe(
    compte_id: int,
    data: MotDePasseProvisoireIn,
    db: Session = Depends(get_db_auth),
    operateur: CompteCourant = Depends(exiger("admin.comptes")),
) -> Response:
    svc.mot_de_passe_provisoire(db, compte_id, data.nouveau_mot_de_passe, operateur)
    return Response(status_code=204)


@router.get("/roles", response_model=MatriceOut, dependencies=[Depends(exiger("admin.comptes"))])
def matrice() -> MatriceOut:
    return MatriceOut(
        permissions=PERMISSIONS,
        secteurs={
            secteur: [
                RoleOut(code=role, libelle=LIBELLES_ROLES.get(role, role), permissions=sorted(perms))
                for role, perms in roles.items()
            ]
            for secteur, roles in MATRICE.items()
        },
    )


@router.get("/parametres", response_model=ParametresOut, dependencies=[Depends(exiger("admin.parametres"))])
def lire_parametres(db: Session = Depends(get_db_auth)) -> ParametresOut:
    return parametres.tous(db)


@router.put("/parametres", response_model=ParametresOut)
def modifier_parametres(
    data: ParametresIn,
    db: Session = Depends(get_db_auth),
    operateur: CompteCourant = Depends(exiger("admin.parametres")),
) -> ParametresOut:
    return parametres.modifier(db, data, operateur)
