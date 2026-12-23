"""Équipements : fiche, recherche, scan, historique et actions (affecter, transférer, prêter, retour, réforme)."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.bases.informatique import get_db_info as get_db
from app.core.deps import CompteCourant, exiger
from app.core.schemas import ActionMasseOut
from app.informatique.schemas import (
    ActionMasseEquipementIn,
    AffectationIn,
    AffectationOut,
    EquipementCreate,
    EquipementOut,
    EquipementUpdate,
    EtatEquipement,
    InstallationOut,
    InterventionOut,
    MouvementOut,
    Page,
    PretIn,
    ReformeIn,
    RetourIn,
)
from app.informatique.services import affectations as svc_affectations
from app.informatique.services import equipements as svc
from app.informatique.services import interventions as svc_interventions
from app.informatique.services import logiciels as svc_logiciels
from app.informatique.services import mouvements as svc_mouvements

router = APIRouter(prefix="/equipements", tags=["informatique : équipements"])
LECTURE = [Depends(exiger("informatique.lecture"))]


@router.get("", response_model=Page[EquipementOut], dependencies=LECTURE)
def lister(
    q: str | None = None,
    etat: EtatEquipement | None = None,
    type_id: int | None = None,
    service: str | None = None,
    agent_id: int | None = None,
    garantie_avant: date | None = None,
    inclure_reformes: bool = True,
    tri: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=500),
    db: Session = Depends(get_db),
) -> Page[EquipementOut]:
    items, total, page, page_size = svc.lister(
        db, q=q, etat=etat, type_id=type_id, service=service, agent_id=agent_id, garantie_avant=garantie_avant,
        inclure_reformes=inclure_reformes, tri=tri, page=page, page_size=page_size,
    )
    return Page[EquipementOut](items=items, total=total, page=page, page_size=page_size)


@router.post("/actions-masse", response_model=ActionMasseOut)
def actions_masse(
    data: ActionMasseEquipementIn,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("informatique.gestion")),
) -> ActionMasseOut:
    modifies, inchanges = svc.action_masse(db, data.ids, data.action, data.valeur, operateur)
    return ActionMasseOut(modifies=modifies, inchanges=inchanges)


@router.get("/par-code/{code}", response_model=EquipementOut, dependencies=LECTURE)
def par_code(code: str, db: Session = Depends(get_db)) -> EquipementOut:
    return svc.vers_out(svc.par_code(db, code))


@router.get("/{equipement_id}", response_model=EquipementOut, dependencies=LECTURE)
def detail(equipement_id: int, db: Session = Depends(get_db)) -> EquipementOut:
    return svc.vers_out(svc.get(db, equipement_id))


@router.post("", response_model=EquipementOut, status_code=201)
def creer(data: EquipementCreate, db: Session = Depends(get_db),
          operateur: CompteCourant = Depends(exiger("informatique.gestion"))) -> EquipementOut:
    return svc.creer(db, data, operateur)


@router.put("/{equipement_id}", response_model=EquipementOut)
def modifier(equipement_id: int, data: EquipementUpdate, db: Session = Depends(get_db),
             operateur: CompteCourant = Depends(exiger("informatique.gestion"))) -> EquipementOut:
    return svc.modifier(db, equipement_id, data, operateur)


@router.delete("/{equipement_id}", status_code=204)
def supprimer(equipement_id: int, db: Session = Depends(get_db),
              operateur: CompteCourant = Depends(exiger("informatique.administration"))) -> Response:
    svc.supprimer(db, equipement_id, operateur)
    return Response(status_code=204)


@router.get("/{equipement_id}/mouvements", response_model=list[MouvementOut], dependencies=LECTURE)
def historique(equipement_id: int, db: Session = Depends(get_db)) -> list[MouvementOut]:
    svc.get(db, equipement_id)
    return svc_mouvements.lister(db, equipement_id=equipement_id, page_size=500)[0]


@router.get("/{equipement_id}/affectations", response_model=list[AffectationOut], dependencies=LECTURE)
def affectations(equipement_id: int, db: Session = Depends(get_db)) -> list[AffectationOut]:
    svc.get(db, equipement_id)
    return svc_affectations.lister(db, equipement_id=equipement_id, page_size=500)[0]


@router.get("/{equipement_id}/interventions", response_model=list[InterventionOut], dependencies=LECTURE)
def interventions(equipement_id: int, db: Session = Depends(get_db)) -> list[InterventionOut]:
    svc.get(db, equipement_id)
    return svc_interventions.lister(db, equipement_id=equipement_id, page_size=500)[0]


@router.get("/{equipement_id}/logiciels", response_model=list[InstallationOut], dependencies=LECTURE)
def logiciels(equipement_id: int, db: Session = Depends(get_db)) -> list[InstallationOut]:
    return svc_logiciels.installations(db, equipement_id=equipement_id)


@router.post("/{equipement_id}/affecter", response_model=AffectationOut, status_code=201)
def affecter(equipement_id: int, data: AffectationIn, db: Session = Depends(get_db),
             operateur: CompteCourant = Depends(exiger("informatique.affectations"))) -> AffectationOut:
    return svc_affectations.affecter(db, equipement_id, data, operateur)


@router.post("/{equipement_id}/transferer", response_model=AffectationOut, status_code=201)
def transferer(equipement_id: int, data: AffectationIn, db: Session = Depends(get_db),
               operateur: CompteCourant = Depends(exiger("informatique.affectations"))) -> AffectationOut:
    return svc_affectations.transferer(db, equipement_id, data, operateur)


@router.post("/{equipement_id}/preter", response_model=AffectationOut, status_code=201)
def preter(equipement_id: int, data: PretIn, db: Session = Depends(get_db),
           operateur: CompteCourant = Depends(exiger("informatique.affectations"))) -> AffectationOut:
    return svc_affectations.preter(db, equipement_id, data, operateur)


@router.post("/{equipement_id}/retour", response_model=EquipementOut)
def retour(equipement_id: int, data: RetourIn, db: Session = Depends(get_db),
           operateur: CompteCourant = Depends(exiger("informatique.affectations"))) -> EquipementOut:
    svc_affectations.retourner(db, equipement_id, data, operateur)
    return svc.vers_out(svc.get(db, equipement_id))


@router.post("/{equipement_id}/reformer", response_model=EquipementOut)
def reformer(equipement_id: int, data: ReformeIn, db: Session = Depends(get_db),
             operateur: CompteCourant = Depends(exiger("informatique.administration"))) -> EquipementOut:
    svc_affectations.reformer(db, equipement_id, data, operateur)
    return svc.vers_out(svc.get(db, equipement_id))
