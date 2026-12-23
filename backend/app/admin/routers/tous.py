"""Routeurs de l'administration générale (préfixe /api/admin)."""
from __future__ import annotations

from fastapi import APIRouter

from app.admin.routers import exports, import_gtvstock, sauvegardes, supervision

# Préfixe /api/admin
ROUTEURS: list[APIRouter] = [sauvegardes.router, supervision.router, import_gtvstock.router, exports.router]
# Préfixe /api (assistant de premier lancement, avant toute création de compte)
ROUTEURS_API: list[APIRouter] = [import_gtvstock.router_assistant]
