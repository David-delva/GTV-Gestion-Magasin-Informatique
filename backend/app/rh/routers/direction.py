"""Historique de la direction (préfixe /api/rh)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.bases.rh import get_db_rh
from app.core.deps import CompteCourant, exiger
from app.core.fichiers import TAILLE_MAX
from app.informatique.routers.commun import lire_corps, piece
from app.rh.schemas import DirigeantIn, DirigeantOut
from app.rh.services import direction as svc

router = APIRouter(prefix="/direction", tags=["rh : historique de la direction"])
LECTURE = [Depends(exiger("rh.lecture"))]


@router.get("", response_model=list[DirigeantOut], dependencies=LECTURE)
def lister(db: Session = Depends(get_db_rh)) -> list[DirigeantOut]:
    return svc.lister(db)


@router.post("", response_model=DirigeantOut, status_code=201)
def creer(data: DirigeantIn, db: Session = Depends(get_db_rh),
          operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> DirigeantOut:
    return svc.creer(db, data, operateur)


@router.put("/{dirigeant_id}", response_model=DirigeantOut)
def modifier(dirigeant_id: int, data: DirigeantIn, db: Session = Depends(get_db_rh),
             operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> DirigeantOut:
    return svc.modifier(db, dirigeant_id, data, operateur)


@router.delete("/{dirigeant_id}", status_code=204)
def corbeille(dirigeant_id: int, db: Session = Depends(get_db_rh),
              operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> Response:
    svc.mettre_a_la_corbeille(db, dirigeant_id, operateur)
    return Response(status_code=204)


@router.get("/{dirigeant_id}/portrait", dependencies=LECTURE)
def portrait(dirigeant_id: int, db: Session = Depends(get_db_rh)) -> Response:
    return piece(svc.portrait(db, dirigeant_id), "image/jpeg", f"portrait_{dirigeant_id}.jpg", True)


@router.put("/{dirigeant_id}/portrait", response_model=DirigeantOut)
async def enregistrer_portrait(dirigeant_id: int, request: Request, db: Session = Depends(get_db_rh),
                               operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> DirigeantOut:
    """Corps = contenu binaire de l'image (JPEG, PNG ou WebP, 10 Mo max)."""
    donnees = await lire_corps(request, TAILLE_MAX, "Photo trop volumineuse (10 Mo maximum).")
    return svc.enregistrer_portrait(db, dirigeant_id, donnees, operateur)


@router.delete("/{dirigeant_id}/portrait", status_code=204)
def retirer_portrait(dirigeant_id: int, db: Session = Depends(get_db_rh),
                     operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> Response:
    svc.retirer_portrait(db, dirigeant_id, operateur)
    return Response(status_code=204)
