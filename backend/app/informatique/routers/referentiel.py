"""Types d'équipement et agents."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.bases.informatique import get_db_info as get_db
from app.core.deps import CompteCourant, exiger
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
    q: str | None = None, service: str | None = None, actif: bool | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=500), db: Session = Depends(get_db),
) -> Page[AgentOut]:
    items, total, page, page_size = svc_agents.lister(db, q=q, service=service, actif=actif, page=page,
                                                      page_size=page_size)
    return Page[AgentOut](items=items, total=total, page=page, page_size=page_size)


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
