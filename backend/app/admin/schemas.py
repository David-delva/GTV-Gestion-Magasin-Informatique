"""Schémas de l'administration générale : sauvegardes, import, tableau de bord, à propos."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

TypeSauvegarde = Literal["auto", "manuelle", "securite"]


class SauvegardeOut(BaseModel):
    nom: str
    taille: int
    date: datetime
    type: TypeSauvegarde
    automatique: bool
    version: str | None = None
    compteurs: dict[str, int] = {}
    copie_externe: bool | None = None


class EtatCopieExterne(BaseModel):
    destination: str
    date: datetime | None = None
    ok: bool | None = None
    message: str | None = None


class EtatSauvegardesOut(BaseModel):
    sauvegardes: list[SauvegardeOut]
    derniere: datetime | None
    derniere_auto: datetime | None
    derniere_auto_ok: bool | None
    derniere_auto_message: str | None
    copie_externe: EtatCopieExterne
    alerte: str | None


class ResultatRestauration(BaseModel):
    message: str
    sauvegarde_de_securite: str
    controles: list[str]


class RapportImport(BaseModel):
    source: str
    date: datetime
    ok: bool
    message: str
    compteurs_source: dict[str, int]
    compteurs_importes: dict[str, int]
    controles: list[str]
    ecarts: list[str]
    avertissements: list[str]
    comptes_importes: list[str]
    comptes_desactives: list[str]
    fichier_rapport: str | None = None


class AProposOut(BaseModel):
    application: str
    version: str
    dossier_donnees: str
    bases: dict[str, int]
    versions_schemas: dict[str, int]
    nb_photos: int
    nb_pieces_jointes: int
    nb_documents_rh: int = 0
    taille_fichiers: int
    nb_sauvegardes: int
    derniere_sauvegarde: datetime | None
    fichier_journal: str
    python: str
    sqlite: str
    mode: Literal["exe", "developpement"]


# ---------- Tableau de bord général ----------
class IndicateursMagasin(BaseModel):
    total: int
    disponibles: int
    en_pret: int
    en_reparation: int
    hors_service: int
    retards: int
    sorties_jour: int


class IndicateursInformatique(BaseModel):
    total: int
    en_service: int
    en_stock: int
    en_pret: int = 0
    en_maintenance: int
    interventions_ouvertes: int
    interventions_urgentes: int
    garanties_a_echeance: int
    a_renouveler: int
    licences_a_echeance: int
    licences_depassees: int = 0
    prets_en_retard: int


class IndicateursSecurite(BaseModel):
    comptes_actifs: int
    comptes_inactifs: int
    comptes_mdp_a_changer: int
    sessions_ouvertes: int
    echecs_24h: int
    blocages_24h: int
    identifiants_bloques: int
    horloge_alerte: dict[str, str] | None


class AlerteOut(BaseModel):
    niveau: Literal["info", "attention", "critique"]
    secteur: Literal["magasin", "informatique", "rh", "securite", "sauvegarde"]
    message: str


class TableauBordGeneral(BaseModel):
    magasin: IndicateursMagasin
    informatique: IndicateursInformatique
    securite: IndicateursSecurite
    sauvegardes: EtatSauvegardesOut
    alertes: list[AlerteOut]
