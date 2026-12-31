"""Les quatre bases de GTV Gestion (Auth, Magasin, Informatique, RH)."""
from __future__ import annotations

import sqlite3

from app.bases import BaseDonnees, ErreurBase, version_schema_fichier
from app.bases.auth import AUTH
from app.bases.informatique import INFORMATIQUE
from app.bases.magasin import MAGASIN
from app.bases.rh import RH

TOUTES: tuple[BaseDonnees, ...] = (AUTH, MAGASIN, INFORMATIQUE, RH)
# Schéma de la base Auth à partir duquel la base RH existe forcément (GTV Gestion 2.1)
VERSION_AUTH_AVEC_RH = 2


def initialiser_tout() -> None:
    # La RH d'abord : une base Auth migrée prouve ensuite que la base RH a bien été créée.
    for base in (RH, AUTH, MAGASIN, INFORMATIQUE):
        base.initialiser()


def _rh_deja_creee() -> bool:
    if not AUTH.chemin.is_file():
        return False
    try:
        return version_schema_fichier(AUTH.chemin) >= VERSION_AUTH_AVEC_RH
    except sqlite3.Error:  # base Auth endommagée : signalée par le contrôle d'intégrité
        return False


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
    absentes = [base for base, present in zip(TOUTES, presents, strict=True) if not present]
    # Mise à jour depuis une version sans RH : l'absence de sa base est alors normale.
    if RH in absentes and not _rh_deja_creee():
        absentes.remove(RH)
    return [base.libelle for base in absentes]


def controler_tout(complet: bool = False) -> list[str]:
    """Problèmes détectés sur les bases (liste vide : tout va bien)."""
    problemes: list[str] = []
    for base in TOUTES:
        try:
            problemes.extend(f"{base.libelle} : {p}" for p in base.controler(complet))
        except Exception as exc:  # fichier verrouillé, endommagé…
            problemes.append(f"{base.libelle} : {exc}")
    return problemes


__all__ = ["AUTH", "INFORMATIQUE", "MAGASIN", "RH", "TOUTES", "ErreurBase", "controler_tout", "fermer_tout", "fichiers_absents", "initialiser_tout"]
