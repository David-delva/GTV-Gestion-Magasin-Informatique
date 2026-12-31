"""Journal d'activité du secteur RH (base RH)."""
from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.core import journal as commun
from app.core.commun import debut_jour_utc, fin_jour_utc, paginer
from app.core.journal import Operateur
from app.rh.models import Journal
from app.rh.schemas import JournalOut

LIBELLES_ACTIONS: dict[str, str] = {
    "AGENT_CREE": "Dossier agent créé",
    "AGENT_MODIFIE": "Dossier agent modifié",
    "AGENT_SORTI": "Sortie des effectifs",
    "AGENT_REINTEGRE": "Agent réintégré",
    "CONTRAT_CREE": "Contrat ajouté",
    "CONTRAT_MODIFIE": "Contrat modifié",
    "CONTRAT_RENOUVELE": "Contrat renouvelé",
    "DOCUMENT_AJOUTE": "Document ajouté",
    "DOCUMENT_MODIFIE": "Document modifié",
    "DOCUMENT_CONSULTE": "Document consulté ou téléchargé",
    "PHOTO_AJOUTEE": "Photo ajoutée ou remplacée",
    "PHOTO_SUPPRIMEE": "Photo supprimée",
    "DIRIGEANT_AJOUTE": "Historique de la direction : ajout",
    "DIRIGEANT_MODIFIE": "Historique de la direction : modification",
    "PORTRAIT_AJOUTE": "Portrait de dirigeant ajouté ou remplacé",
    "PORTRAIT_SUPPRIME": "Portrait de dirigeant supprimé",
    "SERVICE_CREE": "Service créé",
    "SERVICE_MODIFIE": "Service modifié",
    "POSTE_CREE": "Poste créé",
    "POSTE_MODIFIE": "Poste modifié",
    "REGLAGES_MODIFIES": "Réglages RH modifiés",
    "CORBEILLE_AJOUT": "Mis à la corbeille",
    "CORBEILLE_RESTAURATION": "Restauré depuis la corbeille",
    "SUPPRESSION_DEFINITIVE": "Suppression définitive",
    "COMPTE_RH_CREE": "Compte RH créé",
    "COMPTE_RH_MODIFIE": "Compte RH modifié",
    "COMPTE_RH_MDP": "Mot de passe provisoire attribué",
    "COMPTE_RH_LIE": "Compte relié à un agent",
    "COMPTE_RH_DELIE": "Compte détaché d'un agent",
    "EXPORT": "Export de la liste du personnel",
    "EXPORT_ARCHIVE": "Export complet (archive ZIP)",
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
        id=j.id, date=j.date, utilisateur_id=j.utilisateur_id, utilisateur_nom=j.utilisateur_nom,
        action=j.action, libelle=LIBELLES_ACTIONS.get(j.action, j.action), entite=j.entite,
        entite_id=j.entite_id, details=commun.lire_details(j.details),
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
