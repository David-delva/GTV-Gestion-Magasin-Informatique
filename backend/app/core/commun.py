"""Outils partagés par les services : pagination, tri, fuseau horaire."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from collections.abc import Mapping
from typing import Any, TypeVar
from zoneinfo import ZoneInfo

from sqlalchemy import Select, func, nulls_last, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.errors import ErreurMetier

T = TypeVar("T")

PAGE_SIZE_DEFAUT = 20
PAGE_SIZE_MAX = 500


def fuseau_local() -> ZoneInfo:
    return ZoneInfo(get_settings().timezone)


def debut_jour_utc(jour: date) -> datetime:
    """Minuit (heure de Libreville) du jour donné, converti en UTC."""
    return datetime.combine(jour, time.min, tzinfo=fuseau_local()).astimezone(timezone.utc)


def fin_jour_utc(jour: date) -> datetime:
    """Minuit du lendemain (exclu), en UTC."""
    return debut_jour_utc(jour + timedelta(days=1))


def aujourd_hui_local() -> date:
    return datetime.now(fuseau_local()).date()


def normaliser_pagination(page: int, page_size: int) -> tuple[int, int]:
    page = max(1, page)
    page_size = min(max(1, page_size), PAGE_SIZE_MAX)
    return page, page_size


def paginer(db: Session, requete: Select[tuple[T]], page: int, page_size: int) -> tuple[list[T], int, int, int]:
    """Exécute une requête paginée ; renvoie (éléments, total, page, page_size)."""
    page, page_size = normaliser_pagination(page, page_size)
    total = db.scalar(select(func.count()).select_from(requete.order_by(None).subquery())) or 0
    items = list(db.scalars(requete.limit(page_size).offset((page - 1) * page_size)).unique())
    return items, total, page, page_size


def appliquer_tri(requete: Select[tuple[T]], tri: str | None, colonnes: Mapping[str, Any]) -> Select[tuple[T]]:
    """Tri demandé par l'utilisateur : `champ` (croissant) ou `-champ` (décroissant).

    `colonnes` est la liste blanche (nom public -> colonne ou expression SQL). Le tri demandé passe
    devant l'ordre par défaut de la requête, qui sert de critère secondaire stable. Les valeurs vides
    sont toujours placées en fin de liste. Un champ inconnu est refusé (400).
    """
    if not tri:
        return requete
    descendant = tri.startswith("-")
    nom = tri.lstrip("-+").strip()
    colonne = colonnes.get(nom)
    if colonne is None:
        raise ErreurMetier(f"Tri impossible sur « {nom} » : colonnes possibles : {', '.join(sorted(colonnes))}.")
    critere = nulls_last(colonne.desc() if descendant else colonne.asc())
    anciens = list(requete._order_by_clauses)  # ordre par défaut conservé en critère secondaire
    return requete.order_by(None).order_by(critere, *anciens)


def ids_selection(valeur: str | None, limite: int = 2000) -> list[int] | None:
    """Sélection d'éléments à exporter, passée en paramètre d'URL : « 3,8,12 » (vide : pas de sélection)."""
    if not valeur:
        return None
    try:
        ids = [int(x) for x in valeur.split(",") if x.strip()]
    except ValueError as e:
        raise ErreurMetier("Sélection invalide.") from e
    if len(ids) > limite:
        raise ErreurMetier(f"Sélection trop grande ({limite} éléments au plus).")
    return ids or None
