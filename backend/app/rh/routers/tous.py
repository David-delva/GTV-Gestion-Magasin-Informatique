"""Routeurs du secteur RH (préfixe /api/rh)."""
from __future__ import annotations

from fastapi import APIRouter

from app.rh.routers import administration, agents, direction, dossiers

ROUTEURS: list[APIRouter] = [administration.router, agents.router, dossiers.router, direction.router]
