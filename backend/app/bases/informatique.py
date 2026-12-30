"""Base Informatique : fichier data\\informatique\\gtv_informatique.db."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import Connection, text
from sqlalchemy.orm import DeclarativeBase, Session

from app.bases import BaseDonnees


class BaseInformatique(DeclarativeBase):
    pass


def _apres_init(db: Session) -> None:
    from app.informatique.seed import seed_minimal

    seed_minimal(db)


def _v2_photo_agents(cnx: Connection) -> None:
    """Photo des agents : colonne absente des bases v1."""
    colonnes = {ligne[1] for ligne in cnx.execute(text("PRAGMA table_info(agents)"))}
    if "photo" not in colonnes:
        cnx.execute(text("ALTER TABLE agents ADD COLUMN photo VARCHAR(64)"))


INFORMATIQUE = BaseDonnees(
    nom="informatique",
    libelle="Base Informatique",
    metadata=BaseInformatique.metadata,
    module_modeles="app.informatique.models",
    version=2,
    migrations={2: _v2_photo_agents},
    apres_init=_apres_init,
)


def get_db_info() -> Iterator[Session]:
    yield from INFORMATIQUE.get_db()
