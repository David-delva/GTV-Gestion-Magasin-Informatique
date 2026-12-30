"""Base RH : fichier data\\rh\\gtv_rh.db."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy.orm import DeclarativeBase, Session

from app.bases import BaseDonnees


class BaseRh(DeclarativeBase):
    pass


def _apres_init(db: Session) -> None:
    from app.rh.seed import seed_minimal

    seed_minimal(db)


RH = BaseDonnees(
    nom="rh",
    libelle="Base RH",
    metadata=BaseRh.metadata,
    module_modeles="app.rh.models",
    version=1,
    apres_init=_apres_init,
)


def get_db_rh() -> Iterator[Session]:
    yield from RH.get_db()
