from datetime import date
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core import pdf
from app.core.archive import MIME_ZIP, zipper
from app.core.deps import CompteCourant, exiger
from app.core.commun import ids_selection
from app.core.errors import ErreurMetier
from app.bases.magasin import get_db_magasin as get_db
from app.magasin.services import archive as svc_archive
from app.magasin.services import exports as svc
from app.magasin.services import listes_pdf
from app.magasin.services import rapports_pdf as svc_pdf
from app.magasin.services.journal import journaliser

router = APIRouter(prefix="/exports", tags=["magasin : exports"], dependencies=[Depends(exiger("magasin.exports"))])

EtatFiltre = Literal["disponible", "en_pret", "en_reparation", "hors_service"]


def _exporter(db: Session, compte: CompteCourant, format_: str, cible: str, filtres: dict | None = None) -> None:
    journaliser(db, compte, "EXPORT", cible, None, {"format": format_, **(filtres or {})})
    db.commit()


def _xlsx(contenu: bytes, nom: str) -> Response:
    return Response(
        content=contenu,
        media_type=svc.MIME_XLSX,
        headers={
            "Content-Disposition": f"attachment; filename=\"{nom}\"; filename*=UTF-8''{quote(nom)}",
            "Cache-Control": "no-store",
        },
    )


@router.get("/materiels.xlsx")
def materiels(
    q: str | None = None,
    categorie_id: int | None = None,
    etat: EtatFiltre | None = None,
    ids: str | None = None,
    compte: CompteCourant = Depends(exiger("magasin.exports")),
    db: Session = Depends(get_db),
) -> Response:
    contenu = svc.xlsx_materiels(db, q=q, categorie_id=categorie_id, etat=etat, ids=ids_selection(ids))
    _exporter(db, compte, "Excel", "materiels")
    return _xlsx(contenu, f"materiel_{svc.horodatage()}.xlsx")


@router.get("/mouvements.xlsx")
def mouvements(
    materiel_id: int | None = None,
    emprunteur_id: int | None = None,
    en_cours: bool | None = None,
    en_retard: bool | None = None,
    date_debut: date | None = None,
    date_fin: date | None = None,
    compte: CompteCourant = Depends(exiger("magasin.exports")),
    db: Session = Depends(get_db),
) -> Response:
    if date_debut and date_fin and date_debut > date_fin:
        raise ErreurMetier("La date de début doit précéder la date de fin.")
    contenu = svc.xlsx_mouvements(
        db,
        materiel_id=materiel_id,
        emprunteur_id=emprunteur_id,
        en_cours=en_cours,
        en_retard=en_retard,
        date_debut=date_debut,
        date_fin=date_fin,
    )
    _exporter(db, compte, "Excel", "mouvements")
    return _xlsx(contenu, f"mouvements_{svc.horodatage()}.xlsx")


@router.get("/rapport.xlsx")
def rapport(date_debut: date | None = None, date_fin: date | None = None,
           compte: CompteCourant = Depends(exiger("magasin.exports")), db: Session = Depends(get_db)) -> Response:
    contenu = svc.xlsx_rapport(db, date_debut, date_fin)
    _exporter(db, compte, "Excel", "rapport")
    return _xlsx(contenu, f"rapport_{svc.horodatage()}.xlsx")


@router.get("/inventaires/{ref}.xlsx")
def inventaire(ref: str, compte: CompteCourant = Depends(exiger("magasin.exports")),
               db: Session = Depends(get_db)) -> Response:
    contenu = svc.xlsx_inventaire(db, ref)
    _exporter(db, compte, "Excel", "inventaire", {"reference": ref})
    return _xlsx(contenu, f"inventaire_{ref}.xlsx")


