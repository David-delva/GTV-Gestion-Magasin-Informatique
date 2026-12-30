"""Initialisation de la base RH."""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

# Le journal RH s'écrit seulement : SQLite refuse toute modification ou suppression d'une ligne.
_DECLENCHEURS = (
    "CREATE TRIGGER IF NOT EXISTS journal_sans_modification BEFORE UPDATE ON journal "
    "BEGIN SELECT RAISE(ABORT, 'Le journal RH ne se modifie pas.'); END",
    "CREATE TRIGGER IF NOT EXISTS journal_sans_suppression BEFORE DELETE ON journal "
    "BEGIN SELECT RAISE(ABORT, 'Le journal RH ne s''efface pas.'); END",
)


def seed_minimal(db: Session) -> None:
    for declencheur in _DECLENCHEURS:
        db.execute(text(declencheur))
    db.commit()
