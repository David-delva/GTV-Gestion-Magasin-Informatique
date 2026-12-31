"""Journal d'activité du Magasin (base Magasin)."""
from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.core import journal as commun
from app.core.commun import debut_jour_utc, fin_jour_utc, paginer
from app.core.journal import Operateur, differences  # noqa: F401  (réexporté pour les services)
from app.magasin.models import Journal
from app.magasin.schemas import JournalOut

LIBELLES_ACTIONS: dict[str, str] = {
    "MATERIEL_CREE": "Matériel créé",
    "MATERIEL_MODIFIE": "Matériel modifié",
    "MATERIEL_SUPPRIME": "Matériel supprimé",
    "CODE_BARRE_GENERE": "Code-barre généré",
    "PHOTO_AJOUTEE": "Photo ajoutée",
    "PHOTO_SUPPRIMEE": "Photo supprimée",
    "CATEGORIE_CREEE": "Catégorie créée",
    "CATEGORIE_MODIFIEE": "Catégorie modifiée",
    "CATEGORIE_SUPPRIMEE": "Catégorie supprimée",
    "SORTIE": "Sortie de matériel",
    "RETOUR": "Retour de matériel",
    "RESERVATION_CREEE": "Réservation créée",
    "RESERVATION_MODIFIEE": "Réservation modifiée",
    "RESERVATION_ANNULEE": "Réservation annulée",
    "RESERVATION_HONOREE": "Réservation honorée (sortie)",
    "MATERIEL_MASSE": "Modification groupée de matériel",
    "EMPRUNTEUR_CREE": "Emprunteur créé",
    "EMPRUNTEUR_MODIFIE": "Emprunteur modifié",
    "INVENTAIRE_DEBUT": "Inventaire démarré",
    "INVENTAIRE_CLOTURE": "Inventaire clôturé",
    "INVENTAIRE_ANNULATION": "Pointage d'inventaire annulé",
    "IMPORT_GTVSTOCK": "Import GTV Stock 1.1.0",
    "EXPORT_ARCHIVE": "Export complet (archive ZIP)",
    "EXPORT": "Export",
}


def journaliser(
    db: Session,
    operateur: Operateur | None,
    action: str,
    entite: str | None = None,
    entite_id: int | str | None = None,
    details: dict[str, Any] | None = None,
    *,
    nom: str | None = None,
) -> None:
    commun.ecrire(db, Journal, operateur, action, entite, entite_id, details, nom=nom)


def vers_out(j: Journal) -> JournalOut:
    return JournalOut(
        id=j.id,
        date=j.date,
        utilisateur_id=j.utilisateur_id,
        utilisateur_nom=j.utilisateur_nom,
        action=j.action,
        libelle=LIBELLES_ACTIONS.get(j.action, j.action),
        entite=j.entite,
        entite_id=j.entite_id,
        details=commun.lire_details(j.details),
    )


def lister(
    db: Session,
    *,
    date_debut: date | None = None,
    date_fin: date | None = None,
    utilisateur_id: int | None = None,
    action: str | None = None,
    entite: str | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[JournalOut], int, int, int]:
    commun.verifier_periode(date_debut, date_fin)
    requete = commun.requete(
        Journal,
        debut=debut_jour_utc(date_debut) if date_debut else None,
        fin=fin_jour_utc(date_fin) if date_fin else None,
        utilisateur_id=utilisateur_id, action=action, entite=entite, q=q,
    )
    items, total, page, page_size = paginer(db, requete, page, page_size)
    return [vers_out(j) for j in items], total, page, page_size
