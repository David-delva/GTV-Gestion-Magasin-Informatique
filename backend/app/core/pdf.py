"""Rapports PDF (reportlab) aux couleurs de Gabon Télévision.

Tout est produit sur le poste : polices standard PDF (Helvetica, encodage WinAnsi qui couvre le français),
logo embarqué dans le paquet, aucune ressource en ligne.
"""
from __future__ import annotations

import io
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    Flowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from xml.sax.saxutils import escape

from app import __version__
from app.bases import utcnow
from app.config import APP_NAME
from app.core.commun import fuseau_local

MIME_PDF = "application/pdf"
LOGO = Path(__file__).with_name("ressources") / "logo_gtv.png"

BLEU = colors.Color(61 / 255, 85 / 255, 165 / 255)
BLEU_FONCE = colors.Color(36 / 255, 51 / 255, 108 / 255)
BLEU_PALE = colors.Color(236 / 255, 240 / 255, 250 / 255)
ENCRE = colors.Color(56 / 255, 65 / 255, 82 / 255)
GRIS = colors.Color(103 / 255, 114 / 255, 133 / 255)
ROUGE = colors.Color(200 / 255, 34 / 255, 42 / 255)

_styles = getSampleStyleSheet()
TITRE = ParagraphStyle("titre", parent=_styles["Title"], fontName="Helvetica-Bold", fontSize=17,
                       textColor=BLEU_FONCE, alignment=0, spaceAfter=2)
SOUS_TITRE = ParagraphStyle("sous_titre", parent=_styles["Normal"], fontSize=9.5, textColor=GRIS, spaceAfter=8)
SECTION = ParagraphStyle("section", parent=_styles["Heading2"], fontName="Helvetica-Bold", fontSize=12,
                         textColor=BLEU, spaceBefore=10, spaceAfter=5)
TEXTE = ParagraphStyle("texte", parent=_styles["Normal"], fontSize=9, leading=11.5, textColor=ENCRE)
CELLULE = ParagraphStyle("cellule", parent=TEXTE, fontSize=8, leading=9.6)
CELLULE_DROITE = ParagraphStyle("cellule_droite", parent=CELLULE, alignment=TA_RIGHT)
ENTETE = ParagraphStyle("entete", parent=CELLULE, fontName="Helvetica-Bold", textColor=colors.white)
VIDE = ParagraphStyle("vide", parent=TEXTE, textColor=GRIS, fontName="Helvetica-Oblique")
CELLULE_ALERTE = ParagraphStyle("cellule_alerte", parent=CELLULE, textColor=ROUGE, fontName="Helvetica-Bold")
CELLULE_ALERTE_DROITE = ParagraphStyle("cellule_alerte_droite", parent=CELLULE_ALERTE, alignment=TA_RIGHT)


def _style_cellule(a_droite: bool, alerte: bool) -> ParagraphStyle:
    if alerte:
        return CELLULE_ALERTE_DROITE if a_droite else CELLULE_ALERTE
    return CELLULE_DROITE if a_droite else CELLULE


def maintenant_local() -> datetime:
    return utcnow().astimezone(fuseau_local())


def horodatage() -> str:
    return f"{maintenant_local():%Y%m%d_%H%M}"


def fcfa(valeur: int | float | None) -> str:
    if valeur is None:
        return ""
    return f"{int(valeur):,} FCFA".replace(",", " ")


def date_fr(valeur: date | datetime | None) -> str:
    if valeur is None:
        return ""
    if isinstance(valeur, datetime):
        return f"{valeur.astimezone(fuseau_local()):%d/%m/%Y %H:%M}"
    return f"{valeur:%d/%m/%Y}"


def texte(valeur: Any, style: ParagraphStyle = CELLULE) -> Paragraph:
    """Paragraphe échappé : le contenu saisi par les utilisateurs n'est jamais interprété comme balisage."""
    return Paragraph(escape("" if valeur is None else str(valeur)), style)


def titre_section(libelle: str) -> Paragraph:
    return Paragraph(escape(libelle), SECTION)


def tableau(
    entetes: Sequence[str],
    lignes: Sequence[Sequence[Any]],
    largeurs: Sequence[float],
    *,
    droite: Sequence[int] = (),
    total: Sequence[Any] | None = None,
    vide: str = "Aucune donnée.",
    alerte: Sequence[bool] | None = None,
) -> Flowable:
    """Tableau à en-tête bleu répété à chaque page, lignes alternées, colonnes numériques à droite."""
    if not lignes:
        return Paragraph(escape(vide), VIDE)
    donnees: list[list[Any]] = [[texte(e, ENTETE) for e in entetes]]
    for n, ligne in enumerate(lignes):
        rouge = bool(alerte and alerte[n])
        donnees.append([v if isinstance(v, Flowable) else texte(v, _style_cellule(i in droite, rouge))
                        for i, v in enumerate(ligne)])
    if total is not None:
        donnees.append([texte(v, ParagraphStyle("t", parent=CELLULE_DROITE if i in droite else CELLULE,
                                                fontName="Helvetica-Bold")) for i, v in enumerate(total)])
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), BLEU),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.Color(0.85, 0.87, 0.9)),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    for i in range(1, len(lignes) + 1):
        if i % 2 == 0:
            style.append(("BACKGROUND", (0, i), (-1, i), BLEU_PALE))
    if total is not None:
        style.append(("LINEABOVE", (0, -1), (-1, -1), 0.8, BLEU_FONCE))
    # splitInRow=1 : une ligne plus haute qu'une page (texte libre long) se coupe entre les pages au
    # lieu de faire échouer tout le document (LayoutError).
    t = Table(donnees, colWidths=list(largeurs), repeatRows=1, splitInRow=1)
    t.setStyle(TableStyle(style))
    return t


