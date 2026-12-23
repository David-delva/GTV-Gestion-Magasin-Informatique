"""Schémas Pydantic du secteur Informatique."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.schemas import Page, nettoyer  # noqa: F401  (Page réexporté)

EtatEquipement = Literal["en_service", "en_stock", "en_pret", "en_maintenance", "reforme"]
TypeIntervention = Literal["panne", "preventive", "installation", "autre"]
Priorite = Literal["basse", "normale", "haute", "urgente"]
StatutIntervention = Literal["ouverte", "en_cours", "en_attente_pieces", "terminee", "annulee"]
StatutModifiable = Literal["ouverte", "en_cours", "en_attente_pieces"]
TypeLicence = Literal["perpetuelle", "abonnement", "oem", "libre", "autre"]
TypeRetour = Literal["retour", "mise_en_reserve"]
ResultatIntervention = Literal["repare", "irreparable"]


class _Texte(BaseModel):
    """Nettoie les champs texte optionnels (espaces, chaîne vide → None)."""

    @model_validator(mode="before")
    @classmethod
    def _nettoyer(cls, valeurs: Any) -> Any:
        if isinstance(valeurs, dict):
            return {k: (nettoyer(v) if isinstance(v, str) else v) for k, v in valeurs.items()}
        return valeurs


# ---------- Types d'équipement ----------
class TypeEquipementIn(_Texte):
    nom: str = Field(min_length=1, max_length=100)
    prefixe: str | None = Field(default=None, max_length=6)
    description: str | None = None
    actif: bool = True


class TypeEquipementUpdate(_Texte):
    nom: str | None = Field(default=None, min_length=1, max_length=100)
    prefixe: str | None = Field(default=None, max_length=6)
    description: str | None = None
    actif: bool | None = None


class TypeEquipementOut(BaseModel):
    id: int
    nom: str
    prefixe: str
    description: str | None
    actif: bool
    nb_equipements: int = 0


# ---------- Agents ----------
class AgentIn(_Texte):
    nom_complet: str = Field(min_length=1, max_length=150)
    matricule: str | None = Field(default=None, max_length=50)
    service: str | None = Field(default=None, max_length=100)
    fonction: str | None = Field(default=None, max_length=100)
    bureau: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=150)
    telephone: str | None = Field(default=None, max_length=30)


class AgentUpdate(_Texte):
    nom_complet: str | None = Field(default=None, min_length=1, max_length=150)
    matricule: str | None = Field(default=None, max_length=50)
    service: str | None = Field(default=None, max_length=100)
    fonction: str | None = Field(default=None, max_length=100)
    bureau: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=150)
    telephone: str | None = Field(default=None, max_length=30)
    actif: bool | None = None


class AgentOut(BaseModel):
    id: int
    nom_complet: str
    matricule: str | None
    service: str | None
    fonction: str | None
    bureau: str | None
    email: str | None
    telephone: str | None
    actif: bool
    nb_equipements: int = 0


# ---------- Équipements ----------
class _ChampsEquipement(_Texte):
    marque: str | None = Field(default=None, max_length=100)
    modele: str | None = Field(default=None, max_length=100)
    numero_serie: str | None = Field(default=None, max_length=100)
    configuration: str | None = Field(default=None, max_length=4000)
    date_acquisition: date | None = None
    fournisseur: str | None = Field(default=None, max_length=150)
    valeur_achat: int | None = Field(default=None, ge=0)
    fin_garantie: date | None = None
    emplacement: str | None = Field(default=None, max_length=150)
    service: str | None = Field(default=None, max_length=100)
    observations: str | None = Field(default=None, max_length=4000)


class EquipementCreate(_ChampsEquipement):
    type_id: int
    identifiant: str | None = Field(default=None, max_length=40)
    code_barre: str | None = Field(default=None, max_length=64)

    @field_validator("identifiant", "code_barre")
    @classmethod
    def _majuscules(cls, v: str | None) -> str | None:
        return v.upper() if v else v


class EquipementUpdate(_ChampsEquipement):
    type_id: int | None = None
    identifiant: str | None = Field(default=None, max_length=40)

    @field_validator("identifiant")
    @classmethod
    def _majuscules(cls, v: str | None) -> str | None:
        return v.upper() if v else v


class EquipementOut(BaseModel):
    id: int
    identifiant: str
    code_barre: str | None
    type_id: int
    type_nom: str
    marque: str | None
    modele: str | None
    designation: str
    numero_serie: str | None
    configuration: str | None
    date_acquisition: date | None
    fournisseur: str | None
    valeur_achat: int | None
    fin_garantie: date | None
    garantie_active: bool | None
    age_annees: float | None
    etat: EtatEquipement
    emplacement: str | None
    service: str | None
    agent_id: int | None
    agent_nom: str | None
    observations: str | None
    cree_le: datetime
    modifie_le: datetime


# ---------- Affectations et mouvements ----------
class AffectationIn(_Texte):
    agent_id: int | None = None
    service: str | None = Field(default=None, max_length=100)
    emplacement: str | None = Field(default=None, max_length=150)
    motif: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _destinataire(self) -> AffectationIn:
        if self.agent_id is None and self.service is None:
            raise ValueError("Indiquez l'agent ou le service destinataire.")
        return self


class PretIn(_Texte):
    agent_id: int
    date_retour_prevue: datetime
    emplacement: str | None = Field(default=None, max_length=150)
    motif: str | None = Field(default=None, max_length=1000)


class RetourIn(_Texte):
    type: TypeRetour = "retour"
    emplacement: str | None = Field(default=None, max_length=150)
    motif: str | None = Field(default=None, max_length=1000)


class ReformeIn(_Texte):
    motif: str = Field(min_length=3, max_length=1000)


class AffectationOut(BaseModel):
    id: int
    type: Literal["affectation", "pret"]
    equipement_id: int
    equipement_identifiant: str
    equipement_designation: str
    agent_id: int | None
    agent_nom: str | None
    service: str | None
    emplacement: str | None
    date_debut: datetime
    date_retour_prevue: datetime | None
    date_fin: datetime | None
    en_cours: bool
    en_retard: bool
    motif: str | None
    responsable_nom: str | None
    cloture_par: str | None


class MouvementOut(BaseModel):
    id: int
    equipement_id: int
    equipement_identifiant: str
    type: str
    libelle: str
    date: datetime
    etat_avant: str | None
    etat_apres: str | None
    agent_nom: str | None
    service: str | None
    emplacement: str | None
    motif: str | None
    operateur_nom: str | None


# ---------- Interventions ----------
class InterventionCreate(_Texte):
    equipement_id: int
    type: TypeIntervention = "panne"
    priorite: Priorite = "normale"
    description: str = Field(min_length=3, max_length=4000)
    demandeur: str | None = Field(default=None, max_length=150)
    immobiliser: bool = True


class InterventionUpdate(_Texte):
    statut: StatutModifiable | None = None
    priorite: Priorite | None = None
    diagnostic: str | None = Field(default=None, max_length=4000)
    actions: str | None = Field(default=None, max_length=4000)
    pieces: str | None = Field(default=None, max_length=4000)
    technicien_nom: str | None = Field(default=None, max_length=150)
    prestataire: str | None = Field(default=None, max_length=150)
    cout: int | None = Field(default=None, ge=0)


class ClotureInterventionIn(_Texte):
    resultat: ResultatIntervention
    actions: str | None = Field(default=None, max_length=4000)
    diagnostic: str | None = Field(default=None, max_length=4000)
    pieces: str | None = Field(default=None, max_length=4000)
    cout: int | None = Field(default=None, ge=0)


class AnnulationIn(_Texte):
    motif: str = Field(min_length=3, max_length=1000)


class InterventionOut(BaseModel):
    id: int
    numero: str
    equipement_id: int
    equipement_identifiant: str
    equipement_designation: str
    type: TypeIntervention
    priorite: Priorite
    statut: StatutIntervention
    date_demande: datetime
    demandeur: str | None
    description: str
    diagnostic: str | None
    actions: str | None
    pieces: str | None
    technicien_nom: str | None
    prestataire: str | None
    date_debut: datetime | None
    date_fin: datetime | None
    duree_heures: float | None
    cout: int | None
    immobilise: bool
    resultat: str | None
    cree_par: str | None


# ---------- Logiciels ----------
class LogicielIn(_Texte):
    nom: str = Field(min_length=1, max_length=150)
    editeur: str | None = Field(default=None, max_length=150)
    version: str | None = Field(default=None, max_length=50)
    type_licence: TypeLicence = "perpetuelle"
    reference_licence: str | None = Field(default=None, max_length=150)
    nb_licences: int | None = Field(default=None, ge=0)
    date_acquisition: date | None = None
    date_expiration: date | None = None
    fournisseur: str | None = Field(default=None, max_length=150)
    cout: int | None = Field(default=None, ge=0)
    observations: str | None = Field(default=None, max_length=4000)


class LogicielUpdate(_Texte):
    nom: str | None = Field(default=None, min_length=1, max_length=150)
    editeur: str | None = Field(default=None, max_length=150)
    version: str | None = Field(default=None, max_length=50)
    type_licence: TypeLicence | None = None
    reference_licence: str | None = Field(default=None, max_length=150)
    nb_licences: int | None = Field(default=None, ge=0)
    date_acquisition: date | None = None
    date_expiration: date | None = None
    fournisseur: str | None = Field(default=None, max_length=150)
    cout: int | None = Field(default=None, ge=0)
    observations: str | None = Field(default=None, max_length=4000)
    actif: bool | None = None


class LogicielOut(BaseModel):
    id: int
    nom: str
    editeur: str | None
    version: str | None
    type_licence: TypeLicence
    reference_licence: str | None
    nb_licences: int | None
    nb_installations: int
    depassement: bool
    date_acquisition: date | None
    date_expiration: date | None
    expire_bientot: bool
    expire: bool
    fournisseur: str | None
    cout: int | None
    observations: str | None
    actif: bool


class InstallationIn(BaseModel):
    equipement_id: int


class InstallationOut(BaseModel):
    id: int
    logiciel_id: int
    logiciel_nom: str
    logiciel_version: str | None
    equipement_id: int
    equipement_identifiant: str
    date_installation: datetime
    installe_par: str | None


# ---------- Inventaires ----------
class InventaireIn(_Texte):
    remarque: str | None = Field(default=None, max_length=1000)


class ScanIn(_Texte):
    code: str = Field(min_length=1, max_length=100)
    emplacement_constate: str | None = Field(default=None, max_length=150)
    remarque: str | None = Field(default=None, max_length=1000)


class ClotureInventaireIn(BaseModel):
    mettre_a_jour_emplacements: bool = False


class PointageOut(BaseModel):
    equipement_id: int
    identifiant: str
    designation: str
    etat: EtatEquipement
    present: bool
    date: datetime
    emplacement_attendu: str | None
    emplacement_constate: str | None
    emplacement_different: bool
    nb_scans: int
    observateur: str | None


class ScanOut(BaseModel):
    pointage: PointageOut
    doublon: bool
    message: str


class InventaireOut(BaseModel):
    id: int
    reference: str
    statut: Literal["ouvert", "cloture"]
    debut: datetime
    fin: datetime | None
    ouvert_par: str | None
    cloture_par: str | None
    remarque: str | None
    nb_attendus: int
    nb_presents: int
    nb_manquants: int
    nb_emplacements_differents: int
    nb_doublons: int


class InventaireDetail(InventaireOut):
    pointages: list[PointageOut]
    manquants: list[PointageOut]


# ---------- Pièces jointes ----------
class PieceJointeOut(BaseModel):
    id: int
    entite: Literal["equipement", "intervention"]
    entite_id: int
    nom_original: str
    type_mime: str
    taille: int
    ajoute_le: datetime
    ajoute_par: str | None


# ---------- Statistiques et rapports ----------
class CompteLibelle(BaseModel):
    cle: str
    libelle: str
    nombre: int


class EquipementAlerte(BaseModel):
    id: int
    identifiant: str
    designation: str
    service: str | None
    agent_nom: str | None
    date: date | None
    detail: str


class TableauBordInfo(BaseModel):
    total: int
    par_etat: dict[str, int]
    par_type: list[CompteLibelle]
    par_service: list[CompteLibelle]
    interventions_ouvertes: int
    interventions_urgentes: int
    prets_en_retard: int
    garanties_a_echeance: list[EquipementAlerte]
    a_renouveler: list[EquipementAlerte]
    licences_a_echeance: int
    licences_depassees: int
    seuil_renouvellement_ans: int


class RapportInfo(BaseModel):
    date_debut: date | None
    date_fin: date | None
    nb_interventions: int
    nb_interventions_terminees: int
    duree_moyenne_heures: float | None
    cout_total: int
    pannes_par_type: list[CompteLibelle]
    equipements_plus_en_panne: list[CompteLibelle]
    mouvements_par_type: list[CompteLibelle]
    valeur_parc: int


# ---------- Journal ----------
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


class ActionJournal(BaseModel):
    code: str
    libelle: str


# ---------- Actions en masse ----------
class ActionMasseEquipementIn(BaseModel):
    """L'état et le détenteur ne changent que par les actions métier (affecter, retour, réformer…)."""

    ids: list[int] = Field(min_length=1, max_length=500)
    action: Literal["emplacement", "service", "type"]
    valeur: str | int | None = None
