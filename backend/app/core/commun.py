"""Outils partagés par les services : pagination, fuseau horaire."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import TypeVar
from zoneinfo import ZoneInfo

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.config import get_settings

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
