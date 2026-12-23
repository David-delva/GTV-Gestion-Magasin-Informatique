"""Affectations, mouvements, interventions, logiciels et pièces jointes."""
from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.bases.informatique import get_db_info as get_db
from app.core.deps import CompteCourant, exiger
from app.informatique.routers.commun import lire_corps, piece
from app.informatique.schemas import (
    AffectationOut,
    AnnulationIn,
    ClotureInterventionIn,
    InstallationIn,
    InstallationOut,
    InterventionCreate,
    InterventionOut,
    InterventionUpdate,
    LogicielIn,
    LogicielOut,
    LogicielUpdate,
    MouvementOut,
    Page,
    PieceJointeOut,
    Priorite,
    StatutIntervention,
    TypeIntervention,
)
from app.informatique.services import affectations as svc_affectations
from app.informatique.services import interventions as svc_interventions
from app.informatique.services import logiciels as svc_logiciels
from app.informatique.services import mouvements as svc_mouvements
from app.informatique.services import pieces_jointes as svc_pieces

router = APIRouter(tags=["informatique : suivi"])
LECTURE = [Depends(exiger("informatique.lecture"))]


# ---------- Affectations et mouvements ----------
@router.get("/affectations", response_model=Page[AffectationOut], dependencies=LECTURE)
def lister_affectations(
    agent_id: int | None = None, service: str | None = None, en_cours: bool | None = None,
    type: Literal["affectation", "pret"] | None = None, en_retard: bool | None = None, tri: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=500), db: Session = Depends(get_db),
) -> Page[AffectationOut]:
    items, total, page, page_size = svc_affectations.lister(
        db, agent_id=agent_id, service=service, en_cours_seulement=en_cours, type_=type, en_retard=en_retard,
        tri=tri, page=page, page_size=page_size)
    return Page[AffectationOut](items=items, total=total, page=page, page_size=page_size)


@router.get("/mouvements", response_model=Page[MouvementOut], dependencies=LECTURE)
def lister_mouvements(
    type: str | None = None, date_debut: date | None = None, date_fin: date | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=500), db: Session = Depends(get_db),
) -> Page[MouvementOut]:
    items, total, page, page_size = svc_mouvements.lister(db, type_=type, date_debut=date_debut, date_fin=date_fin,
                                                          page=page, page_size=page_size)
    return Page[MouvementOut](items=items, total=total, page=page, page_size=page_size)


# ---------- Interventions ----------
@router.get("/interventions", response_model=Page[InterventionOut], dependencies=LECTURE)
def lister_interventions(
    statut: StatutIntervention | None = None, ouvertes: bool | None = None, equipement_id: int | None = None,
    type: TypeIntervention | None = None, priorite: Priorite | None = None, q: str | None = None,
    date_debut: date | None = None, date_fin: date | None = None, tri: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=500), db: Session = Depends(get_db),
) -> Page[InterventionOut]:
    items, total, page, page_size = svc_interventions.lister(
        db, statut=statut, ouvertes=ouvertes, equipement_id=equipement_id, type_=type, priorite=priorite, q=q,
        date_debut=date_debut, date_fin=date_fin, tri=tri, page=page, page_size=page_size)
    return Page[InterventionOut](items=items, total=total, page=page, page_size=page_size)


@router.get("/interventions/{intervention_id}", response_model=InterventionOut, dependencies=LECTURE)
def detail_intervention(intervention_id: int, db: Session = Depends(get_db)) -> InterventionOut:
    return svc_interventions.vers_out(svc_interventions.get(db, intervention_id))


@router.post("/interventions", response_model=InterventionOut, status_code=201)
def creer_intervention(data: InterventionCreate, db: Session = Depends(get_db),
                       operateur: CompteCourant = Depends(exiger("informatique.maintenance"))) -> InterventionOut:
    return svc_interventions.creer(db, data, operateur)


@router.put("/interventions/{intervention_id}", response_model=InterventionOut)
def modifier_intervention(intervention_id: int, data: InterventionUpdate, db: Session = Depends(get_db),
                          operateur: CompteCourant = Depends(exiger("informatique.maintenance"))) -> InterventionOut:
    return svc_interventions.modifier(db, intervention_id, data, operateur)


@router.post("/interventions/{intervention_id}/cloturer", response_model=InterventionOut)
def cloturer_intervention(intervention_id: int, data: ClotureInterventionIn, db: Session = Depends(get_db),
                          operateur: CompteCourant = Depends(exiger("informatique.maintenance"))) -> InterventionOut:
    return svc_interventions.cloturer(db, intervention_id, data, operateur)


@router.post("/interventions/{intervention_id}/annuler", response_model=InterventionOut)
def annuler_intervention(intervention_id: int, data: AnnulationIn, db: Session = Depends(get_db),
                         operateur: CompteCourant = Depends(exiger("informatique.maintenance"))) -> InterventionOut:
    return svc_interventions.annuler(db, intervention_id, data, operateur)


