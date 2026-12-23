from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.deps import CompteCourant, exiger
from app.bases.magasin import get_db_magasin as get_db
from app.core.schemas import ActionMasseOut
from app.magasin.schemas import (
    ActionMasseMaterielIn,
    MaterielCreate,
    MaterielDetail,
    MaterielOut,
    MaterielUpdate,
    Page,
    ReferenceOut,
)
from app.magasin.services import materiels as svc

router = APIRouter(prefix="/materiels", tags=["magasin : matériels"])

EtatFiltre = Literal["disponible", "en_pret", "en_reparation", "hors_service"]


@router.get("", response_model=Page[MaterielOut], dependencies=[Depends(exiger("magasin.lecture"))])
def lister(
    q: str | None = None,
    categorie_id: int | None = None,
    etat: EtatFiltre | None = None,
    tri: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=500),
    db: Session = Depends(get_db),
) -> Page[MaterielOut]:
    items, total, page, page_size = svc.lister(
        db, q=q, categorie_id=categorie_id, etat=etat, tri=tri, page=page, page_size=page_size
    )
    return Page[MaterielOut](items=items, total=total, page=page, page_size=page_size)


@router.get("/prochaine-reference", response_model=ReferenceOut, dependencies=[Depends(exiger("magasin.lecture"))])
def prochaine_reference(categorie_id: int | None = None, db: Session = Depends(get_db)) -> ReferenceOut:
    reference, prefixe = svc.prochaine_reference(db, categorie_id)
    return ReferenceOut(reference=reference, prefixe=prefixe)


@router.post("/{materiel_id}/code-barre", response_model=MaterielOut)
def generer_code_barre(
    materiel_id: int, db: Session = Depends(get_db), operateur: CompteCourant = Depends(exiger("magasin.gestion"))
) -> MaterielOut:
    """Attribue un code-barre EAN-13 interne à un matériel qui n'en a pas."""
    return svc.generer_code_barre(db, materiel_id, operateur)


@router.get("/by-code/{code_barre}", response_model=MaterielOut, dependencies=[Depends(exiger("magasin.lecture"))])
def par_code(code_barre: str, db: Session = Depends(get_db)) -> MaterielOut:
    return svc.par_code_barre(db, code_barre)


@router.get("/{materiel_id}", response_model=MaterielDetail, dependencies=[Depends(exiger("magasin.lecture"))])
def detail(materiel_id: int, db: Session = Depends(get_db)) -> MaterielDetail:
    return svc.detail(db, materiel_id)


@router.post("/actions-masse", response_model=ActionMasseOut)
def actions_masse(
    data: ActionMasseMaterielIn,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.gestion")),
) -> ActionMasseOut:
    modifies, inchanges = svc.action_masse(db, data.ids, data.action, data.valeur, operateur)
    return ActionMasseOut(modifies=modifies, inchanges=inchanges)


@router.post("", response_model=MaterielOut, status_code=201)
def creer(
    data: MaterielCreate, db: Session = Depends(get_db), operateur: CompteCourant = Depends(exiger("magasin.gestion"))
) -> MaterielOut:
    return svc.creer(db, data, operateur)


@router.put("/{materiel_id}", response_model=MaterielOut)
def modifier(
    materiel_id: int,
    data: MaterielUpdate,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.gestion")),
) -> MaterielOut:
    return svc.modifier(db, materiel_id, data, operateur)


@router.delete("/{materiel_id}", status_code=204)
def supprimer(
    materiel_id: int, db: Session = Depends(get_db), operateur: CompteCourant = Depends(exiger("magasin.administration"))
) -> Response:
    svc.supprimer(db, materiel_id, operateur)
    return Response(status_code=204)
