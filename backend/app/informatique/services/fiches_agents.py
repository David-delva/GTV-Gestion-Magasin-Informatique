"""Fiche individuelle d'affectation : un agent, le matériel qu'il détient, l'engagement et les signatures.

Imprimée au moment de la remise du matériel (ou d'un contrôle), signée par l'agent et par le service
informatique, puis classée. La fiche de tous les agents s'imprime en un seul PDF, un agent par page.
"""
from __future__ import annotations

from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Flowable, KeepTogether, PageBreak, Paragraph, Spacer, Table, TableStyle
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.bases import utcnow
from app.core import pdf
from app.informatique.models import Affectation, Agent
from app.informatique.services import agents as svc_agents
from app.informatique.services import equipements as svc_equipements
from app.informatique.services.exports import LIBELLES_ETAT
from app.informatique.services.rapports_pdf import SECTEUR

TITRE = "Fiche individuelle d'affectation"

_LIBELLE = ParagraphStyle("fiche_libelle", parent=pdf.CELLULE, textColor=pdf.GRIS, fontSize=7.5)
_VALEUR = ParagraphStyle("fiche_valeur", parent=pdf.CELLULE, fontName="Helvetica-Bold", fontSize=9.5,
                         leading=11.5)
_ENGAGEMENT = ParagraphStyle("fiche_engagement", parent=pdf.TEXTE, fontSize=8.5, leading=11.5)
_SIGNATURE = ParagraphStyle("fiche_signature", parent=pdf.TEXTE, fontSize=8.5, leading=11, spaceAfter=4)


def _identite(a: Agent, largeur: float) -> Flowable:
    """Cartouche de l'agent : nom en grand, puis ses coordonnées sur deux colonnes."""
    def champ(libelle: str, valeur: str | None) -> list[Paragraph]:
        return [pdf.texte(libelle.upper(), _LIBELLE), pdf.texte(valeur or "—", _VALEUR)]

    paires = [("Nom et prénom", a.nom_complet), ("Matricule", a.matricule), ("Service", a.service),
              ("Fonction", a.fonction), ("Bureau", a.bureau), ("Téléphone", a.telephone),
              ("E-mail", a.email), ("Statut", "Actif" if a.actif else "Inactif")]
    lignes = [champ(*paires[i]) + champ(*paires[i + 1]) for i in range(0, len(paires), 2)]
    t = Table(lignes, colWidths=[largeur * p for p in (0.16, 0.34, 0.16, 0.34)])
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.6, pdf.BLEU),
        ("BACKGROUND", (0, 0), (-1, -1), pdf.BLEU_PALE),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, colors.Color(0.8, 0.84, 0.92)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def _signatures(a: Agent, largeur: float) -> Flowable:
    """Texte d'engagement, puis deux cadres de signature côte à côte (gardés sur la même page)."""
    engagement = Paragraph(
        f"Je soussigné(e) <b>{escape(a.nom_complet)}</b> reconnais avoir reçu le matériel informatique "
        "listé ci-dessus, en bon état de fonctionnement. Je m'engage à l'utiliser dans le cadre de mes "
        "fonctions, à en prendre soin, à ne pas le céder ni le prêter, et à le restituer au service "
        "informatique à sa demande ou à la fin de mes fonctions. Toute panne, perte, vol ou dégradation "
        "doit être signalé sans délai au service informatique.", _ENGAGEMENT)

    def cadre(qui: str) -> list[Paragraph]:
        return [Paragraph(f"<b>{escape(qui)}</b>", _SIGNATURE),
                Paragraph("Nom : ......................................................", _SIGNATURE),
                Paragraph("Date : ......... / ......... / ...............", _SIGNATURE),
                Paragraph("Signature :", _SIGNATURE)]

    # Deux cadres séparés par une colonne vide de 6 mm
    cadres = Table([[cadre("L'agent"), "", cadre("Le service informatique")]],
                   colWidths=[largeur / 2 - 3 * mm, 6 * mm, largeur / 2 - 3 * mm], rowHeights=[38 * mm])
    cadres.setStyle(TableStyle([
        ("BOX", (0, 0), (0, 0), 0.6, pdf.GRIS),
        ("BOX", (2, 0), (2, 0), 0.6, pdf.GRIS),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
    ]))
    return KeepTogether([pdf.titre_section("Engagement"), engagement, Spacer(1, 4 * mm), cadres])