# ---------- Logiciels ----------
@router.get("/logiciels", response_model=Page[LogicielOut], dependencies=LECTURE)
def lister_logiciels(
    q: str | None = None, actif: bool | None = None, a_echeance: bool | None = None, tri: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=500), db: Session = Depends(get_db),
) -> Page[LogicielOut]:
    items, total, page, page_size = svc_logiciels.lister(db, q=q, actif=actif, a_echeance=a_echeance, tri=tri, page=page,
                                                         page_size=page_size)
    return Page[LogicielOut](items=items, total=total, page=page, page_size=page_size)


@router.get("/logiciels/{logiciel_id}", response_model=LogicielOut, dependencies=LECTURE)
def detail_logiciel(logiciel_id: int, db: Session = Depends(get_db)) -> LogicielOut:
    return svc_logiciels.vers_out(db, svc_logiciels.get(db, logiciel_id))


@router.post("/logiciels", response_model=LogicielOut, status_code=201)
def creer_logiciel(data: LogicielIn, db: Session = Depends(get_db),
                   operateur: CompteCourant = Depends(exiger("informatique.gestion"))) -> LogicielOut:
    return svc_logiciels.creer(db, data, operateur)


@router.put("/logiciels/{logiciel_id}", response_model=LogicielOut)
def modifier_logiciel(logiciel_id: int, data: LogicielUpdate, db: Session = Depends(get_db),
                      operateur: CompteCourant = Depends(exiger("informatique.gestion"))) -> LogicielOut:
    return svc_logiciels.modifier(db, logiciel_id, data, operateur)


@router.get("/logiciels/{logiciel_id}/installations", response_model=list[InstallationOut], dependencies=LECTURE)
def installations(logiciel_id: int, db: Session = Depends(get_db)) -> list[InstallationOut]:
    return svc_logiciels.installations(db, logiciel_id=logiciel_id)


@router.post("/logiciels/{logiciel_id}/installations", response_model=InstallationOut, status_code=201)
def installer(logiciel_id: int, data: InstallationIn, db: Session = Depends(get_db),
              operateur: CompteCourant = Depends(exiger("informatique.gestion"))) -> InstallationOut:
    return svc_logiciels.installer(db, logiciel_id, data.equipement_id, operateur)


@router.delete("/logiciels/{logiciel_id}/installations/{equipement_id}", status_code=204)
def desinstaller(logiciel_id: int, equipement_id: int, db: Session = Depends(get_db),
                 operateur: CompteCourant = Depends(exiger("informatique.gestion"))) -> Response:
    svc_logiciels.desinstaller(db, logiciel_id, equipement_id, operateur)
    return Response(status_code=204)


# ---------- Pièces jointes ----------
Entite = Literal["equipements", "interventions"]
ENTITES = {"equipements": "equipement", "interventions": "intervention"}


@router.get("/{entite}/{entite_id}/pieces-jointes", response_model=list[PieceJointeOut], dependencies=LECTURE)
def lister_pieces(entite: Entite, entite_id: int, db: Session = Depends(get_db)) -> list[PieceJointeOut]:
    return svc_pieces.lister(db, ENTITES[entite], entite_id)


@router.post("/{entite}/{entite_id}/pieces-jointes", response_model=PieceJointeOut, status_code=201)
async def ajouter_piece(
    entite: Entite, entite_id: int, request: Request, nom: str | None = Query(None, max_length=200),
    db: Session = Depends(get_db), operateur: CompteCourant = Depends(exiger("informatique.gestion")),
) -> PieceJointeOut:
    """Corps = contenu binaire du fichier (10 Mo max) ; ?nom= nom d'origine affiché."""
    donnees = await lire_corps(request, svc_pieces.TAILLE_MAX, "Fichier trop volumineux (10 Mo maximum).")
    return svc_pieces.ajouter(db, ENTITES[entite], entite_id, nom, donnees, operateur)


@router.get("/pieces-jointes/{piece_id}", dependencies=LECTURE)
def telecharger_piece(piece_id: int, db: Session = Depends(get_db)) -> Response:
    p, chemin = svc_pieces.get(db, piece_id)
    en_ligne = p.type_mime.startswith("image/") or p.type_mime == "application/pdf"
    return piece(chemin.read_bytes(), p.type_mime, p.nom_original, en_ligne)


@router.delete("/pieces-jointes/{piece_id}", status_code=204)
def supprimer_piece(piece_id: int, db: Session = Depends(get_db),
                    operateur: CompteCourant = Depends(exiger("informatique.gestion"))) -> Response:
    svc_pieces.supprimer(db, piece_id, operateur)
    return Response(status_code=204)
