"""Schémas communs aux secteurs : page de résultats, nettoyage des textes saisis."""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, model_validator

T = TypeVar("T")


def nettoyer(valeur: str | None) -> str | None:
    """Retire les espaces autour ; une chaîne vide devient None."""
    if valeur is None:
        return None
    valeur = valeur.strip()
    return valeur or None


class SaisieTexte(BaseModel):
    """Base des formulaires : espaces retirés, chaîne vide → None."""

    @model_validator(mode="before")
    @classmethod
    def _nettoyer(cls, valeurs: Any) -> Any:
        if isinstance(valeurs, dict):
            return {k: (nettoyer(v) if isinstance(v, str) else v) for k, v in valeurs.items()}
        return valeurs


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class ActionMasseOut(BaseModel):
    """Résultat d'une modification groupée : éléments modifiés et éléments déjà à la valeur demandée."""

    modifies: int
    inchanges: int