# ---------- Rapports PDF ----------
def _pdf(contenu: bytes, nom: str) -> Response:
    return Response(
        content=contenu,
        media_type=pdf.MIME_PDF,
        headers={
            "Content-Disposition": f"attachment; filename=\"{nom}\"; filename*=UTF-8''{quote(nom)}",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/etat-stock.pdf")
def pdf_etat_stock(compte: CompteCourant = Depends(exiger("magasin.exports")),
                   db: Session = Depends(get_db)) -> Response:
    contenu = svc_pdf.etat_stock(db, auteur=compte.nom_complet)
    _exporter(db, compte, "PDF", "etat_stock")
    return _pdf(contenu, f"etat_stock_{pdf.horodatage()}.pdf")


@router.get("/rapport.pdf")
def pdf_rapport(date_debut: date | None = None, date_fin: date | None = None,
                compte: CompteCourant = Depends(exiger("magasin.exports")),
                db: Session = Depends(get_db)) -> Response:
    contenu = svc_pdf.rapport_periode(db, date_debut, date_fin, auteur=compte.nom_complet)
    _exporter(db, compte, "PDF", "rapport")
    return _pdf(contenu, f"rapport_magasin_{pdf.horodatage()}.pdf")


# ---------- Listes PDF (mêmes filtres que les exports Excel) ----------
@router.get("/materiels.pdf")
def pdf_materiels(
    q: str | None = None,
    categorie_id: int | None = None,
    etat: EtatFiltre | None = None,
    ids: str | None = None,
    compte: CompteCourant = Depends(exiger("magasin.exports")),
    db: Session = Depends(get_db),
) -> Response:
    contenu = listes_pdf.materiels(db, q=q, categorie_id=categorie_id, etat=etat, ids=ids_selection(ids),
                                   auteur=compte.nom_complet)
    _exporter(db, compte, "PDF", "materiels")
    return _pdf(contenu, f"materiel_{pdf.horodatage()}.pdf")


@router.get("/mouvements.pdf")
def pdf_mouvements(
    materiel_id: int | None = None,
    emprunteur_id: int | None = None,
    en_cours: bool | None = None,
    en_retard: bool | None = None,
    date_debut: date | None = None,
    date_fin: date | None = None,
    compte: CompteCourant = Depends(exiger("magasin.exports")),
    db: Session = Depends(get_db),
) -> Response:
    if date_debut and date_fin and date_debut > date_fin:
        raise ErreurMetier("La date de début doit précéder la date de fin.")
    contenu = listes_pdf.mouvements(
        db, auteur=compte.nom_complet, materiel_id=materiel_id, emprunteur_id=emprunteur_id, en_cours=en_cours,
        en_retard=en_retard, date_debut=date_debut, date_fin=date_fin,
    )
    _exporter(db, compte, "PDF", "mouvements")
    return _pdf(contenu, f"mouvements_{pdf.horodatage()}.pdf")


@router.get("/inventaires/{ref}.pdf")
def pdf_inventaire(ref: str, compte: CompteCourant = Depends(exiger("magasin.exports")),
                   db: Session = Depends(get_db)) -> Response:
    contenu = listes_pdf.inventaire(db, ref, auteur=compte.nom_complet)
    _exporter(db, compte, "PDF", "inventaire", {"reference": ref})
    return _pdf(contenu, f"inventaire_{ref}.pdf")



StatutReservationFiltre = Literal["confirmee", "honoree", "annulee", "non_honoree"]


def _filtres_reservations(statut: str | None, du: date | None, au: date | None, q: str | None,
                          ids: str | None) -> dict:
    if du and au and du > au:
        raise ErreurMetier("La date de début doit précéder la date de fin.")
    return {"statut": statut, "du": du, "au": au, "q": q, "ids": ids_selection(ids)}


@router.get("/reservations.xlsx")
def reservations_xlsx(statut: StatutReservationFiltre | None = None, du: date | None = None,
                      au: date | None = None, q: str | None = None, ids: str | None = None,
                      compte: CompteCourant = Depends(exiger("magasin.exports")),
                      db: Session = Depends(get_db)) -> Response:
    contenu = svc.xlsx_reservations(db, **_filtres_reservations(statut, du, au, q, ids))
    _exporter(db, compte, "Excel", "reservations")
    return _xlsx(contenu, f"reservations_{svc.horodatage()}.xlsx")


@router.get("/reservations.pdf")
def reservations_pdf(statut: StatutReservationFiltre | None = None, du: date | None = None,
                     au: date | None = None, q: str | None = None, ids: str | None = None,
                     compte: CompteCourant = Depends(exiger("magasin.exports")),
                     db: Session = Depends(get_db)) -> Response:
    contenu = listes_pdf.reservations(db, auteur=compte.nom_complet, **_filtres_reservations(statut, du, au, q, ids))
    _exporter(db, compte, "PDF", "reservations")
    return _pdf(contenu, f"reservations_{pdf.horodatage()}.pdf")


# ---------- Tout exporter (archive ZIP) ----------
def zip_reponse(contenu: bytes, nom: str) -> Response:
    return Response(content=contenu, media_type=MIME_ZIP, headers={
        "Content-Disposition": f"attachment; filename=\"{nom}\"; filename*=UTF-8''{quote(nom)}",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    })


@router.get("/archive.zip")
def archive(date_debut: date | None = None, date_fin: date | None = None,
            compte: CompteCourant = Depends(exiger("magasin.exports")),
            db: Session = Depends(get_db)) -> Response:
    """Toutes les listes en Excel et en PDF, l'état du stock, le rapport de la période et les inventaires."""
    if date_debut and date_fin and date_debut > date_fin:
        raise ErreurMetier("La date de début doit précéder la date de fin.")
    fichiers = svc_archive.fichiers(db, date_debut, date_fin, auteur=compte.nom_complet)
    contenu = zipper("export complet du Magasin", fichiers, auteur=compte.nom_complet)
    journaliser(db, compte, "EXPORT_ARCHIVE", details={"fichiers": len(fichiers), "taille_ko": len(contenu) // 1024})
    db.commit()
    return zip_reponse(contenu, f"export_magasin_{pdf.horodatage()}.zip")