def cote_a_cote(gauche: list[Flowable], droite: list[Flowable], largeur: float) -> Flowable:
    """Deux blocs (titre + tableau) sur une même ligne, chacun sur la moitié de la largeur."""
    t = Table([[gauche, droite]], colWidths=[largeur / 2, largeur / 2])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (0, 0), 0), ("RIGHTPADDING", (0, 0), (0, 0), 6),
        ("LEFTPADDING", (1, 0), (1, 0), 6), ("RIGHTPADDING", (1, 0), (1, 0), 0),
    ]))
    return t


def indicateurs(paires: Sequence[tuple[str, Any]], largeur: float) -> Flowable:
    """Bandeau de chiffres clés (libellé au-dessus, valeur en gras)."""
    n = max(1, len(paires))
    cellules = [[Paragraph(f"<font size=7.5 color='#677285'>{escape(lib.upper())}</font><br/>"
                           f"<font size=13><b>{escape(str(val))}</b></font>", TEXTE) for lib, val in paires]]
    t = Table(cellules, colWidths=[largeur / n] * n)
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.6, BLEU),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.Color(0.8, 0.84, 0.92)),
        ("BACKGROUND", (0, 0), (-1, -1), BLEU_PALE),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return KeepTogether([t, Spacer(1, 4 * mm)])


class Rapport:
    """Document A4 avec en-tête (logo, secteur), pied de page (édition, page N/M)."""

    def __init__(self, titre: str, secteur: str, *, paysage: bool = False, sous_titre: str | None = None,
                 auteur: str | None = None) -> None:
        self.titre = titre
        self.secteur = secteur
        self.taille = landscape(A4) if paysage else A4
        self.marge = 14 * mm
        self.largeur_utile = self.taille[0] - 2 * self.marge
        self.auteur = auteur
        self.edition = maintenant_local()
        self.elements: list[Flowable] = [
            Paragraph(escape(titre), TITRE),
            Paragraph(escape(sous_titre or f"Édité le {self.edition:%d/%m/%Y à %H:%M}"), SOUS_TITRE),
        ]

    def ajouter(self, *elements: Flowable) -> None:
        self.elements.extend(elements)

    def _decor(self, canvas: Canvas, doc: SimpleDocTemplate) -> None:
        largeur, hauteur = self.taille
        canvas.saveState()
        # Bandeau supérieur
        canvas.setFillColor(BLEU)
        canvas.rect(0, hauteur - 4 * mm, largeur, 4 * mm, stroke=0, fill=1)
        if LOGO.is_file():
            canvas.drawImage(str(LOGO), self.marge, hauteur - 19 * mm, width=17 * mm, height=14.4 * mm,
                             preserveAspectRatio=True, mask="auto")
        canvas.setFillColor(BLEU_FONCE)
        canvas.setFont("Helvetica-Bold", 10)
        canvas.drawString(self.marge + 20 * mm, hauteur - 11 * mm, "Gabon Télévision")
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(GRIS)
        canvas.drawString(self.marge + 20 * mm, hauteur - 15.5 * mm, f"{APP_NAME} · {self.secteur}")
        canvas.drawRightString(largeur - self.marge, hauteur - 11 * mm, self.titre)
        canvas.setStrokeColor(colors.Color(0.85, 0.87, 0.9))
        canvas.setLineWidth(0.5)
        canvas.line(self.marge, hauteur - 21 * mm, largeur - self.marge, hauteur - 21 * mm)
        # Pied de page
        canvas.line(self.marge, 12 * mm, largeur - self.marge, 12 * mm)
        canvas.setFont("Helvetica", 7.5)
        pied = f"Édité le {self.edition:%d/%m/%Y à %H:%M}"
        if self.auteur:
            pied += f" par {self.auteur}"
        canvas.drawString(self.marge, 8 * mm, f"{pied} · {APP_NAME} {__version__} · document interne")
        canvas.drawRightString(largeur - self.marge, 8 * mm, f"Page {doc.page}")
        canvas.restoreState()

    def octets(self) -> bytes:
        tampon = io.BytesIO()
        doc = SimpleDocTemplate(
            tampon, pagesize=self.taille, leftMargin=self.marge, rightMargin=self.marge,
            topMargin=25 * mm, bottomMargin=17 * mm, title=self.titre, author=APP_NAME,
            subject=self.secteur, creator=f"{APP_NAME} {__version__}",
        )
        doc.build(self.elements, onFirstPage=self._decor, onLaterPages=self._decor)
        return tampon.getvalue()


def liste(
    titre: str,
    secteur: str,
    entetes: Sequence[str],
    lignes: Sequence[Sequence[Any]],
    poids: Sequence[float],
    *,
    auteur: str | None = None,
    sous_titre: str | None = None,
    chiffres: Sequence[tuple[str, Any]] | None = None,
    droite: Sequence[int] = (),
    total: Sequence[Any] | None = None,
    alerte: Sequence[bool] | None = None,
    vide: str = "Aucune donnée.",
) -> bytes:
    """Liste au format A4 paysage : bandeau de chiffres facultatif puis un tableau sur toute la largeur.

    `poids` donne la part de largeur de chaque colonne (normalisée : la somme n'a pas à valoir 1).
    """
    r = Rapport(titre, secteur, paysage=True, auteur=auteur, sous_titre=sous_titre)
    largeur = r.largeur_utile
    if chiffres:
        r.ajouter(indicateurs(chiffres, largeur))
    somme = sum(poids) or 1
    r.ajouter(tableau(entetes, lignes, [p / somme * largeur for p in poids], droite=droite, total=total,
                      alerte=alerte, vide=vide))
    return r.octets()
