from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import CompteCourant, exiger
from app.bases.magasin import get_db_magasin as get_db
from app.magasin.schemas import InventaireDebutIn, InventaireDetail, InventaireResume, ScanInventaireIn, ScanInventaireOut
from app.magasin.services import inventaires as svc

router = APIRouter(prefix="/inventaires", tags=["magasin : inventaires"])


@router.get("", response_model=list[InventaireResume], dependencies=[Depends(exiger("magasin.lecture"))])
def lister(db: Session = Depends(get_db)) -> list[InventaireResume]:
    return svc.lister(db)


@router.post("", response_model=InventaireResume, status_code=201)
def demarrer(
    data: InventaireDebutIn,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.inventaire")),
) -> InventaireResume:
    return svc.demarrer(db, operateur, data.remarque)


@router.get("/{ref}", response_model=InventaireDetail, dependencies=[Depends(exiger("magasin.lecture"))])
def detail(ref: str, db: Session = Depends(get_db)) -> InventaireDetail:
    return svc.detail(db, ref)


@router.post("/{ref}/scan", response_model=ScanInventaireOut)
def scanner(
    ref: str,
    data: ScanInventaireIn,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.inventaire")),
) -> ScanInventaireOut:
    return svc.scanner(db, ref, data, operateur)


@router.delete("/{ref}/pointages/{materiel_id}", response_model=InventaireResume)
def annuler_pointage(ref: str, materiel_id: int, db: Session = Depends(get_db),
                      operateur: CompteCourant = Depends(exiger("magasin.inventaire"))) -> InventaireResume:
    return svc.annuler_pointage(db, ref, materiel_id, operateur)


@router.post("/{ref}/cloturer", response_model=InventaireDetail)
def cloturer(
    ref: str, db: Session = Depends(get_db), operateur: CompteCourant = Depends(exiger("magasin.inventaire"))
) -> InventaireDetail:
    return svc.cloturer(db, ref, operateur)
