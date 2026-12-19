"""Les trois bases de GTV Gestion, dans l'ordre d'initialisation."""
from __future__ import annotations

from app.bases import BaseDonnees, ErreurBase
from app.bases.auth import AUTH
from app.bases.informatique import INFORMATIQUE
from app.bases.magasin import MAGASIN

TOUTES: tuple[BaseDonnees, ...] = (AUTH, MAGASIN, INFORMATIQUE)


def initialiser_tout() -> None:
    for base in TOUTES:
        base.initialiser()


def fermer_tout() -> None:
    for base in TOUTES:
        base.fermer()


def fichiers_absents() -> list[str]:
    """Bases dont le fichier manque alors que d'autres existent (un fichier effacé ou déplacé).

    Au tout premier lancement aucune base n'existe : rien n'est signalé, elles sont créées.
    """
    presents = [base.chemin.is_file() for base in TOUTES]
    if not any(presents):
        return []
    return [base.libelle for base, present in zip(TOUTES, presents, strict=True) if not present]


def controler_tout(complet: bool = False) -> list[str]:
    """Problèmes détectés sur les trois bases (liste vide : tout va bien)."""
    problemes: list[str] = []
    for base in TOUTES:
        try:
            problemes.extend(f"{base.libelle} : {p}" for p in base.controler(complet))
        except Exception as exc:  # fichier verrouillé, endommagé…
            problemes.append(f"{base.libelle} : {exc}")
    return problemes


__all__ = ["AUTH", "INFORMATIQUE", "MAGASIN", "TOUTES", "ErreurBase", "controler_tout", "fermer_tout", "fichiers_absents", "initialiser_tout"]
