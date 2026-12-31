"""Dossiers des agents (préfixe /api/rh)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.bases.auth import get_db_auth
from app.bases.rh import get_db_rh
from app.core.deps import CompteCourant, exiger
from app.core.fichiers import TAILLE_MAX
from app.core.pdf import MIME_PDF, horodatage
from app.informatique.routers.commun import lire_corps, piece
from app.magasin.services.exports import MIME_XLSX
from app.rh.schemas import AgentRhIn, AgentRhOut, AgentRhResume, AgentRhUpdate, EvenementOut, Page, SortieAgentIn, StatutAgent
from app.rh.services import agents as svc
from app.rh.services import exports as svc_exports
from app.rh.services import photos as svc_photos
from app.rh.services.journal import journaliser

router = APIRouter(prefix="/agents", tags=["rh : personnel"])
LECTURE = [Depends(exiger("rh.lecture"))]


def filtres(
    q: str | None = None, service_id: int | None = None, statut: StatutAgent | None = None,
    poste_id: int | None = None, actif: bool | None = None, tri: str | None = None,
) -> dict[str, object]:
    return {"q": q, "service_id": service_id, "statut": statut, "poste_id": poste_id, "actif": actif, "tri": tri}


@router.get("", response_model=Page[AgentRhResume], dependencies=LECTURE)
def lister(
    criteres: dict = Depends(filtres), page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db_rh),
) -> Page[AgentRhResume]:
    items, total, page, page_size = svc.lister(db, page=page, page_size=page_size, **criteres)
    return Page[AgentRhResume](items=items, total=total, page=page, page_size=page_size)


# Les exports sont déclarés avant /{agent_id} : sinon « export.pdf » serait lu comme un identifiant.
def _exporter(db: Session, compte: CompteCourant, format_: str, lignes: int) -> None:
    journaliser(db, compte, "EXPORT", "agent", None, {"format": format_, "lignes": lignes})
    db.commit()


@router.get("/export.xlsx")
def export_excel(criteres: dict = Depends(filtres), compte: CompteCourant = Depends(exiger("rh.exports")),
                 db: Session = Depends(get_db_rh)) -> Response:
    contenu, lignes = svc_exports.xlsx_agents(db, **criteres)
    _exporter(db, compte, "Excel", lignes)
    return piece(contenu, MIME_XLSX, f"personnel_{horodatage()}.xlsx")


@router.get("/export.pdf")
def export_pdf(criteres: dict = Depends(filtres), compte: CompteCourant = Depends(exiger("rh.exports")),
               db: Session = Depends(get_db_rh)) -> Response:
    contenu, lignes = svc_exports.pdf_agents(db, auteur=compte.nom_complet, **criteres)
    _exporter(db, compte, "PDF", lignes)
    return piece(contenu, MIME_PDF, f"personnel_{horodatage()}.pdf")


@router.post("", response_model=AgentRhOut, status_code=201)
def creer(data: AgentRhIn, db: Session = Depends(get_db_rh),
          operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> AgentRhOut:
    return svc.creer(db, data, operateur)


@router.get("/{agent_id}", response_model=AgentRhOut, dependencies=LECTURE)
def detail(agent_id: int, db: Session = Depends(get_db_rh)) -> AgentRhOut:
    return svc.vers_out(db, svc.get(db, agent_id))


@router.put("/{agent_id}", response_model=AgentRhOut)
def modifier(agent_id: int, data: AgentRhUpdate, db: Session = Depends(get_db_rh),
             operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> AgentRhOut:
    return svc.modifier(db, agent_id, data, operateur)


@router.delete("/{agent_id}", status_code=204)
def corbeille(agent_id: int, db: Session = Depends(get_db_rh), db_auth: Session = Depends(get_db_auth),
              operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> Response:
    svc.mettre_a_la_corbeille(db_auth, db, agent_id, operateur)
    return Response(status_code=204)


@router.post("/{agent_id}/sortie", response_model=AgentRhOut)
def sortir(agent_id: int, data: SortieAgentIn, db: Session = Depends(get_db_rh),
           db_auth: Session = Depends(get_db_auth),
           operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> AgentRhOut:
    return svc.sortir(db_auth, db, agent_id, data, operateur)


@router.post("/{agent_id}/reintegration", response_model=AgentRhOut)
def reintegrer(agent_id: int, db: Session = Depends(get_db_rh),
               operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> AgentRhOut:
    return svc.reintegrer(db, agent_id, operateur)


# ---------- Photo ----------
@router.get("/{agent_id}/photo", dependencies=LECTURE)
def photo(agent_id: int, db: Session = Depends(get_db_rh)) -> Response:
    return piece(svc_photos.contenu(db, agent_id), "image/jpeg", f"photo_{agent_id}.jpg", True)


@router.put("/{agent_id}/photo", response_model=AgentRhOut)
async def enregistrer_photo(agent_id: int, request: Request, db: Session = Depends(get_db_rh),
                            operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> AgentRhOut:
    """Corps = contenu binaire de l'image (JPEG, PNG ou WebP, 10 Mo max)."""
    donnees = await lire_corps(request, TAILLE_MAX, "Photo trop volumineuse (10 Mo maximum).")
    return svc_photos.enregistrer(db, agent_id, donnees, operateur)


@router.delete("/{agent_id}/photo", status_code=204)
def retirer_photo(agent_id: int, db: Session = Depends(get_db_rh),
                  operateur: CompteCourant = Depends(exiger("rh.gestion"))) -> Response:
    svc_photos.retirer(db, agent_id, operateur)
    return Response(status_code=204)


@router.get("/{agent_id}/historique", response_model=list[EvenementOut], dependencies=LECTURE)
def historique(agent_id: int, db: Session = Depends(get_db_rh)) -> list[EvenementOut]:
    return svc.historique(db, agent_id)
