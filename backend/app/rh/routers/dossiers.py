"""Contrats et documents des dossiers (préfixe /api/rh)."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.bases.rh import get_db_rh
from app.core.deps import CompteCourant, exiger
from app.core.fichiers import TAILLE_MAX
from app.informatique.routers.commun import lire_corps, piece
from app.rh.schemas import (
    CategorieDocument,
    ContratIn,
    ContratOut,
    DocumentOut,
    DocumentUpdate,
    Echeance,
    Page,
    TypeContrat,
)
from app.rh.services import contrats as svc_contrats
from app.rh.services import documents as svc_documents

router = APIRouter(tags=["rh : contrats et documents"])
LECTURE = [Depends(exiger("rh.lecture"))]


# ---------- Contrats ----------
@router.get("/contrats", response_model=Page[ContratOut], dependencies=LECTURE)
def lister_contrats(
    echeance: Echeance | None = None, q: str | None = None, service_id: int | None = None,
    type: TypeContrat | None = None, agent_id: int | None = None, tri: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=500), db: Session = Depends(get_db_rh),
) -> Page[ContratOut]:
    items, total, page, page_size = svc_contrats.lister(
        db, echeance=echeance, q=q, service_id=service_id, type_=type, agent_id=agent_id, tri=tri, page=page,
        page_size=page_size)
    return Page[ContratOut](items=items, total=total, page=page, page_size=page_size)


@router.post("/agents/{agent_id}/contrats", response_model=ContratOut, status_code=201)
def creer_contrat(agent_id: int, data: ContratIn, db: Session = Depends(get_db_rh),
                  operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> ContratOut:
    return svc_contrats.creer(db, agent_id, data, operateur)


@router.put("/contrats/{contrat_id}", response_model=ContratOut)
def modifier_contrat(contrat_id: int, data: ContratIn, db: Session = Depends(get_db_rh),
                     operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> ContratOut:
    return svc_contrats.modifier(db, contrat_id, data, operateur)


@router.post("/contrats/{contrat_id}/renouvellement", response_model=ContratOut, status_code=201)
def renouveler_contrat(contrat_id: int, data: ContratIn, db: Session = Depends(get_db_rh),
                       operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> ContratOut:
    return svc_contrats.renouveler(db, contrat_id, data, operateur)


@router.delete("/contrats/{contrat_id}", status_code=204)
def corbeille_contrat(contrat_id: int, db: Session = Depends(get_db_rh),
                      operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> Response:
    svc_contrats.mettre_a_la_corbeille(db, contrat_id, operateur)
    return Response(status_code=204)


# ---------- Documents ----------
@router.get("/documents", response_model=Page[DocumentOut], dependencies=LECTURE)
def lister_documents(
    q: str | None = None, categorie: CategorieDocument | None = None, agent_id: int | None = None,
    echeance: Echeance | None = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db_rh),
) -> Page[DocumentOut]:
    items, total, page, page_size = svc_documents.lister(
        db, q=q, categorie=categorie, agent_id=agent_id, echeance=echeance, page=page, page_size=page_size)
    return Page[DocumentOut](items=items, total=total, page=page, page_size=page_size)


@router.post("/agents/{agent_id}/documents", response_model=DocumentOut, status_code=201)
async def ajouter_document(
    agent_id: int, request: Request, categorie: CategorieDocument = "autre",
    nom: str | None = Query(None, max_length=200), titre: str | None = Query(None, max_length=150),
    date_expiration: date | None = None, db: Session = Depends(get_db_rh),
    operateur: CompteCourant = Depends(exiger("rh.gestion")),
) -> DocumentOut:
    """Corps = contenu binaire du fichier (10 Mo max) ; ?nom= nom d'origine."""
    donnees = await lire_corps(request, TAILLE_MAX, "Fichier trop volumineux (10 Mo maximum).")
    return svc_documents.ajouter(db, agent_id, nom=nom, categorie=categorie, titre=titre,
                                 date_expiration=date_expiration, donnees=donnees, operateur=operateur)


@router.get("/documents/{document_id}/fichier")
def telecharger_document(document_id: int, db: Session = Depends(get_db_rh),
                         operateur: CompteCourant = Depends(exiger("rh.lecture"))) -> Response:
    d, contenu = svc_documents.consulter(db, document_id, operateur)
    en_ligne = d.type_mime.startswith("image/") or d.type_mime == "application/pdf"
    return piece(contenu, d.type_mime, d.nom_original, en_ligne)


@router.put("/documents/{document_id}", response_model=DocumentOut)
def modifier_document(document_id: int, data: DocumentUpdate, db: Session = Depends(get_db_rh),
                      operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> DocumentOut:
    return svc_documents.modifier(db, document_id, data, operateur)


@router.delete("/documents/{document_id}", status_code=204)
def corbeille_document(document_id: int, db: Session = Depends(get_db_rh),
                       operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> Response:
    svc_documents.mettre_a_la_corbeille(db, document_id, operateur)
    return Response(status_code=204)
