"""Routeurs du secteur Informatique (préfixe /api/informatique)."""
from __future__ import annotations

from fastapi import APIRouter

from app.informatique.routers import equipements, pilotage, referentiel, suivi

# `suivi` en dernier : sa route générique /{entite}/{id}/pieces-jointes ne doit masquer aucune autre.
ROUTEURS: list[APIRouter] = [referentiel.router, equipements.router, pilotage.router, suivi.router]
