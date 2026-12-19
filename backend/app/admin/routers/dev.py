"""Outils de développement (absents de l'exécutable)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.bases.informatique import get_db_info
from app.bases.magasin import get_db_magasin
from app.core.deps import exiger
from app.informatique.seed import seed_demo as seed_demo_info
from app.magasin.seed import seed_demo

router = APIRouter(prefix="/dev", tags=["développement"])


@router.post("/seed-demo", dependencies=[Depends(exiger("admin.parametres"))])
def charger_demo(db: Session = Depends(get_db_magasin), db_info: Session = Depends(get_db_info)) -> dict[str, str]:
    seed_demo(db)
    seed_demo_info(db_info)
    return {"detail": "Données de démonstration chargées."}
