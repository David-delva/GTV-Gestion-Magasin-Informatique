"""Dépendances FastAPI : compte connecté (session côté serveur) et contrôle des permissions.

Chaque route protégée déclare `exiger("permission")` : le contrôle est fait côté serveur, quel que soit
ce que l'interface affiche.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.bases.auth import get_db_auth
from app.core.permissions import permissions_de

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CompteCourant:
    """Compte connecté, détaché de la session SQLAlchemy (utilisable dans toutes les bases)."""

    id: int
    email: str
    nom_complet: str
    super_admin: bool
    roles: dict[str, str]
    permissions: frozenset[str]
    doit_changer_mdp: bool
    session_id: int

    def peut(self, permission: str) -> bool:
        return permission in self.permissions


def _non_authentifie(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=message,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_compte_courant(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db_auth),
) -> CompteCourant:
    from app.auth.services import horloge, sessions

    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise _non_authentifie("Authentification requise.")
    try:
        valide = sessions.valider(db, credentials.credentials)
    except sessions.SessionInvalide as exc:
        raise _non_authentifie(exc.message) from None
    horloge.verifier(db)
    compte = valide.compte
    roles = {r.secteur: r.role for r in compte.roles}
    courant = CompteCourant(
        id=compte.id,
        email=compte.email,
        nom_complet=compte.nom_complet,
        super_admin=compte.super_admin,
        roles=roles,
        permissions=permissions_de(compte.super_admin, roles),
        doit_changer_mdp=compte.doit_changer_mdp,
        session_id=valide.session_id,
    )
    # Libère la connexion SQLite tout de suite : une restauration lancée par cette requête doit pouvoir
    # fermer les bases et renommer leurs fichiers (refusé par Windows tant qu'un fichier reste ouvert).
    db.commit()
    return courant


MESSAGE_MDP = "Vous devez d'abord changer votre mot de passe (page Mon compte)."


def exiger(permission: str) -> Callable[..., CompteCourant]:
    """Dépendance : le compte connecté doit avoir la permission, sinon 403."""

    def _verifier(compte: CompteCourant = Depends(get_compte_courant)) -> CompteCourant:
        if compte.doit_changer_mdp:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=MESSAGE_MDP)
        if not compte.peut(permission):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Accès refusé : droits insuffisants.")
        return compte

    _verifier.permission = permission  # type: ignore[attr-defined]  (lu par le test de la matrice des droits)
    return _verifier


def exiger_une_de(*permissions: str) -> Callable[..., CompteCourant]:
    """Dépendance : au moins une des permissions (ex. tableau de bord selon les secteurs)."""

    def _verifier(compte: CompteCourant = Depends(get_compte_courant)) -> CompteCourant:
        if compte.doit_changer_mdp:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=MESSAGE_MDP)
        if not any(compte.peut(p) for p in permissions):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Accès refusé : droits insuffisants.")
        return compte

    _verifier.permission = "|".join(permissions)  # type: ignore[attr-defined]
    return _verifier
