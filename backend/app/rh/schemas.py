"""Schémas Pydantic du secteur RH."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.auth.schemas import (  # noqa: F401  (mêmes règles que les comptes créés par le Super Admin)
    MotDePasseProvisoireIn,
    _email,
    _politique,
)
from app.core.schemas import Page, SaisieTexte  # noqa: F401  (Page réexporté)

StatutAgent = Literal["fonctionnaire", "contractuel", "pigiste", "stagiaire", "a_preciser"]
TypeContrat = Literal["cdi", "cdd", "stage", "pige", "detachement", "autre"]
CategorieDocument = Literal["cv", "identite", "contrat", "diplome", "arrete", "attestation", "cnss", "cnamgs",
                            "justificatif", "autre"]
EtatContrat = Literal["a_venir", "en_cours", "echeance", "expire", "renouvele"]
EtatDocument = Literal["sans_echeance", "valide", "echeance", "expire"]
Echeance = Literal["expire", "30", "60", "90"]
RoleRhGerable = Literal["gestionnaire_rh", "chef_service"]
TypeCorbeille = Literal["agent", "contrat", "document", "dirigeant"]
Epoque = Literal["gabon_television", "rtg"]


# ---------- Services et postes ----------
class ServiceIn(SaisieTexte):
    nom: str = Field(min_length=1, max_length=100)
    chef_agent_id: int | None = None
    actif: bool = True


class ServiceUpdate(SaisieTexte):
    nom: str | None = Field(default=None, min_length=1, max_length=100)
    chef_agent_id: int | None = None
    actif: bool | None = None


class ServiceOut(BaseModel):
    id: int
    nom: str
    chef_agent_id: int | None
    chef_nom: str | None
    actif: bool
    nb_agents: int


class PosteIn(SaisieTexte):
    nom: str = Field(min_length=1, max_length=100)
    actif: bool = True


class PosteUpdate(SaisieTexte):
    nom: str | None = Field(default=None, min_length=1, max_length=100)
    actif: bool | None = None


class PosteOut(BaseModel):
    id: int
    nom: str
    actif: bool
    nb_agents: int


# ---------- Agents ----------
class _Fiche(SaisieTexte):
    matricule: str | None = Field(default=None, max_length=50)
    poste_id: int | None = None
    service_id: int | None = None
    date_naissance: date | None = None
    date_embauche: date | None = None
    telephone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=150)
    adresse: str | None = Field(default=None, max_length=200)
    numero_cnss: str | None = Field(default=None, max_length=40)
    numero_cnamgs: str | None = Field(default=None, max_length=40)

    @field_validator("date_naissance")
    @classmethod
    def _naissance(cls, v: date | None) -> date | None:
        if v is not None and not date(1900, 1, 1) <= v <= date.today():
            raise ValueError("Date de naissance invalide.")
        return v


class AgentRhIn(_Fiche):
    nom_complet: str = Field(min_length=1, max_length=150)
    statut: StatutAgent


class AgentRhUpdate(_Fiche):
    nom_complet: str | None = Field(default=None, min_length=1, max_length=150)
    statut: StatutAgent | None = None


class SortieAgentIn(SaisieTexte):
    date_sortie: date
    motif: str = Field(min_length=1, max_length=200)


class AgentRhResume(BaseModel):
    """Ligne de liste : ni date de naissance, ni numéros CNSS et CNAMGS."""

    id: int
    matricule: str | None
    nom_complet: str
    statut: StatutAgent
    poste_id: int | None
    poste_nom: str | None
    service_id: int | None
    service_nom: str | None
    telephone: str | None
    email: str | None
    actif: bool
    date_embauche: date | None
    # Nom du fichier de la photo (change à chaque remplacement) ; image : GET /agents/{id}/photo
    photo: str | None


class AgentRhOut(AgentRhResume):
    date_naissance: date | None
    adresse: str | None
    numero_cnss: str | None
    numero_cnamgs: str | None
    date_sortie: date | None
    motif_sortie: str | None
    date_retraite: date | None
    nb_contrats: int
    nb_documents: int


class EvenementOut(BaseModel):
    id: int
    date: datetime
    type: str
    avant: str | None
    apres: str | None
    auteur: str | None


# ---------- Contrats ----------
class ContratIn(SaisieTexte):
    type: TypeContrat
    date_debut: date
    date_fin: date | None = None
    reference: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _periode(self) -> ContratIn:
        if self.date_fin is not None and self.date_fin < self.date_debut:
            raise ValueError("La date de fin doit suivre la date de début.")
        return self


class ContratOut(BaseModel):
    id: int
    agent_id: int
    agent_nom: str
    matricule: str | None
    service_nom: str | None
    type: TypeContrat
    reference: str | None
    date_debut: date
    date_fin: date | None
    note: str | None
    etat: EtatContrat
    jours_restants: int | None
    remplace_id: int | None


# ---------- Documents ----------
class DocumentUpdate(SaisieTexte):
    titre: str | None = Field(default=None, min_length=1, max_length=150)
    categorie: CategorieDocument | None = None
    date_expiration: date | None = None


class DocumentOut(BaseModel):
    id: int
    agent_id: int
    agent_nom: str
    categorie: CategorieDocument
    titre: str
    nom_original: str
    type_mime: str
    taille: int
    date_expiration: date | None
    etat: EtatDocument
    jours_restants: int | None
    ajoute_le: datetime
    ajoute_par: str | None


# ---------- Historique de la direction ----------
class DirigeantIn(SaisieTexte):
    nom: str = Field(min_length=1, max_length=150)
    fonction: str = Field(min_length=1, max_length=150)
    epoque: Epoque
    periode: str = Field(min_length=1, max_length=100)
    annee_debut: int | None = Field(default=None, ge=1900, le=2100)
    note: str | None = Field(default=None, max_length=500)
    en_fonction: bool = False
    a_confirmer: bool = False
    agent_id: int | None = None


class DirigeantOut(BaseModel):
    id: int
    nom: str
    fonction: str
    epoque: Epoque
    periode: str
    annee_debut: int | None
    note: str | None
    en_fonction: bool
    a_confirmer: bool
    agent_id: int | None
    # Vide si aucune fiche n'est reliée, ou si elle est à la corbeille
    agent_nom: str | None
    agent_photo: str | None
    # Portrait propre ; image : GET /direction/{id}/portrait
    photo: str | None


# ---------- Réglages ----------
class ReglagesRh(BaseModel):
    age_retraite: int = Field(ge=40, le=80)


# ---------- Corbeille ----------
class ElementCorbeille(BaseModel):
    type: TypeCorbeille
    id: int
    libelle: str
    detail: str | None
    supprime_le: datetime
    supprime_par: str | None


class ConfirmationRhIn(BaseModel):
    confirmation: str = Field(max_length=20)


# ---------- Comptes RH ----------
class CompteRhIn(BaseModel):
    nom_complet: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=150)
    mot_de_passe: str
    role: RoleRhGerable
    agent_id: int | None = None

    @field_validator("email")
    @classmethod
    def _mail(cls, v: str) -> str:
        return _email(v)

    @field_validator("mot_de_passe")
    @classmethod
    def _mdp(cls, v: str) -> str:
        return _politique(v)


class CompteRhUpdate(SaisieTexte):
    nom_complet: str | None = Field(default=None, min_length=1, max_length=150)
    role: RoleRhGerable | None = None
    actif: bool | None = None


class LienAgentIn(BaseModel):
    agent_id: int | None


class CompteRhOut(BaseModel):
    id: int
    email: str
    nom_complet: str
    actif: bool
    role: str | None
    super_admin: bool
    # Compte réservé à la RH : l'administrateur RH peut le modifier et réinitialiser son mot de passe
    gerable: bool
    agent_id: int | None
    agent_nom: str | None
    services: list[str]
    derniere_connexion: datetime | None


# ---------- Tableau de bord ----------
class Repartition(BaseModel):
    libelle: str
    nombre: int


class RetraiteOut(BaseModel):
    id: int
    nom_complet: str
    matricule: str | None
    service_nom: str | None
    date_retraite: date
    jours_restants: int


class MembreEquipe(BaseModel):
    id: int
    nom_complet: str
    poste_nom: str | None
    statut: StatutAgent
    telephone: str | None
    service_nom: str | None


class TableauBordRh(BaseModel):
    # « tout » : vue RH ; « service » : vue d'un chef de service, limitée à son équipe
    perimetre: Literal["tout", "service"]
    services: list[str]
    effectif: int
    par_statut: list[Repartition]
    par_service: list[Repartition]
    nb_contrats_expires: int
    nb_contrats_echeance: int
    contrats: list[ContratOut]
    nb_documents_echeance: int
    documents: list[DocumentOut]
    nb_retraites: int
    retraites: list[RetraiteOut]
    equipe: list[MembreEquipe]


# ---------- Journal ----------
class ActionJournal(BaseModel):
    code: str
    libelle: str


class JournalOut(BaseModel):
    id: int
    date: datetime
    utilisateur_id: int | None
    utilisateur_nom: str | None
    action: str
    libelle: str
    entite: str | None
    entite_id: str | None
    details: dict[str, Any] | None
