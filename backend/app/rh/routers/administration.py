"""Tableau de bord, réglages, journal, corbeille et comptes RH (préfixe /api/rh)."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.bases.auth import get_db_auth
from app.bases.rh import get_db_rh
from app.core.deps import CompteCourant, exiger, exiger_une_de
from app.rh.schemas import (
    ActionJournal,
    CompteRhIn,
    CompteRhOut,
    CompteRhUpdate,
    ConfirmationRhIn,
    ElementCorbeille,
    JournalOut,
    LienAgentIn,
    MotDePasseProvisoireIn,
    Page,
    PosteIn,
    PosteOut,
    PosteUpdate,
    ReglagesRh,
    ServiceIn,
    ServiceOut,
    ServiceUpdate,
    TableauBordRh,
    TypeCorbeille,
)
from app.rh.services import comptes as svc_comptes
from app.rh.services import corbeille as svc_corbeille
from app.rh.services import journal as svc_journal
from app.rh.services import reglages as svc_reglages
from app.rh.services import tableau_bord as svc_tableau

router = APIRouter(tags=["rh : administration"])
LECTURE = [Depends(exiger("rh.lecture"))]
ADMINISTRATION = [Depends(exiger("rh.administration"))]


@router.get("/tableau-bord", response_model=TableauBordRh)
def tableau_bord(compte: CompteCourant = Depends(exiger_une_de("rh.lecture", "rh.planning")),
                 db: Session = Depends(get_db_rh)) -> TableauBordRh:
    return svc_tableau.calculer(db, compte)


# ---------- Services et postes ----------
@router.get("/services", response_model=list[ServiceOut], dependencies=LECTURE)
def lister_services(db: Session = Depends(get_db_rh)) -> list[ServiceOut]:
    return svc_reglages.lister_services(db)


@router.post("/services", response_model=ServiceOut, status_code=201)
def creer_service(data: ServiceIn, db: Session = Depends(get_db_rh),
                  operateur: CompteCourant = Depends(exiger("rh.administration"))) -> ServiceOut:
    return svc_reglages.creer_service(db, data, operateur)


@router.put("/services/{service_id}", response_model=ServiceOut)
def modifier_service(service_id: int, data: ServiceUpdate, db: Session = Depends(get_db_rh),
                     operateur: CompteCourant = Depends(exiger("rh.administration"))) -> ServiceOut:
    return svc_reglages.modifier_service(db, service_id, data, operateur)


@router.get("/postes", response_model=list[PosteOut], dependencies=LECTURE)
def lister_postes(db: Session = Depends(get_db_rh)) -> list[PosteOut]:
    return svc_reglages.lister_postes(db)


@router.post("/postes", response_model=PosteOut, status_code=201)
def creer_poste(data: PosteIn, db: Session = Depends(get_db_rh),
                operateur: CompteCourant = Depends(exiger("rh.administration"))) -> PosteOut:
    return svc_reglages.creer_poste(db, data, operateur)


@router.put("/postes/{poste_id}", response_model=PosteOut)
def modifier_poste(poste_id: int, data: PosteUpdate, db: Session = Depends(get_db_rh),
                   operateur: CompteCourant = Depends(exiger("rh.administration"))) -> PosteOut:
    return svc_reglages.modifier_poste(db, poste_id, data, operateur)


@router.get("/reglages", response_model=ReglagesRh, dependencies=ADMINISTRATION)
def lire_reglages(db: Session = Depends(get_db_rh)) -> ReglagesRh:
    return svc_reglages.lire(db)


@router.put("/reglages", response_model=ReglagesRh)
def modifier_reglages(data: ReglagesRh, db: Session = Depends(get_db_rh),
                      operateur: CompteCourant = Depends(exiger("rh.administration"))) -> ReglagesRh:
    return svc_reglages.modifier(db, data, operateur)


# ---------- Journal (lecture seule : aucune route de modification) ----------
@router.get("/journal", response_model=Page[JournalOut], dependencies=ADMINISTRATION)
def journal(
    date_debut: date | None = None, date_fin: date | None = None, utilisateur_id: int | None = None,
    action: str | None = None, entite: str | None = None, q: str | None = None, page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200), db: Session = Depends(get_db_rh),
) -> Page[JournalOut]:
    items, total, page, page_size = svc_journal.lister(
        db, date_debut=date_debut, date_fin=date_fin, utilisateur_id=utilisateur_id, action=action, entite=entite,
        q=q, page=page, page_size=page_size)
    return Page[JournalOut](items=items, total=total, page=page, page_size=page_size)


@router.get("/journal/actions", response_model=list[ActionJournal], dependencies=ADMINISTRATION)
def actions_journal() -> list[ActionJournal]:
    return [ActionJournal(code=c, libelle=l) for c, l in svc_journal.LIBELLES_ACTIONS.items()]


# ---------- Corbeille ----------
@router.get("/corbeille", response_model=list[ElementCorbeille], dependencies=ADMINISTRATION)
def corbeille(db: Session = Depends(get_db_rh)) -> list[ElementCorbeille]:
    return svc_corbeille.lister(db)


@router.post("/corbeille/{type}/{element_id}/restauration", status_code=204)
def restaurer(type: TypeCorbeille, element_id: int, db: Session = Depends(get_db_rh),
              operateur: CompteCourant = Depends(exiger("rh.administration"))) -> Response:
    svc_corbeille.restaurer(db, type, element_id, operateur)
    return Response(status_code=204)


@router.post("/corbeille/{type}/{element_id}/suppression", status_code=204)
def supprimer_definitivement(type: TypeCorbeille, element_id: int, data: ConfirmationRhIn,
                             db: Session = Depends(get_db_rh),
                             operateur: CompteCourant = Depends(exiger("rh.administration"))) -> Response:
    svc_corbeille.supprimer_definitivement(db, type, element_id, data.confirmation, operateur)
    return Response(status_code=204)


# ---------- Comptes RH ----------
@router.get("/comptes", response_model=list[CompteRhOut])
def lister_comptes(operateur: CompteCourant = Depends(exiger("rh.administration")),
                   db_auth: Session = Depends(get_db_auth), db: Session = Depends(get_db_rh)) -> list[CompteRhOut]:
    return svc_comptes.lister(db_auth, db, operateur)


@router.post("/comptes", response_model=CompteRhOut, status_code=201)
def creer_compte(data: CompteRhIn, operateur: CompteCourant = Depends(exiger("rh.administration")),
                 db_auth: Session = Depends(get_db_auth), db: Session = Depends(get_db_rh)) -> CompteRhOut:
    return svc_comptes.creer(db_auth, db, data, operateur)


@router.put("/comptes/{compte_id}", response_model=CompteRhOut)
def modifier_compte(compte_id: int, data: CompteRhUpdate,
                    operateur: CompteCourant = Depends(exiger("rh.administration")),
                    db_auth: Session = Depends(get_db_auth), db: Session = Depends(get_db_rh)) -> CompteRhOut:
    return svc_comptes.modifier(db_auth, db, compte_id, data, operateur)


@router.put("/comptes/{compte_id}/mot-de-passe", status_code=204)
def mot_de_passe_compte(compte_id: int, data: MotDePasseProvisoireIn,
                        operateur: CompteCourant = Depends(exiger("rh.administration")),
                        db_auth: Session = Depends(get_db_auth), db: Session = Depends(get_db_rh)) -> Response:
    svc_comptes.mot_de_passe(db_auth, db, compte_id, data.nouveau_mot_de_passe, operateur)
    return Response(status_code=204)


@router.put("/comptes/{compte_id}/agent", response_model=CompteRhOut)
def lier_compte(compte_id: int, data: LienAgentIn,
                operateur: CompteCourant = Depends(exiger("rh.administration")),
                db_auth: Session = Depends(get_db_auth), db: Session = Depends(get_db_rh)) -> CompteRhOut:
    return svc_comptes.lier(db_auth, db, compte_id, data.agent_id, operateur)
