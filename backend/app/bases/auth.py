"""Base Auth : fichier data\\auth\\gtv_auth.db."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy.orm import DeclarativeBase, Session

from app.bases import BaseDonnees


class BaseAuth(DeclarativeBase):
    pass


def _apres_init(db: Session) -> None:
    from app.auth.seed import seed_minimal

    seed_minimal(db)


AUTH = BaseDonnees(
    nom="auth",
    libelle="Base Auth",
    metadata=BaseAuth.metadata,
    module_modeles="app.auth.models",
    version=1,
    apres_init=_apres_init,
)


def get_db_auth() -> Iterator[Session]:
    yield from AUTH.get_db()
