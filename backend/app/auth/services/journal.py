"""Journal de sécurité (base Auth)."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.auth.models import JournalSecurite
from app.core import journal as commun
from app.core.journal import Operateur

LIBELLES: dict[str, str] = {
    "INSTALLATION": "Installation (Super Admin créé)",
    "CONNEXION": "Connexion",
    "DECONNEXION": "Déconnexion",
    "CONNEXION_ECHEC": "Échec de connexion",
    "COMPTE_BLOQUE": "Compte bloqué temporairement",
    "SESSION_EXPIREE": "Session expirée (inactivité)",
    "MDP_CHANGE": "Mot de passe changé",
    "MDP_CHANGE_ECHEC": "Échec de changement de mot de passe",
    "MDP_REINITIALISE": "Mot de passe provisoire attribué",
    "RECUPERATION_ADMIN": "Récupération administrateur",
    "RECUPERATION_ECHEC": "Échec de récupération administrateur",
    "COMPTE_CREE": "Compte créé",
    "COMPTE_MODIFIE": "Compte modifié",
    "COMPTE_DESACTIVE": "Compte désactivé",
    "COMPTE_REACTIVE": "Compte réactivé",
    "DROITS_MODIFIES": "Droits modifiés",
    "PARAMETRES_MODIFIES": "Paramètres modifiés",
    "SAUVEGARDE": "Sauvegarde",
    "SAUVEGARDE_ECHEC": "Échec de sauvegarde",
    "SAUVEGARDE_SUPPRIMEE": "Sauvegarde supprimée",
    "SAUVEGARDE_TELECHARGEE": "Sauvegarde téléchargée",
    "SAUVEGARDE_COPIEE": "Sauvegarde copiée vers la destination externe",
    "COPIE_EXTERNE_ECHEC": "Échec de la copie externe",
    "RESTAURATION": "Restauration",
    "RESTAURATION_ECHEC": "Échec de restauration",
    "RESTAURATION_SECOURS": "Restauration de secours (démarrage)",
    "RESTAURATION_SECOURS_ECHEC": "Échec de la restauration de secours",
    "IMPORT_GTVSTOCK": "Import GTV Stock 1.1.0",
    "IMPORT_GTVSTOCK_ECHEC": "Échec de l'import GTV Stock",
    "HORLOGE_INCOHERENTE": "Horloge du poste incohérente",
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
    commun.ecrire(db, JournalSecurite, operateur, action, entite, entite_id, details, nom=nom)
