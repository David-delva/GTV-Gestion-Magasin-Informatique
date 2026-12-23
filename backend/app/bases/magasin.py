"""Base Magasin : fichier data\\magasin\\gtv_magasin.db."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy.orm import DeclarativeBase, Session

from app.bases import BaseDonnees


class BaseMagasin(DeclarativeBase):
    pass


def _apres_init(db: Session) -> None:
    from app.magasin.seed import seed_minimal

    seed_minimal(db)


MAGASIN = BaseDonnees(
    nom="magasin",
    libelle="Base Magasin",
    metadata=BaseMagasin.metadata,
    module_modeles="app.magasin.models",
    # v2 (GTV Gestion 2.0.0) : réservations. Les nouvelles tables sont créées par create_all.
    version=2,
    apres_init=_apres_init,
)


def get_db_magasin() -> Iterator[Session]:
    yield from MAGASIN.get_db()
