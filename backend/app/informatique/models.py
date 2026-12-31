"""Base Informatique : parc (équipements, types, agents), affectations, mouvements, maintenance,
logiciels et licences, inventaires, pièces jointes, journal.

Aucune clé étrangère vers les autres bases : un compte (base Auth) n'est connu que par son identifiant
et son nom recopié.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.bases import UTCDateTime, utcnow
from app.bases.informatique import BaseInformatique as Base
from app.core.journal import JournalMixin

ETATS_EQUIPEMENT = ("en_service", "en_stock", "en_pret", "en_maintenance", "reforme")
TYPES_AFFECTATION = ("affectation", "pret")
TYPES_MOUVEMENT = (
    "entree", "affectation", "transfert", "retour", "mise_en_reserve", "pret", "fin_pret",
    "maintenance", "fin_maintenance", "reforme",
)
TYPES_INTERVENTION = ("panne", "preventive", "installation", "autre")
PRIORITES = ("basse", "normale", "haute", "urgente")
STATUTS_INTERVENTION = ("ouverte", "en_cours", "en_attente_pieces", "terminee", "annulee")
STATUTS_OUVERTS = ("ouverte", "en_cours", "en_attente_pieces")
TYPES_LICENCE = ("perpetuelle", "abonnement", "oem", "libre", "autre")
ENTITES_PIECES = ("equipement", "intervention")


def _in(col: str, valeurs: tuple[str, ...]) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in valeurs)})"


class TypeEquipement(Base):
    """Type d'équipement ; son préfixe donne la série d'identifiants (GTV-IT-<PRÉFIXE>-001)."""

    __tablename__ = "types_equipement"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    prefixe: Mapped[str] = mapped_column(String(6), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    actif: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Agent(Base):
    """Agent (personne) à qui un équipement est affecté."""

    __tablename__ = "agents"
    __table_args__ = (
        Index("ux_agents_matricule", "matricule", unique=True, sqlite_where=text("matricule IS NOT NULL")),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom_complet: Mapped[str] = mapped_column(String(150), nullable=False)
    matricule: Mapped[str | None] = mapped_column(String(50))
    service: Mapped[str | None] = mapped_column(String(100))
    fonction: Mapped[str | None] = mapped_column(String(100))
    bureau: Mapped[str | None] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(150))
    telephone: Mapped[str | None] = mapped_column(String(30))
    actif: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    compte_id: Mapped[int | None] = mapped_column(Integer)
    # Photo d'identité : nom du fichier dans files\\informatique\\agents\\<id>
    photo: Mapped[str | None] = mapped_column(String(64))


class Equipement(Base):
    __tablename__ = "equipements"
    __table_args__ = (
        CheckConstraint(_in("etat", ETATS_EQUIPEMENT), name="ck_equipements_etat"),
        Index("ix_equipements_etat", "etat"),
        Index("ix_equipements_type_id", "type_id"),
        Index("ix_equipements_service", "service"),
        Index("ux_equipements_numero_serie", "numero_serie", unique=True,
              sqlite_where=text("numero_serie IS NOT NULL")),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    identifiant: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    code_barre: Mapped[str | None] = mapped_column(String(64), unique=True)
    type_id: Mapped[int] = mapped_column(ForeignKey("types_equipement.id"), nullable=False)
    marque: Mapped[str | None] = mapped_column(String(100))
    modele: Mapped[str | None] = mapped_column(String(100))
    numero_serie: Mapped[str | None] = mapped_column(String(100))
    configuration: Mapped[str | None] = mapped_column(Text)
    date_acquisition: Mapped[date | None] = mapped_column(Date)
    fournisseur: Mapped[str | None] = mapped_column(String(150))
    valeur_achat: Mapped[int | None] = mapped_column(Integer)
    fin_garantie: Mapped[date | None] = mapped_column(Date)
    etat: Mapped[str] = mapped_column(String(20), nullable=False, default="en_stock")
    emplacement: Mapped[str | None] = mapped_column(String(150))
    service: Mapped[str | None] = mapped_column(String(100))
    # Détenteur actuel (recopié de l'affectation en cours, pour les recherches et les listes)
    agent_id: Mapped[int | None] = mapped_column(ForeignKey("agents.id"))
    observations: Mapped[str | None] = mapped_column(Text)
    cree_le: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    modifie_le: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)

    type: Mapped[TypeEquipement] = relationship(lazy="joined")
    agent: Mapped[Agent | None] = relationship(lazy="joined")


class Affectation(Base):
    """Affectation ou prêt d'un équipement. En cours tant que date_fin est vide (une seule à la fois)."""

    __tablename__ = "affectations"
    __table_args__ = (
        CheckConstraint(_in("type", TYPES_AFFECTATION), name="ck_affectations_type"),
        Index("ux_affectations_en_cours", "equipement_id", unique=True, sqlite_where=text("date_fin IS NULL")),
        Index("ix_affectations_agent_id", "agent_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    equipement_id: Mapped[int] = mapped_column(ForeignKey("equipements.id"), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False, default="affectation")
    agent_id: Mapped[int | None] = mapped_column(ForeignKey("agents.id"))
    service: Mapped[str | None] = mapped_column(String(100))
    emplacement: Mapped[str | None] = mapped_column(String(150))
    date_debut: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    date_retour_prevue: Mapped[datetime | None] = mapped_column(UTCDateTime)
    date_fin: Mapped[datetime | None] = mapped_column(UTCDateTime)
    motif: Mapped[str | None] = mapped_column(Text)
    responsable_id: Mapped[int | None] = mapped_column(Integer)
    responsable_nom: Mapped[str | None] = mapped_column(String(150))
    cloture_par: Mapped[str | None] = mapped_column(String(150))

    equipement: Mapped[Equipement] = relationship(lazy="joined")
    agent: Mapped[Agent | None] = relationship(lazy="joined")


class MouvementInfo(Base):
    """Historique de chaque changement de situation d'un équipement."""

    __tablename__ = "mouvements"
    __table_args__ = (
        CheckConstraint(_in("type", TYPES_MOUVEMENT), name="ck_mouvements_type"),
        Index("ix_mouvements_equipement_id", "equipement_id"),
        Index("ix_mouvements_date", "date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    equipement_id: Mapped[int] = mapped_column(ForeignKey("equipements.id"), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    date: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    etat_avant: Mapped[str | None] = mapped_column(String(20))
    etat_apres: Mapped[str | None] = mapped_column(String(20))
    agent_nom: Mapped[str | None] = mapped_column(String(150))
    service: Mapped[str | None] = mapped_column(String(100))
    emplacement: Mapped[str | None] = mapped_column(String(150))
    motif: Mapped[str | None] = mapped_column(Text)
    operateur_id: Mapped[int | None] = mapped_column(Integer)
    operateur_nom: Mapped[str | None] = mapped_column(String(150))
    affectation_id: Mapped[int | None] = mapped_column(Integer)
    intervention_id: Mapped[int | None] = mapped_column(Integer)

    equipement: Mapped[Equipement] = relationship(lazy="joined")


class Intervention(Base):
    """Demande d'intervention et maintenance (panne, préventif, installation)."""

    __tablename__ = "interventions"
    __table_args__ = (
        CheckConstraint(_in("type", TYPES_INTERVENTION), name="ck_interventions_type"),
        CheckConstraint(_in("priorite", PRIORITES), name="ck_interventions_priorite"),
        CheckConstraint(_in("statut", STATUTS_INTERVENTION), name="ck_interventions_statut"),
        Index("ix_interventions_statut", "statut"),
        Index("ix_interventions_equipement_id", "equipement_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    numero: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    equipement_id: Mapped[int] = mapped_column(ForeignKey("equipements.id"), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False, default="panne")
    priorite: Mapped[str] = mapped_column(String(10), nullable=False, default="normale")
    statut: Mapped[str] = mapped_column(String(20), nullable=False, default="ouverte")
    date_demande: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    demandeur: Mapped[str | None] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text, nullable=False)
    diagnostic: Mapped[str | None] = mapped_column(Text)
    actions: Mapped[str | None] = mapped_column(Text)
    pieces: Mapped[str | None] = mapped_column(Text)
    technicien_nom: Mapped[str | None] = mapped_column(String(150))
    prestataire: Mapped[str | None] = mapped_column(String(150))
    date_debut: Mapped[datetime | None] = mapped_column(UTCDateTime)
    date_fin: Mapped[datetime | None] = mapped_column(UTCDateTime)
    cout: Mapped[int | None] = mapped_column(Integer)
    # L'équipement est-il immobilisé (état en_maintenance) par cette intervention ?
    immobilise: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    etat_avant: Mapped[str | None] = mapped_column(String(20))
    resultat: Mapped[str | None] = mapped_column(String(20))
    cree_par: Mapped[str | None] = mapped_column(String(150))

    equipement: Mapped[Equipement] = relationship(lazy="joined")


class Logiciel(Base):
    """Logiciel et licence. Seule une référence de contrat est stockée, jamais une clé d'activation."""

    __tablename__ = "logiciels"
    __table_args__ = (CheckConstraint(_in("type_licence", TYPES_LICENCE), name="ck_logiciels_type_licence"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(150), nullable=False)
    editeur: Mapped[str | None] = mapped_column(String(150))
    version: Mapped[str | None] = mapped_column(String(50))
    type_licence: Mapped[str] = mapped_column(String(20), nullable=False, default="perpetuelle")
    reference_licence: Mapped[str | None] = mapped_column(String(150))
    nb_licences: Mapped[int | None] = mapped_column(Integer)
    date_acquisition: Mapped[date | None] = mapped_column(Date)
    date_expiration: Mapped[date | None] = mapped_column(Date)
    fournisseur: Mapped[str | None] = mapped_column(String(150))
    cout: Mapped[int | None] = mapped_column(Integer)
    observations: Mapped[str | None] = mapped_column(Text)
    actif: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class InstallationLogiciel(Base):
    __tablename__ = "installations_logiciels"
    __table_args__ = (UniqueConstraint("logiciel_id", "equipement_id", name="ux_installations_logiciel_equipement"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    logiciel_id: Mapped[int] = mapped_column(ForeignKey("logiciels.id", ondelete="CASCADE"), nullable=False)
    equipement_id: Mapped[int] = mapped_column(ForeignKey("equipements.id", ondelete="CASCADE"), nullable=False)
    date_installation: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    installe_par: Mapped[str | None] = mapped_column(String(150))

    logiciel: Mapped[Logiciel] = relationship(lazy="joined")
    equipement: Mapped[Equipement] = relationship(lazy="joined")


class SessionInventaire(Base):
    __tablename__ = "inventaires"
    __table_args__ = (CheckConstraint("statut IN ('ouvert', 'cloture')", name="ck_inventaires_statut"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    statut: Mapped[str] = mapped_column(String(10), nullable=False, default="ouvert")
    debut: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    fin: Mapped[datetime | None] = mapped_column(UTCDateTime)
    ouvert_par: Mapped[str | None] = mapped_column(String(150))
    cloture_par: Mapped[str | None] = mapped_column(String(150))
    remarque: Mapped[str | None] = mapped_column(Text)
    nb_attendus: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Pointage(Base):
    """Équipement constaté (ou manquant, à la clôture) lors d'un inventaire."""

    __tablename__ = "pointages"
    __table_args__ = (UniqueConstraint("session_id", "equipement_id", name="ux_pointages_session_equipement"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("inventaires.id", ondelete="CASCADE"), nullable=False)
    equipement_id: Mapped[int] = mapped_column(ForeignKey("equipements.id", ondelete="CASCADE"), nullable=False)
    present: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    date: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    emplacement_attendu: Mapped[str | None] = mapped_column(String(150))
    emplacement_constate: Mapped[str | None] = mapped_column(String(150))
    nb_scans: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    observateur: Mapped[str | None] = mapped_column(String(150))
    remarque: Mapped[str | None] = mapped_column(Text)

    equipement: Mapped[Equipement] = relationship(lazy="joined")


class PieceJointe(Base):
    """Document joint à un équipement ou à une intervention (fichier dans files\\informatique\\pieces_jointes)."""

    __tablename__ = "pieces_jointes"
    __table_args__ = (
        CheckConstraint(_in("entite", ENTITES_PIECES), name="ck_pieces_jointes_entite"),
        Index("ix_pieces_jointes_entite", "entite", "entite_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entite: Mapped[str] = mapped_column(String(20), nullable=False)
    entite_id: Mapped[int] = mapped_column(Integer, nullable=False)
    # Dossier = identifiant de l'équipement concerné (aussi pour une intervention)
    equipement_id: Mapped[int] = mapped_column(Integer, nullable=False)
    fichier: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    nom_original: Mapped[str] = mapped_column(String(200), nullable=False)
    type_mime: Mapped[str] = mapped_column(String(100), nullable=False)
    taille: Mapped[int] = mapped_column(Integer, nullable=False)
    ajoute_le: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    ajoute_par: Mapped[str | None] = mapped_column(String(150))


class Journal(JournalMixin, Base):
    """Journal d'activité du secteur Informatique."""

    __tablename__ = "journal"
