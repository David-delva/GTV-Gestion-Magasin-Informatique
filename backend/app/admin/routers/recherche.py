"""Recherche globale (palette Ctrl+K) : ouverte à tout compte connecté, résultats filtrés selon ses droits."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.admin.services.recherche import RechercheOut, rechercher
from app.core.deps import MESSAGE_MDP, CompteCourant, get_compte_courant

router = APIRouter(tags=["recherche"])


@router.get("/recherche", response_model=RechercheOut)
def recherche(q: str = Query("", max_length=200), compte: CompteCourant = Depends(get_compte_courant)) -> RechercheOut:
    if compte.doit_changer_mdp:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=MESSAGE_MDP)
    return rechercher(compte, q)
