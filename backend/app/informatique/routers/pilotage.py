"""Inventaires, tableau de bord, rapports, journal et exports du parc informatique."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.auth.services import parametres
from app.bases.auth import get_db_auth
from app.bases.informatique import get_db_info as get_db
from app.core.deps import CompteCourant, exiger
from app.informatique.routers.commun import piece
from app.informatique.schemas import (
    ActionJournal,
    ClotureInventaireIn,
    EtatEquipement,
    InventaireDetail,
    InventaireIn,
    InventaireOut,
    JournalOut,
    Page,
    RapportInfo,
    ScanIn,
    ScanOut,
    TableauBordInfo,
)
from app.core.archive import MIME_ZIP, zipper
from app.core.commun import ids_selection
from app.core.errors import ErreurMetier
from app.core.pdf import MIME_PDF
from app.core.pdf import horodatage as horodatage_pdf
from app.informatique.services import archive as svc_archive
from app.informatique.services import exports as svc_exports
from app.informatique.services import listes_pdf as svc_listes_pdf
from app.informatique.services import rapports_pdf as svc_pdf
from app.informatique.services import inventaires as svc_inventaires
from app.informatique.services import journal as svc_journal
from app.informatique.services import stats as svc_stats

router = APIRouter(tags=["informatique : pilotage"])
LECTURE = [Depends(exiger("informatique.lecture"))]


# ---------- Inventaires ----------
@router.get("/inventaires", response_model=list[InventaireOut], dependencies=LECTURE)
def lister_inventaires(db: Session = Depends(get_db)) -> list[InventaireOut]:
    return svc_inventaires.lister(db)


@router.get("/inventaires/{reference}", response_model=InventaireDetail, dependencies=LECTURE)
def detail_inventaire(reference: str, db: Session = Depends(get_db)) -> InventaireDetail:
    return svc_inventaires.detail(db, reference)


@router.post("/inventaires", response_model=InventaireOut, status_code=201)
def demarrer(data: InventaireIn, db: Session = Depends(get_db),
             operateur: CompteCourant = Depends(exiger("informatique.inventaire"))) -> InventaireOut:
    return svc_inventaires.demarrer(db, data, operateur)


@router.post("/inventaires/{reference}/scan", response_model=ScanOut)
def scanner(reference: str, data: ScanIn, db: Session = Depends(get_db),
            operateur: CompteCourant = Depends(exiger("informatique.inventaire"))) -> ScanOut:
    return svc_inventaires.scanner(db, reference, data, operateur)


@router.delete("/inventaires/{reference}/pointages/{equipement_id}", status_code=204)
def annuler_pointage(reference: str, equipement_id: int, db: Session = Depends(get_db),
                     operateur: CompteCourant = Depends(exiger("informatique.inventaire"))) -> Response:
    svc_inventaires.annuler_pointage(db, reference, equipement_id, operateur)
    return Response(status_code=204)


@router.post("/inventaires/{reference}/cloturer", response_model=InventaireDetail)
def cloturer(reference: str, data: ClotureInventaireIn, db: Session = Depends(get_db),
             operateur: CompteCourant = Depends(exiger("informatique.inventaire"))) -> InventaireDetail:
    return svc_inventaires.cloturer(db, reference, data.mettre_a_jour_emplacements, operateur)


# ---------- Tableau de bord et rapports ----------
@router.get("/stats/tableau-bord", response_model=TableauBordInfo, dependencies=LECTURE)
def tableau_bord(db: Session = Depends(get_db), db_auth: Session = Depends(get_db_auth)) -> TableauBordInfo:
    return svc_stats.tableau_bord(db, parametres.entier(db_auth, "seuil_renouvellement_ans"))


@router.get("/stats/rapport", response_model=RapportInfo, dependencies=LECTURE)
def rapport(date_debut: date | None = None, date_fin: date | None = None,
            db: Session = Depends(get_db)) -> RapportInfo:
    return svc_stats.rapport(db, date_debut, date_fin)


# ---------- Journal ----------
@router.get("/journal", response_model=Page[JournalOut], dependencies=[Depends(exiger("informatique.administration"))])
def journal(
    date_debut: date | None = None, date_fin: date | None = None, utilisateur_id: int | None = None,
    action: str | None = None, entite: str | None = None, q: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=500), db: Session = Depends(get_db),
) -> Page[JournalOut]:
    items, total, page, page_size = svc_journal.lister(
        db, date_debut=date_debut, date_fin=date_fin, utilisateur_id=utilisateur_id, action=action, entite=entite,
        q=q, page=page, page_size=page_size)
    return Page[JournalOut](items=items, total=total, page=page, page_size=page_size)


@router.get("/journal/actions", response_model=list[ActionJournal],
            dependencies=[Depends(exiger("informatique.administration"))])
def actions() -> list[ActionJournal]:
    return [ActionJournal(code=c, libelle=l) for c, l in svc_journal.LIBELLES_ACTIONS.items()]


# ---------- Exports Excel ----------
def _xlsx(contenu: bytes, nom: str) -> Response:
    return piece(contenu, svc_exports.MIME_XLSX, f"{nom}_{svc_exports.horodatage()}.xlsx")


def _exporter(db: Session, compte: CompteCourant, format_: str, cible: str) -> None:
    svc_journal.journaliser(db, compte, "EXPORT", cible, None, {"format": format_})
    db.commit()


@router.get("/exports/equipements.xlsx")
def export_equipements(
    q: str | None = None, etat: EtatEquipement | None = None, type_id: int | None = None,
    service: str | None = None, ids: str | None = None,
    compte: CompteCourant = Depends(exiger("informatique.exports")), db: Session = Depends(get_db),
) -> Response:
    contenu = svc_exports.xlsx_equipements(db, q=q, etat=etat, type_id=type_id, service=service,
                                           ids=ids_selection(ids))
    _exporter(db, compte, "Excel", "equipements")
    return _xlsx(contenu, "parc_informatique")


@router.get("/exports/affectations.xlsx")
def export_affectations(en_cours: bool | None = None,
                        compte: CompteCourant = Depends(exiger("informatique.exports")),
                        db: Session = Depends(get_db)) -> Response:
    contenu = svc_exports.xlsx_affectations(db, en_cours)
    _exporter(db, compte, "Excel", "affectations")
    return _xlsx(contenu, "affectations")


@router.get("/exports/interventions.xlsx")
def export_interventions(compte: CompteCourant = Depends(exiger("informatique.exports")),
                         db: Session = Depends(get_db)) -> Response:
    contenu = svc_exports.xlsx_interventions(db)
    _exporter(db, compte, "Excel", "interventions")
    return _xlsx(contenu, "interventions")


@router.get("/exports/logiciels.xlsx")
def export_logiciels(compte: CompteCourant = Depends(exiger("informatique.exports")),
                     db: Session = Depends(get_db)) -> Response:
    contenu = svc_exports.xlsx_logiciels(db)
    _exporter(db, compte, "Excel", "logiciels")
    return _xlsx(contenu, "logiciels")


# ---------- Rapports PDF ----------
@router.get("/exports/etat-parc.pdf")
def pdf_etat_parc(compte: CompteCourant = Depends(exiger("informatique.exports")), db: Session = Depends(get_db),
                  db_auth: Session = Depends(get_db_auth)) -> Response:
    contenu = svc_pdf.etat_parc(db, parametres.entier(db_auth, "seuil_renouvellement_ans"), auteur=compte.nom_complet)
    _exporter(db, compte, "PDF", "etat_parc")
    return piece(contenu, MIME_PDF, f"etat_parc_{horodatage_pdf()}.pdf")


@router.get("/exports/rapport.pdf")
def pdf_rapport(date_debut: date | None = None, date_fin: date | None = None,
                compte: CompteCourant = Depends(exiger("informatique.exports")),
                db: Session = Depends(get_db)) -> Response:
    contenu = svc_pdf.rapport_periode(db, date_debut, date_fin, auteur=compte.nom_complet)
    _exporter(db, compte, "PDF", "rapport")
    return piece(contenu, MIME_PDF, f"rapport_informatique_{horodatage_pdf()}.pdf")


# ---------- Listes PDF (mêmes filtres que les exports Excel) ----------
@router.get("/exports/equipements.pdf")
def pdf_equipements(
    q: str | None = None, etat: EtatEquipement | None = None, type_id: int | None = None,
    service: str | None = None, ids: str | None = None,
    compte: CompteCourant = Depends(exiger("informatique.exports")), db: Session = Depends(get_db),
) -> Response:
    contenu = svc_listes_pdf.equipements(db, auteur=compte.nom_complet, q=q, etat=etat, type_id=type_id,
                                         service=service, ids=ids_selection(ids))
    _exporter(db, compte, "PDF", "equipements")
    return piece(contenu, MIME_PDF, f"parc_informatique_{horodatage_pdf()}.pdf")


@router.get("/exports/affectations.pdf")
def pdf_affectations(en_cours: bool | None = None, compte: CompteCourant = Depends(exiger("informatique.exports")),
                     db: Session = Depends(get_db)) -> Response:
    contenu = svc_listes_pdf.affectations(db, en_cours, auteur=compte.nom_complet)
    _exporter(db, compte, "PDF", "affectations")
    return piece(contenu, MIME_PDF, f"affectations_{horodatage_pdf()}.pdf")


@router.get("/exports/interventions.pdf")
def pdf_interventions(compte: CompteCourant = Depends(exiger("informatique.exports")),
                      db: Session = Depends(get_db)) -> Response:
    contenu = svc_listes_pdf.interventions(db, auteur=compte.nom_complet)
    _exporter(db, compte, "PDF", "interventions")
    return piece(contenu, MIME_PDF, f"interventions_{horodatage_pdf()}.pdf")


@router.get("/exports/logiciels.pdf")
def pdf_logiciels(compte: CompteCourant = Depends(exiger("informatique.exports")),
                  db: Session = Depends(get_db)) -> Response:
    contenu = svc_listes_pdf.logiciels(db, auteur=compte.nom_complet)
    _exporter(db, compte, "PDF", "logiciels")
    return piece(contenu, MIME_PDF, f"logiciels_{horodatage_pdf()}.pdf")


# ---------- Tout exporter (archive ZIP) ----------
@router.get("/exports/archive.zip")
def archive(date_debut: date | None = None, date_fin: date | None = None,
            compte: CompteCourant = Depends(exiger("informatique.exports")), db: Session = Depends(get_db),
            db_auth: Session = Depends(get_db_auth)) -> Response:
    """Toutes les listes en Excel et en PDF, l'état du parc et le rapport de la période."""
    if date_debut and date_fin and date_debut > date_fin:
        raise ErreurMetier("La date de début doit précéder la date de fin.")
    fichiers = svc_archive.fichiers(db, parametres.entier(db_auth, "seuil_renouvellement_ans"), date_debut,
                                    date_fin, auteur=compte.nom_complet)
    contenu = zipper("export complet de l'Informatique", fichiers, auteur=compte.nom_complet)
    svc_journal.journaliser(db, compte, "EXPORT_ARCHIVE",
                            details={"fichiers": len(fichiers), "taille_ko": len(contenu) // 1024})
    db.commit()
    return piece(contenu, MIME_ZIP, f"export_informatique_{horodatage_pdf()}.zip")
