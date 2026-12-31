"""Exports Excel (.xlsx) : matériel, mouvements, rapport, inventaire.

Dates converties à l'heure de Libreville, montants en FCFA, en-têtes figés avec filtres automatiques.
"""
from __future__ import annotations

import io
import re
from collections.abc import Iterable, Sequence
from datetime import date, datetime
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy.orm import Session

from app.config import APP_NAME
from app.bases import utcnow
from app.magasin.services import inventaires as svc_inventaires
from app.magasin.services import materiels as svc_materiels
from app.magasin.services import mouvements as svc_mouvements
from app.magasin.services import reservations as svc_reservations
from app.magasin.services import stats as svc_stats
from app.core.commun import fuseau_local

MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FORMAT_FCFA = '#,##0 "FCFA"'
FORMAT_DATE = "dd/mm/yyyy"
FORMAT_DATE_HEURE = "dd/mm/yyyy hh:mm"

LIBELLES_ETAT = {
    "disponible": "Disponible",
    "en_pret": "En prêt",
    "en_reparation": "En réparation",
    "hors_service": "Hors service",
}
LIBELLES_ETAT_PHYSIQUE = {
    "neuf": "Neuf",
    "bon": "Bon",
    "usage": "Usagé",
    "endommage": "Endommagé",
    "panne": "En panne",
}

_ENTETE_POLICE = Font(bold=True, color="FFFFFF")
_ENTETE_FOND = PatternFill("solid", fgColor="1E3A8A")
_TITRE_POLICE = Font(bold=True, size=14)

# Caractères de contrôle que la norme XML (donc openpyxl) refuse dans une cellule texte
_CARACTERES_ILLEGAUX = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _texte_sur(valeur: Any) -> Any:
    """Texte saisi par un utilisateur : caractères de contrôle retirés (sinon l'export entier plante),
    et toujours écrit comme chaîne, jamais comme formule (un texte commençant par '=', '+', '-' ou '@'
    serait sinon exécuté comme formule par le tableur à l'ouverture)."""
    return _CARACTERES_ILLEGAUX.sub("", valeur) if isinstance(valeur, str) else valeur


def _local(d: datetime | None) -> datetime | None:
    """Datetime UTC → heure locale naïve (Excel ne gère pas les fuseaux)."""
    if d is None:
        return None
    return d.astimezone(fuseau_local()).replace(tzinfo=None)


def _feuille(
    ws: Worksheet,
    titre: str,
    entetes: Sequence[str],
    lignes: Iterable[Sequence[Any]],
    formats: dict[int, str] | None = None,
) -> None:
    """Titre, ligne d'en-têtes stylée, données, filtres, volets figés, largeurs ajustées."""
    formats = formats or {}
    ws.append([titre])
    ws["A1"].font = _TITRE_POLICE
    ws.append([f"Édité le {_local(utcnow()):%d/%m/%Y à %H:%M} — {APP_NAME}"])
    ws["A2"].font = Font(italic=True, color="666666")
    ws.append([])
    ws.append(list(entetes))
    ligne_entete = ws.max_row
    for cellule in ws[ligne_entete]:
        cellule.font = _ENTETE_POLICE
        cellule.fill = _ENTETE_FOND
        cellule.alignment = Alignment(vertical="center")
    largeurs = [len(str(e)) for e in entetes]
    for valeurs_brutes in lignes:
        valeurs = [_texte_sur(v) for v in valeurs_brutes]
        ws.append(valeurs)
        rang = ws.max_row
        for i, valeur in enumerate(valeurs):
            cellule = ws.cell(row=rang, column=i + 1)
            if isinstance(valeur, str):
                # Toujours du texte, jamais une formule (sinon openpyxl écrit '=...' comme formule).
                cellule.data_type = "s"
            if i in formats:
                cellule.number_format = formats[i]
            elif isinstance(valeur, datetime):
                cellule.number_format = FORMAT_DATE_HEURE
            elif isinstance(valeur, date):
                cellule.number_format = FORMAT_DATE
            texte = (
                "00/00/0000 00:00" if isinstance(valeur, datetime)
                else "00/00/0000" if isinstance(valeur, date)
                else str(valeur) if valeur is not None else ""
            )
            largeurs[i] = max(largeurs[i], min(len(texte) + (6 if i in formats else 0), 60))
    for i, largeur in enumerate(largeurs):
        ws.column_dimensions[get_column_letter(i + 1)].width = largeur + 2
    derniere_colonne = get_column_letter(len(entetes))
    ws.auto_filter.ref = f"A{ligne_entete}:{derniere_colonne}{max(ws.max_row, ligne_entete)}"
    ws.freeze_panes = f"A{ligne_entete + 1}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = f"{ligne_entete}:{ligne_entete}"


