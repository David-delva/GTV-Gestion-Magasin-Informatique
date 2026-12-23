"""Contenu de l'archive « Tout exporter » de l'Informatique : chaque liste en Excel et en PDF, rapports,
fiches individuelles d'affectation des agents qui détiennent du matériel."""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.core.archive import Fichier
from app.informatique.services import exports as svc_xlsx
from app.informatique.services import fiches_agents
from app.informatique.services import listes_pdf
from app.informatique.services import rapports_pdf


def fichiers(db: Session, seuil_renouvellement_ans: int, date_debut: date | None = None,
             date_fin: date | None = None, *, auteur: str | None = None, dossier: str = "") -> list[Fichier]:
    """Fichiers de l'archive ; `dossier` préfixe les chemins (archive générale des deux secteurs)."""
    sortie: list[Fichier] = [
        ("etat_du_parc.pdf", rapports_pdf.etat_parc(db, seuil_renouvellement_ans, auteur=auteur)),
        ("rapport_activite.pdf", rapports_pdf.rapport_periode(db, date_debut, date_fin, auteur=auteur)),
        ("parc_informatique.pdf", listes_pdf.equipements(db, auteur=auteur)),
        ("parc_informatique.xlsx", svc_xlsx.xlsx_equipements(db)),
        ("affectations.pdf", listes_pdf.affectations(db, auteur=auteur)),
        ("affectations.xlsx", svc_xlsx.xlsx_affectations(db)),
        ("fiches_affectation_agents.pdf", fiches_agents.fiches(db, auteur=auteur)),
        ("interventions.pdf", listes_pdf.interventions(db, auteur=auteur)),
        ("interventions.xlsx", svc_xlsx.xlsx_interventions(db)),
        ("logiciels.pdf", listes_pdf.logiciels(db, auteur=auteur)),
        ("logiciels.xlsx", svc_xlsx.xlsx_logiciels(db)),
    ]
    return [(f"{dossier}{nom}", octets) for nom, octets in sortie]
