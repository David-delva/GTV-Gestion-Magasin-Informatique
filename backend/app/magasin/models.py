"""Base Magasin : catégories, matériel, emprunteurs, mouvements (sorties/retours), inventaires, journal.

Reprise de GTV Stock 1.1.0 : mêmes identifiants, références, préfixes et règles. Les emprunteurs sont
séparés des comptes de connexion (base Auth)."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.bases import UTCDateTime, utcnow
from app.bases.magasin import BaseMagasin as Base
from app.core.journal import JournalMixin

ETATS_MATERIEL = ("disponible", "en_pret", "en_reparation", "hors_service")
TYPES_MOUVEMENT = ("SORTIE", "ENTREE")
ETATS_SORTIE = ("neuf", "bon", "usage")
ETATS_RETOUR = ("bon", "endommage", "panne")
# « non honorée » n'est jamais stocké : calculé (confirmée, début dépassé de 24 h, rien de sorti)
STATUTS_RESERVATION = ("confirmee", "honoree", "annulee")


def _in(col: str, valeurs: tuple[str, ...]) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in valeurs)})"


class Categorie(Base):
    __tablename__ = "categories"
    __table_args__ = (Index("ux_categories_prefixe", "prefixe", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    # Préfixe de la série de références (GTV-<prefixe>-001…). Colonne ajoutée par migration légère.
    prefixe: Mapped[str | None] = mapped_column(String(10))

    materiels: Mapped[list[Materiel]] = relationship(back_populates="categorie")


class Materiel(Base):
    __tablename__ = "materiels"
    __table_args__ = (
        CheckConstraint(_in("etat", ETATS_MATERIEL), name="ck_materiels_etat"),
        Index("ux_materiels_reference", "reference", unique=True),
        Index("ix_materiels_etat", "etat"),
        Index("ix_materiels_categorie_id", "categorie_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code_barre: Mapped[str | None] = mapped_column(String(64), unique=True)
    reference: Mapped[str] = mapped_column(String(100), nullable=False)
    designation: Mapped[str] = mapped_column(String(200), nullable=False)
    categorie_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"))
    etat: Mapped[str] = mapped_column(String(20), nullable=False, default="disponible")
    date_achat: Mapped[date | None] = mapped_column(Date)
    valeur_achat: Mapped[int | None] = mapped_column(Integer)
    marque: Mapped[str | None] = mapped_column(String(100))
    modele: Mapped[str | None] = mapped_column(String(100))
    numero_serie: Mapped[str | None] = mapped_column(String(100))
    emplacement: Mapped[str | None] = mapped_column(String(150))
    # Observations
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    categorie: Mapped[Categorie | None] = relationship(back_populates="materiels", lazy="joined")


class Emprunteur(Base):
    """Personne ou service qui emprunte du matériel (sans compte de connexion)."""

    __tablename__ = "emprunteurs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom_complet: Mapped[str] = mapped_column(String(150), nullable=False)
    service: Mapped[str | None] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(150))
    telephone: Mapped[str | None] = mapped_column(String(30))
    actif: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Compte de connexion lié (base Auth), pour les emprunteurs qui ont aussi un compte
    compte_id: Mapped[int | None] = mapped_column(Integer)
    # Photo d'identité : nom du fichier dans files\\magasin\\emprunteurs\\<id>
    photo: Mapped[str | None] = mapped_column(String(64))


class Mouvement(Base):
    __tablename__ = "mouvements"
    __table_args__ = (
        CheckConstraint(_in("type_mouvement", TYPES_MOUVEMENT), name="ck_mouvements_type"),
        Index("ix_mouvements_date_retour_prevue", "date_retour_prevue"),
        Index("ix_mouvements_date_retour_effective", "date_retour_effective"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    materiel_id: Mapped[int] = mapped_column(ForeignKey("materiels.id"), nullable=False, index=True)
    emprunteur_id: Mapped[int] = mapped_column(ForeignKey("emprunteurs.id"), nullable=False, index=True)
    type_mouvement: Mapped[str] = mapped_column(String(10), nullable=False, default="SORTIE")
    date_mouvement: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, index=True)
    motif: Mapped[str | None] = mapped_column(Text)
    etat_sortie: Mapped[str | None] = mapped_column(String(20))
    etat_retour: Mapped[str | None] = mapped_column(String(20))
    date_retour_prevue: Mapped[datetime | None] = mapped_column(UTCDateTime)
    date_retour_effective: Mapped[datetime | None] = mapped_column(UTCDateTime)
    remarque: Mapped[str | None] = mapped_column(Text)
    valide_par: Mapped[str | None] = mapped_column(String(150))

    materiel: Mapped[Materiel] = relationship(lazy="joined")
    emprunteur: Mapped[Emprunteur] = relationship(lazy="joined")


class Inventaire(Base):
    """Pointage d'inventaire : une ligne par matériel et par session (reference_session)."""

    __tablename__ = "inventaires"
    __table_args__ = (Index("ix_inventaires_reference_session", "reference_session"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    materiel_id: Mapped[int] = mapped_column(ForeignKey("materiels.id"), nullable=False)
    reference_session: Mapped[str | None] = mapped_column(String(100))
    date_inventaire: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    present: Mapped[bool] = mapped_column(Boolean, nullable=False)
    # État de la fiche au moment de la clôture (vide : inventaire en cours, ou clôturé avant la base v3)
    etat_attendu: Mapped[str | None] = mapped_column(String(20))
    etat_constate: Mapped[str | None] = mapped_column(String(20))
    observateur: Mapped[str | None] = mapped_column(String(150))
    remarque: Mapped[str | None] = mapped_column(Text)


class Journal(JournalMixin, Base):
    """Journal d'activité du Magasin (écrit dans la même transaction que l'action)."""

    __tablename__ = "journal"


class Reservation(Base):
    """Réservation de matériel pour une période (tournage, émission) : préparée puis sortie (« honorée »)."""

    __tablename__ = "reservations"
    __table_args__ = (
        CheckConstraint(_in("statut", STATUTS_RESERVATION), name="ck_reservations_statut"),
        CheckConstraint("date_fin > date_debut", name="ck_reservations_periode"),
        Index("ux_reservations_numero", "numero", unique=True),
        Index("ix_reservations_periode", "date_debut", "date_fin"),
        Index("ix_reservations_statut", "statut"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    numero: Mapped[str] = mapped_column(String(20), nullable=False)
    emprunteur_id: Mapped[int] = mapped_column(ForeignKey("emprunteurs.id"), nullable=False, index=True)
    motif: Mapped[str] = mapped_column(Text, nullable=False)
    date_debut: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    date_fin: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    statut: Mapped[str] = mapped_column(String(12), nullable=False, default="confirmee")
    remarque: Mapped[str | None] = mapped_column(Text)
    cree_par: Mapped[str | None] = mapped_column(String(150))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    annulee_par: Mapped[str | None] = mapped_column(String(150))
    motif_annulation: Mapped[str | None] = mapped_column(Text)

    emprunteur: Mapped[Emprunteur] = relationship(lazy="joined")
    lignes: Mapped[list[ReservationLigne]] = relationship(
        back_populates="reservation", cascade="all, delete-orphan", lazy="selectin",
        order_by="ReservationLigne.id",
    )


class ReservationLigne(Base):
    """Un matériel d'une réservation ; `mouvement_id` est renseigné quand il est sorti."""

    __tablename__ = "reservation_lignes"
    __table_args__ = (
        Index("ux_reservation_lignes_materiel", "reservation_id", "materiel_id", unique=True),
        Index("ix_reservation_lignes_materiel_id", "materiel_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reservation_id: Mapped[int] = mapped_column(ForeignKey("reservations.id", ondelete="CASCADE"), nullable=False)
    materiel_id: Mapped[int] = mapped_column(ForeignKey("materiels.id"), nullable=False)
    mouvement_id: Mapped[int | None] = mapped_column(ForeignKey("mouvements.id"))

    reservation: Mapped[Reservation] = relationship(back_populates="lignes")
    materiel: Mapped[Materiel] = relationship(lazy="joined")