def _octets(wb: Workbook) -> bytes:
    tampon = io.BytesIO()
    wb.save(tampon)
    return tampon.getvalue()


def horodatage() -> str:
    return f"{_local(utcnow()):%Y%m%d_%H%M}"


# ---------- Matériel ----------
def xlsx_materiels(
    db: Session, *, q: str | None = None, categorie_id: int | None = None, etat: str | None = None,
    ids: list[int] | None = None,
) -> bytes:
    requete = svc_materiels.requete_filtree(q=q, categorie_id=categorie_id, etat=etat, ids=ids)
    materiels = list(db.scalars(requete).unique())
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Matériel"
    _feuille(
        ws,
        f"Inventaire du matériel ({len(materiels)})",
        ["Référence", "Désignation", "Catégorie", "Code-barre", "État", "Date d'achat", "Valeur d'achat", "Notes"],
        (
            [
                m.reference,
                m.designation,
                m.categorie.nom if m.categorie else "",
                m.code_barre or "",
                LIBELLES_ETAT.get(m.etat, m.etat),
                m.date_achat,
                m.valeur_achat,
                m.notes or "",
            ]
            for m in materiels
        ),
        {6: FORMAT_FCFA},
    )
    total = sum(m.valeur_achat or 0 for m in materiels)
    ws.append([])
    ws.append(["", "", "", "", "", "Valeur totale", total])
    ws.cell(row=ws.max_row, column=6).font = Font(bold=True)
    ws.cell(row=ws.max_row, column=7).font = Font(bold=True)
    ws.cell(row=ws.max_row, column=7).number_format = FORMAT_FCFA
    return _octets(wb)


# ---------- Mouvements ----------
def _lignes_mouvements(mouvements: Iterable[Any]) -> Iterable[list[Any]]:
    maintenant = utcnow()
    for m in mouvements:
        en_cours = svc_mouvements.est_en_cours(m)
        en_retard = svc_mouvements.est_en_retard(m, maintenant)
        statut = "En retard" if en_retard else "En cours" if en_cours else "Rendu"
        yield [
            m.id,
            _local(m.date_mouvement),
            m.materiel.reference,
            m.materiel.designation,
            m.emprunteur.nom_complet,
            m.emprunteur.service or "",
            m.emprunteur.telephone or "",
            m.motif or "",
            LIBELLES_ETAT_PHYSIQUE.get(m.etat_sortie or "", m.etat_sortie or ""),
            _local(m.date_retour_prevue),
            _local(m.date_retour_effective),
            LIBELLES_ETAT_PHYSIQUE.get(m.etat_retour or "", m.etat_retour or ""),
            statut,
            m.valide_par or "",
            m.remarque or "",
        ]


ENTETES_MOUVEMENTS = [
    "N° bon", "Date de sortie", "Référence", "Désignation", "Emprunteur", "Service", "Téléphone", "Motif",
    "État à la sortie", "Retour prévu", "Retour effectif", "État au retour", "Statut", "Validé par", "Remarque",
]


def xlsx_mouvements(db: Session, **filtres: Any) -> bytes:
    mouvements = list(db.scalars(svc_mouvements.requete_filtree(**filtres)).unique())
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Mouvements"
    _feuille(ws, f"Mouvements de matériel ({len(mouvements)})", ENTETES_MOUVEMENTS, _lignes_mouvements(mouvements))
    return _octets(wb)



LIBELLES_STATUT_RESERVATION = {
    "confirmee": "Confirmée", "honoree": "Honorée", "annulee": "Annulée", "non_honoree": "Non honorée",
}


