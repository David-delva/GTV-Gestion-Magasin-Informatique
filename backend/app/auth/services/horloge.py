"""Contrôle de cohérence de l'horloge du poste (les journaux reposent sur l'heure Windows)."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.auth.services import parametres
from app.bases import utcnow

logger = logging.getLogger("gtvgestion")

RECUL_TOLERE = timedelta(minutes=10)
AVANCE_TOLEREE = timedelta(days=365)
PAS_MISE_A_JOUR = timedelta(minutes=1)


def _lire_date(valeur: object) -> datetime | None:
    if not isinstance(valeur, str):
        return None
    try:
        return datetime.fromisoformat(valeur)
    except ValueError:
        return None


def verifier(db: Session, maintenant: datetime | None = None) -> dict[str, str] | None:
    """Compare l'heure du poste à la dernière heure vue. Renvoie l'alerte en cours, s'il y en a une."""
    from app.auth.services.journal import journaliser

    maintenant = maintenant or utcnow()
    derniere = _lire_date(parametres.lire(db, "derniere_heure_vue"))
    alerte = parametres.lire(db, "horloge_alerte")
    if derniere is None:
        parametres.ecrire(db, "derniere_heure_vue", maintenant.isoformat())
        db.commit()
        return alerte if isinstance(alerte, dict) else None
    ecart = maintenant - derniere
    if ecart < -RECUL_TOLERE or ecart > AVANCE_TOLEREE:
        sens = "recul" if ecart < timedelta(0) else "avance"
        nouvelle = {
            "date": maintenant.isoformat(),
            "derniere_heure_vue": derniere.isoformat(),
            "sens": sens,
            "ecart": str(abs(ecart)).split(".")[0],
        }
        logger.warning("Horloge incohérente : %s de %s.", sens, nouvelle["ecart"])
        journaliser(db, None, "HORLOGE_INCOHERENTE", "poste", None, nouvelle, nom="Système")
        parametres.ecrire(db, "horloge_alerte", nouvelle)
        parametres.ecrire(db, "derniere_heure_vue", maintenant.isoformat())
        db.commit()
        return nouvelle
    if ecart >= PAS_MISE_A_JOUR:
        parametres.ecrire(db, "derniere_heure_vue", maintenant.isoformat())
        db.commit()
    return alerte if isinstance(alerte, dict) else None


def acquitter(db: Session) -> None:
    parametres.ecrire(db, "horloge_alerte", None)
    db.commit()
