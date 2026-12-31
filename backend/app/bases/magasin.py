"""Base Magasin : fichier data\\magasin\\gtv_magasin.db."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import Connection, text
from sqlalchemy.orm import DeclarativeBase, Session

from app.bases import BaseDonnees


class BaseMagasin(DeclarativeBase):
    pass


def _apres_init(db: Session) -> None:
    from app.magasin.seed import seed_minimal

    seed_minimal(db)


def _v3_etat_attendu(cnx: Connection) -> None:
    """État du matériel figé à la clôture d'un inventaire : colonne absente des bases v1 et v2."""
    colonnes = {ligne[1] for ligne in cnx.execute(text("PRAGMA table_info(inventaires)"))}
    if "etat_attendu" not in colonnes:
        cnx.execute(text("ALTER TABLE inventaires ADD COLUMN etat_attendu VARCHAR(20)"))


def _v4_photo_emprunteurs(cnx: Connection) -> None:
    """Photo des emprunteurs : colonne absente des bases v1 à v3."""
    colonnes = {ligne[1] for ligne in cnx.execute(text("PRAGMA table_info(emprunteurs)"))}
    if "photo" not in colonnes:
        cnx.execute(text("ALTER TABLE emprunteurs ADD COLUMN photo VARCHAR(64)"))


MAGASIN = BaseDonnees(
    nom="magasin",
    libelle="Base Magasin",
    metadata=BaseMagasin.metadata,
    module_modeles="app.magasin.models",
    # v2 (GTV Gestion 2.0.0) : réservations. Les nouvelles tables sont créées par create_all.
    # v3 (GTV Gestion 2.0.0) : état du matériel figé à la clôture d'un inventaire.
    # v4 : photo des emprunteurs.
    version=4,
    migrations={3: _v3_etat_attendu, 4: _v4_photo_emprunteurs},
    apres_init=_apres_init,
)


def get_db_magasin() -> Iterator[Session]:
    yield from MAGASIN.get_db()
