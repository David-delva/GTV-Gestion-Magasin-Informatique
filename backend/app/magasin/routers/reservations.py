from datetime import date
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.bases.magasin import get_db_magasin as get_db
from app.core import pdf
from app.core.deps import CompteCourant, exiger
from app.magasin.schemas import (
    AnnulationReservationIn,
    DisponibiliteIn,
    DisponibiliteOut,
    HonorerIn,
    HonorerOut,
    Page,
    PlanningOut,
    ReservationIn,
    ReservationOut,
)
from app.magasin.services import listes_pdf
from app.magasin.services import reservations as svc

router = APIRouter(prefix="/reservations", tags=["magasin : réservations"])

StatutFiltre = Literal["confirmee", "honoree", "annulee", "non_honoree"]


@router.get("", response_model=Page[ReservationOut], dependencies=[Depends(exiger("magasin.lecture"))])
def lister(
    statut: StatutFiltre | None = None,
    emprunteur_id: int | None = None,
    materiel_id: int | None = None,
    du: date | None = None,
    au: date | None = None,
    q: str | None = None,
    a_venir: bool | None = None,
    tri: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=500),
    db: Session = Depends(get_db),
) -> Page[ReservationOut]:
    items, total, page, page_size = svc.lister(
        db, statut=statut, emprunteur_id=emprunteur_id, materiel_id=materiel_id, du=du, au=au, q=q,
        a_venir=a_venir, tri=tri, page=page, page_size=page_size,
    )
    return Page[ReservationOut](items=items, total=total, page=page, page_size=page_size)


@router.get("/a-preparer", response_model=list[ReservationOut], dependencies=[Depends(exiger("magasin.lecture"))])
def a_preparer(db: Session = Depends(get_db)) -> list[ReservationOut]:
    return svc.a_preparer(db)


@router.get("/compteurs", dependencies=[Depends(exiger("magasin.lecture"))])
def compteurs(db: Session = Depends(get_db)) -> dict[str, int]:
    return svc.compteurs(db)


@router.get("/planning", response_model=PlanningOut, dependencies=[Depends(exiger("magasin.lecture"))])
def planning(
    du: date,
    au: date,
    categorie_id: int | None = None,
    q: str | None = None,
    occupes_seulement: bool = False,
    db: Session = Depends(get_db),
) -> PlanningOut:
    return svc.planning(db, du, au, categorie_id=categorie_id, q=q, occupes_seulement=occupes_seulement)


@router.post("/disponibilite", response_model=list[DisponibiliteOut],
             dependencies=[Depends(exiger("magasin.lecture"))])
def disponibilite(data: DisponibiliteIn, db: Session = Depends(get_db)) -> list[DisponibiliteOut]:
    return svc.disponibilite(db, data.materiel_ids, data.date_debut, data.date_fin, data.exclure_reservation_id)


@router.post("", response_model=ReservationOut, status_code=201)
def creer(
    data: ReservationIn,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.reservations")),
) -> ReservationOut:
    return svc.creer(db, data, operateur)


@router.get("/{reservation_id}", response_model=ReservationOut, dependencies=[Depends(exiger("magasin.lecture"))])
def detail(reservation_id: int, db: Session = Depends(get_db)) -> ReservationOut:
    return svc.vers_out(svc.get(db, reservation_id))


@router.put("/{reservation_id}", response_model=ReservationOut)
def modifier(
    reservation_id: int,
    data: ReservationIn,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.reservations")),
) -> ReservationOut:
    return svc.modifier(db, reservation_id, data, operateur)


@router.post("/{reservation_id}/annuler", response_model=ReservationOut)
def annuler(
    reservation_id: int,
    data: AnnulationReservationIn | None = None,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.reservations")),
) -> ReservationOut:
    return svc.annuler(db, reservation_id, data.motif if data else None, operateur)


@router.post("/{reservation_id}/honorer", response_model=HonorerOut)
def honorer(
    reservation_id: int,
    data: HonorerIn | None = None,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.reservations")),
) -> HonorerOut:
    return svc.honorer(db, reservation_id, data or HonorerIn(), operateur)


@router.get("/{reservation_id}/preparation.pdf")
def preparation(
    reservation_id: int,
    db: Session = Depends(get_db),
    operateur: CompteCourant = Depends(exiger("magasin.exports")),
) -> Response:
    r = svc.get(db, reservation_id)
    nom = f"preparation_{r.numero}.pdf"
    return Response(
        content=listes_pdf.preparation(db, reservation_id, auteur=operateur.nom_complet),
        media_type=pdf.MIME_PDF,
        headers={
            "Content-Disposition": f"inline; filename=\"{nom}\"; filename*=UTF-8''{quote(nom)}",
            "Cache-Control": "no-store",
        },
    )
