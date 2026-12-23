"""Schémas communs aux secteurs : page de résultats, nettoyage des textes saisis."""
from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


def nettoyer(valeur: str | None) -> str | None:
    """Retire les espaces autour ; une chaîne vide devient None."""
    if valeur is None:
        return None
    valeur = valeur.strip()
    return valeur or None


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class ActionMasseOut(BaseModel):
    """Résultat d'une modification groupée : éléments modifiés et éléments déjà à la valeur demandée."""

    modifies: int
    inchanges: int
