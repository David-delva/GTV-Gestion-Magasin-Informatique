"""Schémas de l'authentification, des comptes, des paramètres et des journaux."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.permissions import ROLES_PAR_SECTEUR
from app.core.security import verifier_politique


def _nettoyer(valeur: str | None) -> str | None:
    if valeur is None:
        return None
    valeur = valeur.strip()
    return valeur or None


def _email(valeur: str) -> str:
    v = valeur.strip().lower()
    if "@" not in v or v.startswith("@") or v.endswith("@") or " " in v:
        raise ValueError("Adresse e-mail invalide.")
    return v


def _politique(valeur: str) -> str:
    message = verifier_politique(valeur)
    if message:
        raise ValueError(message)
    return valeur


class RolesSecteurs(BaseModel):
    """Rôle par secteur : null = aucun accès au secteur."""

    magasin: str | None = None
    informatique: str | None = None
    rh: str | None = None

    @model_validator(mode="after")
    def _roles(self) -> RolesSecteurs:
        for secteur in ("magasin", "informatique", "rh"):
            role = getattr(self, secteur)
            if role is not None and role not in ROLES_PAR_SECTEUR[secteur]:
                raise ValueError(f"Rôle « {role} » inconnu pour le secteur {secteur}.")
        return self


# ---------- Connexion ----------
class LoginIn(BaseModel):
    email: str = Field(min_length=1, max_length=150)
    password: str = Field(min_length=1, max_length=200)


class CompteOut(BaseModel):
    id: int
    email: str
    nom_complet: str
    service: str | None
    telephone: str | None
    super_admin: bool
    actif: bool
    doit_changer_mdp: bool
    motif_desactivation: str | None = None
    roles: RolesSecteurs
    cree_le: datetime
    derniere_connexion: datetime | None


class MoiOut(CompteOut):
    permissions: list[str]
    inactivite_minutes: int


class SessionOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: MoiOut


class MonMotDePasseIn(BaseModel):
    ancien_mot_de_passe: str = Field(min_length=1, max_length=200)
    nouveau_mot_de_passe: str

    @field_validator("nouveau_mot_de_passe")
    @classmethod
    def _mdp(cls, v: str) -> str:
        return _politique(v)


# ---------- Installation et récupération ----------
class EtatInstallationOut(BaseModel):
    installe: bool
    gtvstock_detecte: str | None
    magasin_vide: bool
    version: str


class GtvStockDetecteOut(BaseModel):
    """Chemin détecté, réservé au Super Admin une fois l'application installée (voir EtatInstallationOut)."""

    gtvstock_detecte: str | None
    magasin_vide: bool


class InstallationIn(BaseModel):
    nom_complet: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=150)
    password: str

    @field_validator("nom_complet")
    @classmethod
    def _nom(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Le nom complet est obligatoire.")
        return v

    @field_validator("email")
    @classmethod
    def _mail(cls, v: str) -> str:
        return _email(v)

    @field_validator("password")
    @classmethod
    def _mdp(cls, v: str) -> str:
        return _politique(v)


class CodeRecuperationOut(BaseModel):
    code_recuperation: str
    message: str


class RecuperationIn(BaseModel):
    email: str = Field(min_length=3, max_length=150)
    code: str = Field(min_length=4, max_length=40)
    nouveau_mot_de_passe: str

    @field_validator("email")
    @classmethod
    def _mail(cls, v: str) -> str:
        return _email(v)

    @field_validator("nouveau_mot_de_passe")
    @classmethod
    def _mdp(cls, v: str) -> str:
        return _politique(v)


# ---------- Comptes (Super Admin) ----------
class CompteCreate(BaseModel):
    nom_complet: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=150)
    service: str | None = Field(default=None, max_length=100)
    telephone: str | None = Field(default=None, max_length=30)
    password: str
    super_admin: bool = False
    roles: RolesSecteurs = RolesSecteurs()

    @field_validator("nom_complet")
    @classmethod
    def _nom(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Le nom complet est obligatoire.")
        return v

    @field_validator("email")
    @classmethod
    def _mail(cls, v: str) -> str:
        return _email(v)

    @field_validator("service", "telephone")
    @classmethod
    def _opt(cls, v: str | None) -> str | None:
        return _nettoyer(v)

    @field_validator("password")
    @classmethod
    def _mdp(cls, v: str) -> str:
        return _politique(v)


class CompteUpdate(BaseModel):
    nom_complet: str | None = Field(default=None, min_length=1, max_length=150)
    email: str | None = Field(default=None, min_length=3, max_length=150)
    service: str | None = Field(default=None, max_length=100)
    telephone: str | None = Field(default=None, max_length=30)
    super_admin: bool | None = None
    actif: bool | None = None
    roles: RolesSecteurs | None = None

    @field_validator("email")
    @classmethod
    def _mail(cls, v: str | None) -> str | None:
        return None if v is None else _email(v)

    @field_validator("service", "telephone")
    @classmethod
    def _opt(cls, v: str | None) -> str | None:
        return _nettoyer(v)


class MotDePasseProvisoireIn(BaseModel):
    nouveau_mot_de_passe: str

    @field_validator("nouveau_mot_de_passe")
    @classmethod
    def _mdp(cls, v: str) -> str:
        return _politique(v)


class RoleOut(BaseModel):
    code: str
    libelle: str
    permissions: list[str]


class MatriceOut(BaseModel):
    permissions: dict[str, str]
    secteurs: dict[str, list[RoleOut]]


# ---------- Paramètres ----------
class ParametresOut(BaseModel):
    inactivite_minutes: int
    verrou_echecs: int
    verrou_fenetre_minutes: int
    verrou_duree_minutes: int
    sauvegarde_auto: bool
    sauvegarde_intervalle_heures: int
    sauvegarde_retention: int
    destination_externe: str
    seuil_renouvellement_ans: int
    nom_organisation: str


class ParametresIn(BaseModel):
    inactivite_minutes: int | None = Field(default=None, ge=5, le=480)
    verrou_echecs: int | None = Field(default=None, ge=3, le=20)
    verrou_fenetre_minutes: int | None = Field(default=None, ge=1, le=1440)
    verrou_duree_minutes: int | None = Field(default=None, ge=1, le=1440)
    sauvegarde_auto: bool | None = None
    sauvegarde_intervalle_heures: int | None = Field(default=None, ge=1, le=168)
    sauvegarde_retention: int | None = Field(default=None, ge=3, le=365)
    destination_externe: str | None = Field(default=None, max_length=400)
    seuil_renouvellement_ans: int | None = Field(default=None, ge=1, le=20)
    nom_organisation: str | None = Field(default=None, min_length=1, max_length=150)


# ---------- Journaux ----------
Secteur = Literal["securite", "magasin", "informatique", "rh"]


class JournalOut(BaseModel):
    id: int
    secteur: Secteur
    date: datetime
    utilisateur_id: int | None
    utilisateur_nom: str | None
    action: str
    libelle: str
    entite: str | None
    entite_id: str | None
    details: dict[str, Any] | None


class ActionJournal(BaseModel):
    code: str
    libelle: str
    secteur: Secteur
