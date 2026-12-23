"""Contenu de l'archive « Tout exporter » du Magasin : chaque liste en Excel et en PDF, rapports, inventaires."""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.core.archive import Fichier
from app.magasin.services import exports as svc_xlsx
from app.magasin.services import inventaires as svc_inventaires
from app.magasin.services import listes_pdf
from app.magasin.services import rapports_pdf


def fichiers(db: Session, date_debut: date | None = None, date_fin: date | None = None, *,
             auteur: str | None = None, dossier: str = "") -> list[Fichier]:
    """Fichiers de l'archive ; `dossier` préfixe les chemins (archive générale des deux secteurs)."""
    sortie: list[Fichier] = [
        ("etat_du_stock.pdf", rapports_pdf.etat_stock(db, auteur=auteur)),
        ("rapport_activite.pdf", rapports_pdf.rapport_periode(db, date_debut, date_fin, auteur=auteur)),
        ("rapport_activite.xlsx", svc_xlsx.xlsx_rapport(db, date_debut, date_fin)),
        ("materiel.pdf", listes_pdf.materiels(db, auteur=auteur)),
        ("materiel.xlsx", svc_xlsx.xlsx_materiels(db)),
        ("mouvements.pdf", listes_pdf.mouvements(db, auteur=auteur)),
        ("mouvements.xlsx", svc_xlsx.xlsx_mouvements(db)),
        ("reservations.pdf", listes_pdf.reservations(db, auteur=auteur)),
        ("reservations.xlsx", svc_xlsx.xlsx_reservations(db)),
    ]
    for inv in svc_inventaires.lister(db):
        ref = inv.reference_session
        sortie.append((f"inventaires/inventaire_{ref}.pdf", listes_pdf.inventaire(db, ref, auteur=auteur)))
        sortie.append((f"inventaires/inventaire_{ref}.xlsx", svc_xlsx.xlsx_inventaire(db, ref)))
    return [(f"{dossier}{nom}", octets) for nom, octets in sortie]
