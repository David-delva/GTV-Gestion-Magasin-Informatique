"""Types d'équipement et agents."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.bases.informatique import get_db_info as get_db
from app.core.deps import CompteCourant, exiger
from app.core.fichiers import TAILLE_MAX
from app.core.pdf import MIME_PDF
from app.core.pdf import horodatage as horodatage_pdf
from app.informatique.routers.commun import lire_corps, piece
from app.informatique.schemas import (
    AgentIn,
    AgentOut,
    AgentUpdate,
    Page,
    TypeEquipementIn,
    TypeEquipementOut,
    TypeEquipementUpdate,
)
from app.informatique.services import agents as svc_agents
from app.informatique.services import fiches_agents as svc_fiches
from app.informatique.services import types_equipement as svc_types

router = APIRouter(tags=["informatique : référentiel"])
LECTURE = [Depends(exiger("informatique.lecture"))]


@router.get("/types", response_model=list[TypeEquipementOut], dependencies=LECTURE)
def lister_types(db: Session = Depends(get_db)) -> list[TypeEquipementOut]:
    return svc_types.lister(db)


@router.post("/types", response_model=TypeEquipementOut, status_code=201)
def creer_type(data: TypeEquipementIn, db: Session = Depends(get_db),
               operateur: CompteCourant = Depends(exiger("informatique.gestion"))) -> TypeEquipementOut:
    return svc_types.creer(db, data, operateur)


@router.put("/types/{type_id}", response_model=TypeEquipementOut)
def modifier_type(type_id: int, data: TypeEquipementUpdate, db: Session = Depends(get_db),
                  operateur: CompteCourant = Depends(exiger("informatique.gestion"))) -> TypeEquipementOut:
    return svc_types.modifier(db, type_id, data, operateur)


@router.get("/agents", response_model=Page[AgentOut], dependencies=LECTURE)
def lister_agents(
    q: str | None = None, service: str | None = None, actif: bool | None = None, tri: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=500), db: Session = Depends(get_db),
) -> Page[AgentOut]:
    items, total, page, page_size = svc_agents.lister(db, q=q, service=service, actif=actif, tri=tri, page=page,
                                                      page_size=page_size)
    return Page[AgentOut](items=items, total=total, page=page, page_size=page_size)


# ---------- Fiches individuelles d'affectation (PDF à signer) ----------
# Déclarée avant /agents/{agent_id} : sinon « fiches.pdf » serait lu comme un identifiant.
@router.get("/agents/fiches.pdf")
def fiches_agents(service: str | None = None, tous: bool = False,
                  compte: CompteCourant = Depends(exiger("informatique.exports")),
                  db: Session = Depends(get_db)) -> Response:
    """Une fiche par agent (une page chacun) : par défaut ceux qui détiennent du matériel."""
    contenu = svc_fiches.fiches(db, service=service, tous=tous, auteur=compte.nom_complet)
    return piece(contenu, MIME_PDF, f"fiches_affectation_{horodatage_pdf()}.pdf")


@router.get("/agents/{agent_id}/fiche.pdf")
def fiche_agent(agent_id: int, compte: CompteCourant = Depends(exiger("informatique.exports")),
                db: Session = Depends(get_db)) -> Response:
    """Fiche individuelle d'affectation d'un agent : matériel détenu, historique, engagement, signatures."""
    nom = re.sub(r"[^\w-]+", "_", svc_agents.get(db, agent_id).nom_complet).strip("_") or str(agent_id)
    contenu = svc_fiches.fiche(db, agent_id, auteur=compte.nom_complet)
    return piece(contenu, MIME_PDF, f"fiche_affectation_{nom}_{horodatage_pdf()}.pdf")


@router.get("/agents/{agent_id}", response_model=AgentOut, dependencies=LECTURE)
def detail_agent(agent_id: int, db: Session = Depends(get_db)) -> AgentOut:
    return svc_agents.vers_out(db, svc_agents.get(db, agent_id))


@router.post("/agents", response_model=AgentOut, status_code=201)
def creer_agent(data: AgentIn, db: Session = Depends(get_db),
                operateur: CompteCourant = Depends(exiger("informatique.gestion"))) -> AgentOut:
    return svc_agents.creer(db, data, operateur)


@router.put("/agents/{agent_id}", response_model=AgentOut)
def modifier_agent(agent_id: int, data: AgentUpdate, db: Session = Depends(get_db),
                   operateur: CompteCourant = Depends(exiger("informatique.gestion"))) -> AgentOut:
    return svc_agents.modifier(db, agent_id, data, operateur)


# ---------- Photo ----------
@router.get("/agents/{agent_id}/photo", dependencies=LECTURE)
def photo_agent(agent_id: int, db: Session = Depends(get_db)) -> Response:
    return piece(svc_agents.photo(db, agent_id), "image/jpeg", f"agent_{agent_id}.jpg", True)


@router.put("/agents/{agent_id}/photo", response_model=AgentOut)
async def enregistrer_photo_agent(agent_id: int, request: Request, db: Session = Depends(get_db),
                                  operateur: CompteCourant = Depends(exiger("informatique.gestion"))) -> AgentOut:
    """Corps = contenu binaire de l'image (JPEG, PNG ou WebP, 10 Mo max)."""
    donnees = await lire_corps(request, TAILLE_MAX, "Photo trop volumineuse (10 Mo maximum).")
    return svc_agents.enregistrer_photo(db, agent_id, donnees, operateur)


@router.delete("/agents/{agent_id}/photo", status_code=204)
def retirer_photo_agent(agent_id: int, db: Session = Depends(get_db),
                        operateur: CompteCourant = Depends(exiger("informatique.gestion"))) -> Response:
    svc_agents.retirer_photo(db, agent_id, operateur)
    return Response(status_code=204)
