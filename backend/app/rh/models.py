"""Base RH : personnel, services, postes, contrats, documents, historique, réglages, journal.

Aucune clé étrangère vers les autres bases : un compte (base Auth) n'est connu que par son identifiant
(`Agent.compte_id`). Les éléments supprimés vont d'abord à la corbeille (`supprime_le` renseigné).
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.bases import UTCDateTime, utcnow
from app.bases.rh import BaseRh as Base
from app.core.journal import JournalMixin

# « a_preciser » : statut pas encore connu (dossier repris d'un annuaire, par exemple)
STATUTS_AGENT = ("fonctionnaire", "contractuel", "pigiste", "stagiaire", "a_preciser")
TYPES_CONTRAT = ("cdi", "cdd", "stage", "pige", "detachement", "autre")
CATEGORIES_DOCUMENT = ("cv", "identite", "contrat", "diplome", "arrete", "attestation", "cnss", "cnamgs",
                       "justificatif", "autre")


# Périodes de la chaîne, pour l'historique de sa direction
EPOQUES = ("gabon_television", "rtg")


def _in(col: str, valeurs: tuple[str, ...]) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in valeurs)})"


class Supprimable:
    """Corbeille : l'élément est masqué mais conservé tant qu'il n'est pas supprimé définitivement."""

    supprime_le: Mapped[datetime | None] = mapped_column(UTCDateTime, index=True)
    supprime_par: Mapped[str | None] = mapped_column(String(150))


class Service(Base):
    __tablename__ = "services"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    # Sans clé étrangère : services et agents se référencent mutuellement (contrôlé par le service métier)
    chef_agent_id: Mapped[int | None] = mapped_column(Integer)
    actif: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Poste(Base):
    __tablename__ = "postes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    actif: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Agent(Supprimable, Base):
    __tablename__ = "agents"
    __table_args__ = (CheckConstraint(_in("statut", STATUTS_AGENT), name="ck_agents_statut"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    matricule: Mapped[str | None] = mapped_column(String(50), unique=True)
    nom_complet: Mapped[str] = mapped_column(String(150), nullable=False)
    statut: Mapped[str] = mapped_column(String(20), nullable=False)
    poste_id: Mapped[int | None] = mapped_column(ForeignKey("postes.id"), index=True)
    service_id: Mapped[int | None] = mapped_column(ForeignKey("services.id"), index=True)
    date_naissance: Mapped[date | None] = mapped_column(Date)
    date_embauche: Mapped[date | None] = mapped_column(Date)
    telephone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(150))
    adresse: Mapped[str | None] = mapped_column(String(200))
    numero_cnss: Mapped[str | None] = mapped_column(String(40))
    numero_cnamgs: Mapped[str | None] = mapped_column(String(40))
    actif: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    date_sortie: Mapped[date | None] = mapped_column(Date)
    motif_sortie: Mapped[str | None] = mapped_column(String(200))
    compte_id: Mapped[int | None] = mapped_column(Integer, unique=True)
    # Photo d'identité : nom du fichier dans files\\rh\\photos\\<agent_id>
    photo: Mapped[str | None] = mapped_column(String(64))
    cree_le: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    poste: Mapped[Poste | None] = relationship(lazy="joined")
    service: Mapped[Service | None] = relationship(lazy="joined")


class Dirigeant(Supprimable, Base):
    """Direction de la chaîne au fil du temps (RTG, RTG 1, Gabon Télévision)."""

    __tablename__ = "dirigeants"
    __table_args__ = (CheckConstraint(_in("epoque", EPOQUES), name="ck_dirigeants_epoque"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(150), nullable=False)
    fonction: Mapped[str] = mapped_column(String(150), nullable=False)
    epoque: Mapped[str] = mapped_column(String(20), nullable=False)
    # Texte libre : les archives ne donnent souvent qu'une décennie
    periode: Mapped[str] = mapped_column(String(100), nullable=False)
    # Sert seulement au classement
    annee_debut: Mapped[int | None] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(String(500))
    en_fonction: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    a_confirmer: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Fiche du personnel de la même personne (sans clé étrangère) : sa photo est alors reprise
    agent_id: Mapped[int | None] = mapped_column(Integer)
    # Portrait propre : nom du fichier dans files\\rh\\portraits\\<id>
    photo: Mapped[str | None] = mapped_column(String(64))
    cree_le: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)


class Contrat(Supprimable, Base):
    __tablename__ = "contrats"
    __table_args__ = (CheckConstraint(_in("type", TYPES_CONTRAT), name="ck_contrats_type"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(80))
    date_debut: Mapped[date] = mapped_column(Date, nullable=False)
    # Vide : durée indéterminée
    date_fin: Mapped[date | None] = mapped_column(Date, index=True)
    note: Mapped[str | None] = mapped_column(Text)
    # Contrat précédent, quand celui-ci est un renouvellement
    remplace_id: Mapped[int | None] = mapped_column(Integer, index=True)
    cree_le: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    agent: Mapped[Agent] = relationship(lazy="joined")


class Document(Supprimable, Base):
    """Pièce du dossier (fichier dans files\\rh\\documents\\<agent_id>)."""

    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(_in("categorie", CATEGORIES_DOCUMENT), name="ck_documents_categorie"),
        Index("ix_documents_expiration", "date_expiration"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    categorie: Mapped[str] = mapped_column(String(20), nullable=False)
    titre: Mapped[str] = mapped_column(String(150), nullable=False)
    fichier: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    nom_original: Mapped[str] = mapped_column(String(200), nullable=False)
    type_mime: Mapped[str] = mapped_column(String(100), nullable=False)
    taille: Mapped[int] = mapped_column(Integer, nullable=False)
    date_expiration: Mapped[date | None] = mapped_column(Date)
    ajoute_le: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    ajoute_par: Mapped[str | None] = mapped_column(String(150))

    agent: Mapped[Agent] = relationship(lazy="joined")


class Evenement(Base):
    """Historique de carrière : embauche, changement de statut, de poste ou de service, sortie."""

    __tablename__ = "evenements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    date: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    avant: Mapped[str | None] = mapped_column(String(200))
    apres: Mapped[str | None] = mapped_column(String(200))
    auteur: Mapped[str | None] = mapped_column(String(150))


class Reglage(Base):
    __tablename__ = "reglages"

    cle: Mapped[str] = mapped_column(String(40), primary_key=True)
    valeur: Mapped[str] = mapped_column(Text, nullable=False)


class Journal(JournalMixin, Base):
    """Journal d'activité du secteur RH (ni modifiable ni effaçable : voir app/rh/seed.py)."""

    __tablename__ = "journal"
