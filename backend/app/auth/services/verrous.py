"""Verrouillage temporaire après plusieurs échecs de connexion (compteur persistant en base Auth)."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.auth.models import VerrouConnexion
from app.auth.services import parametres
from app.bases import utcnow


def _cle(identifiant: str) -> str:
    return identifiant.strip().lower()[:150]


def secondes_restantes(db: Session, identifiant: str) -> int:
    verrou = db.get(VerrouConnexion, _cle(identifiant))
    if verrou is None or verrou.bloque_jusqu is None:
        return 0
    reste = (verrou.bloque_jusqu - utcnow()).total_seconds()
    return max(0, int(reste + 0.999))


def enregistrer_echec(db: Session, identifiant: str) -> bool:
    """Ajoute un échec (sans valider) ; renvoie True si l'identifiant vient d'être bloqué."""
    cle = _cle(identifiant)
    maintenant = utcnow()
    seuil = parametres.entier(db, "verrou_echecs")
    fenetre = timedelta(minutes=parametres.entier(db, "verrou_fenetre_minutes"))
    duree = timedelta(minutes=parametres.entier(db, "verrou_duree_minutes"))
    verrou = db.get(VerrouConnexion, cle)
    if verrou is None:
        verrou = VerrouConnexion(identifiant=cle, echecs=0)
        db.add(verrou)
    if verrou.premier_echec is None or maintenant - verrou.premier_echec > fenetre:
        verrou.premier_echec = maintenant
        verrou.echecs = 0
    verrou.echecs += 1
    if verrou.echecs >= seuil:
        verrou.bloque_jusqu = maintenant + duree
        verrou.echecs = 0
        verrou.premier_echec = None
        return True
    return False


def reinitialiser(db: Session, identifiant: str) -> None:
    verrou = db.get(VerrouConnexion, _cle(identifiant))
    if verrou is not None:
        db.delete(verrou)


def duree_blocage_minutes(db: Session) -> int:
    return parametres.entier(db, "verrou_duree_minutes")


def message_blocage(secondes: int) -> str:
    minutes = max(1, (secondes + 59) // 60)
    return (
        "Trop de tentatives échouées. "
        f"Réessayez dans {minutes} minute{'s' if minutes > 1 else ''}."
    )
