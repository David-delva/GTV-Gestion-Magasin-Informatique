"""Journal d'activité du secteur Informatique (base Informatique)."""
from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.core import journal as commun
from app.core.commun import debut_jour_utc, fin_jour_utc, paginer
from app.core.journal import Operateur
from app.informatique.models import Journal
from app.informatique.schemas import JournalOut

LIBELLES_ACTIONS: dict[str, str] = {
    "EQUIPEMENT_CREE": "Équipement créé",
    "EQUIPEMENT_MODIFIE": "Équipement modifié",
    "EQUIPEMENT_MASSE": "Modification groupée d'équipements",
    "EQUIPEMENT_SUPPRIME": "Équipement supprimé",
    "TYPE_CREE": "Type d'équipement créé",
    "TYPE_MODIFIE": "Type d'équipement modifié",
    "AGENT_CREE": "Agent créé",
    "AGENT_MODIFIE": "Agent modifié",
    "PHOTO_AJOUTEE": "Photo d'agent ajoutée ou remplacée",
    "PHOTO_SUPPRIMEE": "Photo d'agent supprimée",
    "AFFECTATION": "Équipement affecté",
    "TRANSFERT": "Équipement transféré",
    "PRET": "Prêt temporaire",
    "RETOUR": "Retour d'équipement",
    "MISE_EN_RESERVE": "Mise en réserve",
    "REFORME": "Équipement réformé",
    "INTERVENTION_CREEE": "Demande d'intervention",
    "INTERVENTION_MODIFIEE": "Intervention mise à jour",
    "INTERVENTION_CLOTUREE": "Intervention clôturée",
    "INTERVENTION_ANNULEE": "Intervention annulée",
    "LOGICIEL_CREE": "Logiciel ajouté",
    "LOGICIEL_MODIFIE": "Logiciel modifié",
    "LOGICIEL_INSTALLE": "Logiciel installé sur un équipement",
    "LOGICIEL_DESINSTALLE": "Logiciel retiré d'un équipement",
    "PIECE_JOINTE_AJOUTEE": "Pièce jointe ajoutée",
    "PIECE_JOINTE_SUPPRIMEE": "Pièce jointe supprimée",
    "INVENTAIRE_DEBUT": "Inventaire démarré",
    "INVENTAIRE_CLOTURE": "Inventaire clôturé",
    "INVENTAIRE_ANNULATION": "Pointage d'inventaire annulé",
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
