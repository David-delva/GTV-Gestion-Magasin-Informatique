"""Base Informatique : fichier data\\informatique\\gtv_informatique.db."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy.orm import DeclarativeBase, Session

from app.bases import BaseDonnees


class BaseInformatique(DeclarativeBase):
    pass


def _apres_init(db: Session) -> None:
    from app.informatique.seed import seed_minimal

    seed_minimal(db)


INFORMATIQUE = BaseDonnees(
    nom="informatique",
    libelle="Base Informatique",
    metadata=BaseInformatique.metadata,
    module_modeles="app.informatique.models",
    version=1,
    apres_init=_apres_init,
)


def get_db_info() -> Iterator[Session]:
    yield from INFORMATIQUE.get_db()
