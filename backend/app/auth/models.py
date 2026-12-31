"""Base Auth : comptes, rôles par secteur, sessions, verrous de connexion, paramètres, journal de sécurité."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.bases import UTCDateTime, utcnow
from app.bases.auth import BaseAuth
from app.core.journal import JournalMixin


class Compte(BaseAuth):
    __tablename__ = "comptes"
    __table_args__ = (Index("ux_comptes_email", "email", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Identifiant de connexion (adresse e-mail), stocké en minuscules
    email: Mapped[str] = mapped_column(String(150), nullable=False)
    nom_complet: Mapped[str] = mapped_column(String(150), nullable=False)
    service: Mapped[str | None] = mapped_column(String(100))
    telephone: Mapped[str | None] = mapped_column(String(30))
    password_hash: Mapped[str] = mapped_column(String(100), nullable=False)
    super_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    actif: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    doit_changer_mdp: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Motif d'une désactivation automatique (ex. mot de passe connu lors de l'import GTV Stock)
    motif_desactivation: Mapped[str | None] = mapped_column(String(200))
    cree_le: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    derniere_connexion: Mapped[datetime | None] = mapped_column(UTCDateTime)

    roles: Mapped[list[RoleCompte]] = relationship(
        back_populates="compte", cascade="all, delete-orphan", lazy="selectin"
    )


class RoleCompte(BaseAuth):
    __tablename__ = "roles_comptes"
    __table_args__ = (
        UniqueConstraint("compte_id", "secteur", name="ux_roles_comptes_secteur"),
        CheckConstraint("secteur IN ('magasin', 'informatique', 'rh')", name="ck_roles_comptes_secteur"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    compte_id: Mapped[int] = mapped_column(ForeignKey("comptes.id", ondelete="CASCADE"), nullable=False)
    secteur: Mapped[str] = mapped_column(String(20), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False)

    compte: Mapped[Compte] = relationship(back_populates="roles")


class SessionCompte(BaseAuth):
    """Session ouverte : seule l'empreinte SHA-256 du jeton est stockée."""

    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jeton_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    compte_id: Mapped[int] = mapped_column(ForeignKey("comptes.id", ondelete="CASCADE"), nullable=False, index=True)
    cree_le: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    derniere_activite: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    expire_le: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    revoquee: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class VerrouConnexion(BaseAuth):
    """Compteur d'échecs persistant (survit au redémarrage) par identifiant."""

    __tablename__ = "verrous_connexion"

    identifiant: Mapped[str] = mapped_column(String(150), primary_key=True)
    echecs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    premier_echec: Mapped[datetime | None] = mapped_column(UTCDateTime)
    bloque_jusqu: Mapped[datetime | None] = mapped_column(UTCDateTime)


class Parametre(BaseAuth):
    __tablename__ = "parametres"

    cle: Mapped[str] = mapped_column(String(60), primary_key=True)
    valeur: Mapped[str] = mapped_column(Text, nullable=False)  # JSON
    modifie_le: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)


class CodeRecuperation(BaseAuth):
    """Code de récupération du Super Admin (haché avec bcrypt, utilisable une fois)."""

    __tablename__ = "recuperation"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    compte_id: Mapped[int] = mapped_column(ForeignKey("comptes.id", ondelete="CASCADE"), nullable=False)
    code_hash: Mapped[str] = mapped_column(String(100), nullable=False)
    cree_le: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    utilise_le: Mapped[datetime | None] = mapped_column(UTCDateTime)


class JournalSecurite(JournalMixin, BaseAuth):
    """Connexions, échecs, blocages, comptes, droits, paramètres, sauvegardes, restaurations, horloge."""

    __tablename__ = "journal"
