"""Sessions côté serveur : jeton opaque, durée maximale, expiration après inactivité, révocation."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth.models import Compte, SessionCompte
from app.auth.services import parametres
from app.bases import utcnow
from app.config import get_settings
from app.core.security import empreinte_jeton, nouveau_jeton


@dataclass(frozen=True)
class SessionValide:
    session_id: int
    compte: Compte


class SessionInvalide(Exception):
    def __init__(self, message: str, expiree: bool = False) -> None:
        super().__init__(message)
        self.message = message
        self.expiree = expiree


def ouvrir(db: Session, compte: Compte) -> str:
    """Crée une session (sans valider) et renvoie le jeton à remettre au client."""
    jeton = nouveau_jeton()
    maintenant = utcnow()
    db.add(SessionCompte(
        jeton_hash=empreinte_jeton(jeton),
        compte_id=compte.id,
        cree_le=maintenant,
        derniere_activite=maintenant,
        expire_le=maintenant + timedelta(minutes=get_settings().session_duree_max_minutes),
    ))
    return jeton


def valider(db: Session, jeton: str) -> SessionValide:
    session = db.scalar(select(SessionCompte).where(SessionCompte.jeton_hash == empreinte_jeton(jeton)))
    if session is None or session.revoquee:
        raise SessionInvalide("Session invalide ou expirée. Veuillez vous reconnecter.")
    maintenant = utcnow()
    inactivite = timedelta(minutes=parametres.entier(db, "inactivite_minutes"))
    if maintenant >= session.expire_le:
        session.revoquee = True
        db.commit()
        raise SessionInvalide("Session expirée. Veuillez vous reconnecter.", expiree=True)
    if maintenant - session.derniere_activite > inactivite:
        session.revoquee = True
        from app.auth.services.journal import journaliser

        compte = db.get(Compte, session.compte_id)
        journaliser(db, compte, "SESSION_EXPIREE", "compte", session.compte_id)
        db.commit()
        raise SessionInvalide("Session fermée après une période d'inactivité. Veuillez vous reconnecter.",
                              expiree=True)
    compte = db.get(Compte, session.compte_id)
    if compte is None or not compte.actif:
        session.revoquee = True
        db.commit()
        raise SessionInvalide("Session invalide ou expirée. Veuillez vous reconnecter.")
    # derniere_activite n'est pas rafraîchie ici : une requête de fond (sondage, notifications) ne
    # doit pas compter comme de l'activité, sinon le délai d'inactivité ne s'applique jamais à une
    # fenêtre restée ouverte. Seul POST /auth/activite (souris, clavier) la prolonge.
    return SessionValide(session_id=session.id, compte=compte)


def signaler_activite(db: Session, session_id: int) -> None:
    session = db.get(SessionCompte, session_id)
    if session is not None and not session.revoquee:
        session.derniere_activite = utcnow()
        db.commit()


def fermer(db: Session, session_id: int) -> None:
    db.execute(update(SessionCompte).where(SessionCompte.id == session_id).values(revoquee=True))


def revoquer_compte(db: Session, compte_id: int, sauf_session: int | None = None) -> None:
    """Révoque toutes les sessions d'un compte (sans valider)."""
    requete = update(SessionCompte).where(SessionCompte.compte_id == compte_id, SessionCompte.revoquee.is_(False))
    if sauf_session is not None:
        requete = requete.where(SessionCompte.id != sauf_session)
    db.execute(requete.values(revoquee=True))


def revoquer_tout(db: Session) -> None:
    db.execute(update(SessionCompte).where(SessionCompte.revoquee.is_(False)).values(revoquee=True))


def purger(db: Session) -> None:
    """Supprime les sessions terminées depuis plus de 7 jours."""
    limite = utcnow() - timedelta(days=7)
    for s in db.scalars(select(SessionCompte).where(SessionCompte.expire_le < limite)):
        db.delete(s)
