"""Base Auth : aucun compte n'est créé automatiquement (le Super Admin est créé par l'assistant)."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.auth.services import sessions


def seed_minimal(db: Session) -> None:
    sessions.purger(db)
    db.commit()
