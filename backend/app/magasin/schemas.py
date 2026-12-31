"""Schémas Pydantic v2 (entrées / sorties de l'API)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from app.core.schemas import Page  # noqa: F401  (réexporté)

EtatMateriel = Literal["disponible", "en_pret", "en_reparation", "hors_service"]
EtatMaterielManuel = Literal["disponible", "en_reparation", "hors_service"]
EtatSortie = Literal["neuf", "bon", "usage"]
EtatRetour = Literal["bon", "endommage", "panne"]


def _nettoyer(valeur: str | None) -> str | None:
    if valeur is None:
        return None
    valeur = valeur.strip()
    return valeur or None


# ---------- Catégories ----------
class CategorieIn(BaseModel):
    nom: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=4000)
    # Vide : préfixe proposé automatiquement à partir du nom
    prefixe: str | None = Field(default=None, max_length=10)

    @field_validator("prefixe")
    @classmethod
    def _prefixe(cls, v: str | None) -> str | None:
        return _nettoyer(v)

    @field_validator("nom")
    @classmethod
    def _nom(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Le nom de la catégorie est obligatoire.")
        return v

    @field_validator("description")
    @classmethod
    def _desc(cls, v: str | None) -> str | None:
        return _nettoyer(v)


class CategorieOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nom: str
    description: str | None
    prefixe: str | None = None
    nb_materiels: int = 0


# ---------- Matériels ----------
class _MaterielChamps(BaseModel):
    @field_validator("code_barre", "notes", "marque", "modele", "numero_serie", "emplacement", check_fields=False)
    @classmethod
    def _texte_optionnel(cls, v: str | None) -> str | None:
        return _nettoyer(v)

    @field_validator("reference", "designation", check_fields=False)
    @classmethod
    def _texte_requis(cls, v: str | None, info: ValidationInfo) -> str | None:
        if v is None:
            return v
        v = v.strip()
        if not v and info.field_name == "designation":
            raise ValueError("La désignation est obligatoire.")
        return v


class MaterielCreate(_MaterielChamps):
    # Vide : référence générée dans la série de la catégorie (GTV-CAM-016…)
    reference: str | None = Field(default=None, max_length=100)
    designation: str = Field(min_length=1, max_length=200)
    categorie_id: int | None = None
    code_barre: str | None = Field(default=None, max_length=64)
    etat: EtatMaterielManuel = "disponible"
    date_achat: date | None = None
    valeur_achat: int | None = Field(default=None, ge=0)
    marque: str | None = Field(default=None, max_length=100)
    modele: str | None = Field(default=None, max_length=100)
    numero_serie: str | None = Field(default=None, max_length=100)
    emplacement: str | None = Field(default=None, max_length=150)
    notes: str | None = Field(default=None, max_length=4000)


class MaterielUpdate(_MaterielChamps):
    reference: str | None = Field(default=None, min_length=1, max_length=100)
    designation: str | None = Field(default=None, min_length=1, max_length=200)
    categorie_id: int | None = None
    code_barre: str | None = Field(default=None, max_length=64)
    etat: EtatMaterielManuel | None = None
    date_achat: date | None = None
    valeur_achat: int | None = Field(default=None, ge=0)
    marque: str | None = Field(default=None, max_length=100)
    modele: str | None = Field(default=None, max_length=100)
    numero_serie: str | None = Field(default=None, max_length=100)
    emplacement: str | None = Field(default=None, max_length=150)
    notes: str | None = Field(default=None, max_length=4000)


class ReferenceOut(BaseModel):
    reference: str
    prefixe: str


class ImageOut(BaseModel):
    nom: str
    taille: int
    ajoute_le: datetime


class MaterielOut(BaseModel):
    id: int
    code_barre: str | None
    reference: str
    designation: str
    categorie_id: int | None
    categorie_nom: str | None
    etat: EtatMateriel
    date_achat: date | None
    valeur_achat: int | None
    marque: str | None = None
    modele: str | None = None
    numero_serie: str | None = None
    emplacement: str | None = None
    notes: str | None
    created_at: datetime


# ---------- Mouvements ----------
class MouvementOut(BaseModel):
    id: int
    materiel_id: int
    materiel_reference: str
    materiel_designation: str
    materiel_code_barre: str | None
    emprunteur_id: int
    emprunteur_nom: str
    emprunteur_service: str | None
    emprunteur_telephone: str | None = None
    type_mouvement: Literal["SORTIE", "ENTREE"]
    date_mouvement: datetime
    motif: str | None
    etat_sortie: str | None
    etat_retour: str | None
    date_retour_prevue: datetime | None
    date_retour_effective: datetime | None
    remarque: str | None
    valide_par: str | None
    en_cours: bool
    en_retard: bool


class MaterielDetail(MaterielOut):
    mouvement_en_cours: MouvementOut | None
    derniers_mouvements: list[MouvementOut]


class SortieIn(BaseModel):
    materiel_id: int
    emprunteur_id: int
    motif: str = Field(min_length=1, max_length=500)
    date_retour_prevue: datetime
    # Vide : maintenant. Renseignée : sortie saisie a posteriori (90 jours maximum).
    date_sortie: datetime | None = None
    etat_sortie: EtatSortie = "bon"
    remarque: str | None = Field(default=None, max_length=4000)

    @field_validator("motif")
    @classmethod
    def _motif(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Le motif de la sortie est obligatoire.")
        return v

    @field_validator("remarque")
    @classmethod
    def _remarque(cls, v: str | None) -> str | None:
        return _nettoyer(v)


class RetourIn(BaseModel):
    etat_retour: EtatRetour
    remarque: str | None = Field(default=None, max_length=4000)

    @field_validator("remarque")
    @classmethod
    def _remarque(cls, v: str | None) -> str | None:
        return _nettoyer(v)


# ---------- Emprunteurs ----------
class EmprunteurOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nom_complet: str
    service: str | None
    email: str | None
    telephone: str | None
    actif: bool
    # Nom du fichier de la photo (change à chaque remplacement) ; image : GET /emprunteurs/{id}/photo
    photo: str | None


class _EmprunteurChamps(BaseModel):
    @field_validator("service", "telephone", check_fields=False)
    @classmethod
    def _opt(cls, v: str | None) -> str | None:
        return _nettoyer(v)

    @field_validator("email", check_fields=False)
    @classmethod
    def _email(cls, v: str | None) -> str | None:
        v = _nettoyer(v)
        if v is None:
            return None
        v = v.lower()
        if "@" not in v or v.startswith("@") or v.endswith("@") or " " in v:
            raise ValueError("Adresse e-mail invalide.")
        return v

    @field_validator("nom_complet", check_fields=False)
    @classmethod
    def _nom(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("Le nom complet est obligatoire.")
        return v


class EmprunteurCreate(_EmprunteurChamps):
    nom_complet: str = Field(min_length=1, max_length=150)
    service: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=150)
    telephone: str | None = Field(default=None, max_length=30)
    actif: bool = True


class EmprunteurUpdate(_EmprunteurChamps):
    nom_complet: str | None = Field(default=None, min_length=1, max_length=150)
    service: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=150)
    telephone: str | None = Field(default=None, max_length=30)
    actif: bool | None = None


# ---------- Journal d'audit ----------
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


# ---------- Inventaires ----------
class InventaireDebutIn(BaseModel):
    remarque: str | None = Field(default=None, max_length=500)


class ScanInventaireIn(BaseModel):
    code_barre: str = Field(min_length=1, max_length=64)
    etat_constate: Literal["bon", "usage", "endommage", "panne"] = "bon"
    remarque: str | None = Field(default=None, max_length=500)

    @field_validator("code_barre")
    @classmethod
    def _code(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Code-barre vide.")
        return v


class LigneInventaire(BaseModel):
    materiel_id: int
    reference: str
    designation: str
    code_barre: str | None
    categorie_nom: str | None
    etat_attendu: str
    present: bool | None  # None : pas encore pointé (session ouverte)
    etat_constate: str | None
    date: datetime | None
    remarque: str | None
    ecart: bool


class InventaireResume(BaseModel):
    reference_session: str
    debut: datetime
    fin: datetime | None
    observateur: str | None
    cloture: bool
    nb_attendus: int
    nb_presents: int
    nb_manquants: int
    nb_en_pret: int
    nb_ecarts: int


class InventaireDetail(InventaireResume):
    lignes: list[LigneInventaire]


class ScanInventaireOut(BaseModel):
    deja_scanne: bool
    message: str
    ligne: LigneInventaire
    resume: InventaireResume


# ---------- Statistiques ----------
class ParCategorie(BaseModel):
    categorie_id: int | None
    categorie: str
    total: int
    disponible: int
    en_pret: int


class DashboardOut(BaseModel):
    total: int
    par_etat: dict[str, int]
    sorties_jour: int
    retours_jour: int
    nb_retards: int
    par_categorie: list[ParCategorie]
    derniers_mouvements: list[MouvementOut]


class TopMateriel(BaseModel):
    materiel_id: int
    reference: str
    designation: str
    nb_sorties: int


class TopEmprunteur(BaseModel):
    emprunteur_id: int
    nom_complet: str
    service: str | None
    nb_sorties: int


class CategorieSorties(BaseModel):
    categorie: str
    nb_sorties: int


class RapportOut(BaseModel):
    date_debut: date
    date_fin: date
    nb_sorties: int
    nb_retours: int
    nb_retards: int
    duree_moyenne_heures: float | None
    top_materiels: list[TopMateriel]
    top_emprunteurs: list[TopEmprunteur]
    par_categorie: list[CategorieSorties]


# ---------- Réservations ----------
StatutReservation = Literal["confirmee", "honoree", "annulee", "non_honoree"]


class ReservationIn(BaseModel):
    emprunteur_id: int
    motif: str = Field(min_length=1, max_length=500)
    date_debut: datetime
    date_fin: datetime
    materiel_ids: list[int] = Field(min_length=1, max_length=100)
    remarque: str | None = Field(default=None, max_length=4000)

    @field_validator("motif")
    @classmethod
    def _motif(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Le motif de la réservation est obligatoire.")
        return v

    @field_validator("remarque")
    @classmethod
    def _remarque(cls, v: str | None) -> str | None:
        return _nettoyer(v)

    @field_validator("materiel_ids")
    @classmethod
    def _sans_doublon(cls, v: list[int]) -> list[int]:
        return list(dict.fromkeys(v))


class DisponibiliteIn(BaseModel):
    materiel_ids: list[int] = Field(min_length=1, max_length=100)
    date_debut: datetime
    date_fin: datetime
    # Réservation en cours de modification : ses propres lignes ne sont pas un conflit
    exclure_reservation_id: int | None = None


class DisponibiliteOut(BaseModel):
    materiel_id: int
    reference: str
    designation: str
    # libre : réservable ; avertissement : réservable mais à surveiller ; conflit / indisponible : refusé
    statut: Literal["libre", "avertissement", "conflit", "indisponible"]
    message: str | None = None


class AnnulationReservationIn(BaseModel):
    motif: str | None = Field(default=None, max_length=500)


class HonorerIn(BaseModel):
    etat_sortie: EtatSortie = "bon"
    # Vide : tous les matériels pas encore sortis
    materiel_ids: list[int] | None = None


class ReservationLigneOut(BaseModel):
    id: int
    materiel_id: int
    reference: str
    designation: str
    categorie: str | None
    emplacement: str | None
    etat: str
    code_barre: str | None
    mouvement_id: int | None


class ReservationOut(BaseModel):
    id: int
    numero: str
    emprunteur_id: int
    emprunteur_nom: str
    emprunteur_service: str | None
    emprunteur_telephone: str | None
    motif: str
    date_debut: datetime
    date_fin: datetime
    statut: Literal["confirmee", "honoree", "annulee"]
    # Statut affiché : « non_honoree » si confirmée, rien de sorti et début dépassé de 24 h
    statut_calcule: StatutReservation
    remarque: str | None
    cree_par: str | None
    created_at: datetime
    annulee_par: str | None
    motif_annulation: str | None
    lignes: list[ReservationLigneOut]
    nb_lignes: int
    nb_sorties: int
    avertissements: list[str] = []


class ErreurLigne(BaseModel):
    materiel_id: int
    reference: str
    message: str


class HonorerOut(BaseModel):
    reservation: ReservationOut
    mouvements: list[int]
    erreurs: list[ErreurLigne]


class PlanningMateriel(BaseModel):
    id: int
    reference: str
    designation: str
    categorie: str | None
    etat: str


class PlanningBarre(BaseModel):
    type: Literal["reservation", "pret"]
    materiel_id: int
    debut: datetime
    fin: datetime
    libelle: str
    detail: str | None = None
    reservation_id: int | None = None
    mouvement_id: int | None = None
    statut: str
    en_retard: bool = False


class PlanningOut(BaseModel):
    du: date
    au: date
    materiels: list[PlanningMateriel]
    barres: list[PlanningBarre]
    total_materiels: int


# ---------- Actions en masse ----------
class ActionMasseMaterielIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)
    action: Literal["etat", "emplacement", "categorie"]
    # etat : disponible / en_reparation / hors_service ; emplacement : texte (vide = effacer) ;
    # categorie : identifiant (vide = sans catégorie)
    valeur: str | int | None = None
