"""Exports de la liste du personnel (Excel, PDF) : mêmes filtres que l'écran.

Ni date de naissance ni numéros CNSS et CNAMGS : ces états circulent hors du service RH.
"""
from __future__ import annotations

from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.core import pdf
from app.magasin.services.exports import _feuille, _octets
from app.rh.models import Agent
from app.rh.services import agents as svc_agents

ENTETES = ["Matricule", "Nom complet", "Statut", "Poste", "Service", "Embauche", "Téléphone", "E-mail", "Effectifs"]


def _agents(db: Session, **filtres: object) -> list[Agent]:
    return list(db.scalars(svc_agents.requete_liste(**filtres)).unique())  # type: ignore[arg-type]


def _ligne(a: Agent) -> list[object]:
    return [a.matricule or "", a.nom_complet, svc_agents.LIBELLES_STATUT[a.statut],
            a.poste.nom if a.poste else "", a.service.nom if a.service else "", a.date_embauche,
            a.telephone or "", a.email or "", "Présent" if a.actif else "Sorti"]


def xlsx_agents(db: Session, **filtres: object) -> tuple[bytes, int]:
    lignes = [_ligne(a) for a in _agents(db, **filtres)]
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Personnel"
    _feuille(ws, f"Personnel ({len(lignes)})", ENTETES, lignes)
    return _octets(wb), len(lignes)


def pdf_agents(db: Session, *, auteur: str | None = None, **filtres: object) -> tuple[bytes, int]:
    lignes = [_ligne(a) for a in _agents(db, **filtres)]
    for ligne in lignes:
        ligne[5] = pdf.date_fr(ligne[5])  # type: ignore[arg-type]
    contenu = pdf.liste(
        "Liste du personnel", "Ressources humaines", ENTETES, lignes,
        [10, 20, 12, 15, 14, 10, 11, 18, 8], auteur=auteur, chiffres=[("Agents", len(lignes))],
        vide="Aucun agent.",
    )
    return contenu, len(lignes)