def xlsx_reservations(db: Session, ids: list[int] | None = None, **filtres: Any) -> bytes:
    """Une ligne par matériel réservé (filtrable dans Excel par réservation, emprunteur ou matériel)."""
    requete = svc_reservations.requete_filtree(**filtres)
    if ids:
        requete = requete.where(svc_reservations.Reservation.id.in_(ids))
    liste = list(db.scalars(requete).unique())
    maintenant = utcnow()
    lignes = []
    for r in liste:
        statut = LIBELLES_STATUT_RESERVATION.get(svc_reservations.statut_calcule(r, maintenant), r.statut)
        for ligne in r.lignes:
            lignes.append([
                r.numero, _local(r.date_debut), _local(r.date_fin), r.emprunteur.nom_complet,
                r.emprunteur.service or "", r.motif, ligne.materiel.reference, ligne.materiel.designation,
                "Oui" if ligne.mouvement_id else "Non", ligne.mouvement_id or "", statut, r.cree_par or "",
                _local(r.created_at), r.remarque or "",
            ])
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Réservations"
    _feuille(ws, f"Réservations de matériel ({len(liste)})", [
        "N° réservation", "Début", "Fin", "Emprunteur", "Service", "Motif", "Référence", "Désignation", "Sorti",
        "N° bon", "Statut", "Créée par", "Créée le", "Remarque",
    ], lignes)
    return _octets(wb)


# ---------- Rapport ----------
def xlsx_rapport(db: Session, date_debut: date | None, date_fin: date | None) -> bytes:
    r = svc_stats.rapports(db, date_debut, date_fin)
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Synthèse"
    periode = f"du {r.date_debut:%d/%m/%Y} au {r.date_fin:%d/%m/%Y}"
    _feuille(
        ws,
        f"Rapport d'activité {periode}",
        ["Indicateur", "Valeur"],
        [
            ["Sorties", r.nb_sorties],
            ["Retours", r.nb_retours],
            ["Retards", r.nb_retards],
            ["Durée moyenne d'un prêt (heures)", r.duree_moyenne_heures if r.duree_moyenne_heures is not None else "—"],
        ],
    )
    _feuille(
        wb.create_sheet("Matériels"),
        f"Matériels les plus empruntés {periode}",
        ["Référence", "Désignation", "Sorties"],
        ([t.reference, t.designation, t.nb_sorties] for t in r.top_materiels),
    )
    _feuille(
        wb.create_sheet("Emprunteurs"),
        f"Principaux emprunteurs {periode}",
        ["Emprunteur", "Service", "Sorties"],
        ([t.nom_complet, t.service or "", t.nb_sorties] for t in r.top_emprunteurs),
    )
    _feuille(
        wb.create_sheet("Catégories"),
        f"Sorties par catégorie {periode}",
        ["Catégorie", "Sorties"],
        ([c.categorie, c.nb_sorties] for c in r.par_categorie),
    )
    mouvements = list(
        db.scalars(svc_mouvements.requete_filtree(date_debut=r.date_debut, date_fin=r.date_fin)).unique()
    )
    _feuille(wb.create_sheet("Détail"), f"Mouvements {periode}", ENTETES_MOUVEMENTS, _lignes_mouvements(mouvements))
    return _octets(wb)


# ---------- Inventaire ----------
def xlsx_inventaire(db: Session, ref: str) -> bytes:
    d = svc_inventaires.detail(db, ref)
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Synthèse"
    _feuille(
        ws,
        f"Inventaire {d.reference_session}",
        ["Indicateur", "Valeur"],
        [
            ["Début", _local(d.debut)],
            ["Fin", _local(d.fin) if d.fin else "En cours"],
            ["Responsable", d.observateur or ""],
            ["Matériels attendus", d.nb_attendus],
            ["Présents", d.nb_presents],
            ["En prêt (absence attendue)", d.nb_en_pret],
            ["Manquants" if d.cloture else "Restant à pointer", d.nb_manquants],
            ["Écarts d'état", d.nb_ecarts],
        ],
    )

    def statut(l: Any) -> str:
        if l.present:
            return "Présent"
        if l.etat_attendu == "en_pret":
            return "En prêt"
        return "Manquant" if d.cloture else "Non pointé"

    _feuille(
        wb.create_sheet("Détail"),
        f"Inventaire {d.reference_session} — détail",
        ["Référence", "Désignation", "Catégorie", "Code-barre", "État enregistré", "Statut", "État constaté",
         "Pointé le", "Écart", "Remarque"],
        (
            [
                l.reference,
                l.designation,
                l.categorie_nom or "",
                l.code_barre or "",
                LIBELLES_ETAT.get(l.etat_attendu, l.etat_attendu),
                statut(l),
                LIBELLES_ETAT_PHYSIQUE.get(l.etat_constate or "", l.etat_constate or ""),
                _local(l.date) if l.present else None,
                "Oui" if l.ecart else "",
                l.remarque or "",
            ]
            for l in d.lignes
        ),
    )
    return _octets(wb)