def _fiche(db: Session, a: Agent, largeur: float) -> list[Flowable]:
    affectations = list(db.scalars(
        select(Affectation).where(Affectation.agent_id == a.id).order_by(Affectation.date_debut.desc())))
    en_cours = [x for x in affectations if x.date_fin is None]
    terminees = [x for x in affectations if x.date_fin is not None]
    maintenant = utcnow()

    def nature(x: Affectation) -> str:
        if x.type != "pret":
            return "Affectation"
        return f"Prêt · retour {pdf.date_fr(x.date_retour_prevue)[:10]}" if x.date_retour_prevue else "Prêt"

    elements: list[Flowable] = [
        Paragraph(escape(a.nom_complet), pdf.TITRE),
        Paragraph(escape(" · ".join([TITRE, *(v for v in (a.fonction, a.service) if v)])), pdf.SOUS_TITRE),
        _identite(a, largeur),
        pdf.titre_section(f"Matériel détenu ({len(en_cours)})"),
        pdf.tableau(
            ["N°", "Identifiant", "Désignation", "Type", "N° de série", "Nature", "Depuis le", "État"],
            [[str(n), x.equipement.identifiant, svc_equipements.designation(x.equipement),
              x.equipement.type.nom, x.equipement.numero_serie or "", nature(x),
              pdf.date_fr(x.date_debut)[:10], LIBELLES_ETAT.get(x.equipement.etat, x.equipement.etat)]
             for n, x in enumerate(en_cours, 1)],
            [largeur * p for p in (0.05, 0.15, 0.19, 0.12, 0.14, 0.13, 0.12, 0.1)],
            alerte=[bool(x.type == "pret" and x.date_retour_prevue and x.date_retour_prevue < maintenant)
                    for x in en_cours],
            vide="Aucun matériel détenu à ce jour.",
        ),
    ]
    if terminees:
        elements += [
            pdf.titre_section(f"Matériel restitué ({len(terminees)})"),
            pdf.tableau(
                ["Identifiant", "Désignation", "Nature", "Du", "Au", "Clôturé par"],
                [[x.equipement.identifiant, svc_equipements.designation(x.equipement),
                  "Prêt" if x.type == "pret" else "Affectation", pdf.date_fr(x.date_debut)[:10],
                  pdf.date_fr(x.date_fin)[:10], x.cloture_par or ""] for x in terminees],
                [largeur * p for p in (0.16, 0.26, 0.13, 0.12, 0.12, 0.21)],
            ),
        ]
    elements.append(_signatures(a, largeur))
    return elements


def fiche(db: Session, agent_id: int, *, auteur: str | None = None) -> bytes:
    a = svc_agents.get(db, agent_id)
    r = pdf.Rapport(TITRE, SECTEUR, auteur=auteur)
    r.elements = []  # le nom de l'agent sert de titre (le titre du document est dans l'en-tête)
    r.ajouter(*_fiche(db, a, r.largeur_utile))
    return r.octets()


def fiches(db: Session, *, service: str | None = None, tous: bool = False, auteur: str | None = None) -> bytes:
    """Une fiche par agent, chacune sur sa propre page.

    Par défaut : les agents qui détiennent du matériel. `tous` : aussi les agents actifs sans matériel.
    """
    requete = select(Agent).order_by(Agent.nom_complet, Agent.id)
    if service:
        requete = requete.where(func.lower(Agent.service) == service.strip().lower())
    if tous:
        requete = requete.where(Agent.actif.is_(True))
    else:
        detenteurs = select(Affectation.agent_id).where(Affectation.date_fin.is_(None),
                                                       Affectation.agent_id.is_not(None))
        requete = requete.where(Agent.id.in_(detenteurs))
    agents = list(db.scalars(requete))
    precision = f" · service : {service}" if service else ""
    r = pdf.Rapport(TITRE, SECTEUR, auteur=auteur)
    r.elements = []  # pas de page de garde : chaque fiche commence par le nom de l'agent
    if not agents:
        r.ajouter(Paragraph(escape(TITRE), pdf.TITRE),
                  Paragraph(escape(("Aucun agent actif" if tous else "Aucun agent ne détient de matériel")
                                   + precision + "."), pdf.VIDE))
    for n, a in enumerate(agents):
        if n:
            r.ajouter(PageBreak())
        r.ajouter(*_fiche(db, a, r.largeur_utile))
    return r.octets()
