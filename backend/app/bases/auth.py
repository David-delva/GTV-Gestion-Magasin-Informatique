"""Base Auth : fichier data\\auth\\gtv_auth.db."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import Connection, text
from sqlalchemy.orm import DeclarativeBase, Session

from app.bases import BaseDonnees


class BaseAuth(DeclarativeBase):
    pass


def _apres_init(db: Session) -> None:
    from app.auth.seed import seed_minimal

    seed_minimal(db)


def _migration_2(cnx: Connection) -> None:
    """Ajoute le secteur RH aux rôles. SQLite ne modifie pas une contrainte CHECK : la table est reconstruite.

    La copie (INSERT) ouvre la transaction : suppression, renommage et numéro de version sont ensuite
    validés ensemble. Une coupure avant ce point ne laisse qu'une table de travail vide, refaite ici.
    """
    cnx.execute(text("DROP TABLE IF EXISTS roles_comptes_nouvelle"))
    cnx.execute(text(
        "CREATE TABLE roles_comptes_nouvelle ("
        "id INTEGER NOT NULL, compte_id INTEGER NOT NULL, secteur VARCHAR(20) NOT NULL, "
        "role VARCHAR(30) NOT NULL, PRIMARY KEY (id), "
        "CONSTRAINT ux_roles_comptes_secteur UNIQUE (compte_id, secteur), "
        "CONSTRAINT ck_roles_comptes_secteur CHECK (secteur IN ('magasin', 'informatique', 'rh')), "
        "FOREIGN KEY(compte_id) REFERENCES comptes (id) ON DELETE CASCADE)"
    ))
    cnx.execute(text(
        "INSERT INTO roles_comptes_nouvelle (id, compte_id, secteur, role) "
        "SELECT id, compte_id, secteur, role FROM roles_comptes"
    ))
    cnx.execute(text("DROP TABLE roles_comptes"))
    cnx.execute(text("ALTER TABLE roles_comptes_nouvelle RENAME TO roles_comptes"))


AUTH = BaseDonnees(
    nom="auth",
    libelle="Base Auth",
    metadata=BaseAuth.metadata,
    module_modeles="app.auth.models",
    version=2,
    migrations={2: _migration_2},
    apres_init=_apres_init,
)


def get_db_auth() -> Iterator[Session]:
    yield from AUTH.get_db()
