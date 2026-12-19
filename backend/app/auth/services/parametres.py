"""Paramètres de l'application (base Auth, table parametres : clé → valeur JSON)."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import Parametre
from app.auth.schemas import ParametresIn, ParametresOut
from app.bases import utcnow
from app.core.errors import ErreurMetier
from app.core.journal import Operateur, differences

DEFAUTS: dict[str, Any] = {
    "inactivite_minutes": 30,
    "verrou_echecs": 5,
    "verrou_fenetre_minutes": 15,
    "verrou_duree_minutes": 5,
    "sauvegarde_auto": True,
    "sauvegarde_intervalle_heures": 24,
    "sauvegarde_retention": 30,
    "destination_externe": "",
    "seuil_renouvellement_ans": 5,
    "nom_organisation": "Gabon Télévision",
}

# Clés techniques (non modifiables depuis l'écran Paramètres)
INTERNES = ("derniere_heure_vue", "horloge_alerte", "derniere_sauvegarde_auto", "etat_copie_externe")


def lire(db: Session, cle: str) -> Any:
    ligne = db.get(Parametre, cle)
    if ligne is None:
        return DEFAUTS.get(cle)
    try:
        return json.loads(ligne.valeur)
    except ValueError:
        return DEFAUTS.get(cle)


def ecrire(db: Session, cle: str, valeur: Any) -> None:
    """Ajoute la valeur à la session courante (validation par l'appelant)."""
    ligne = db.get(Parametre, cle)
    brut = json.dumps(valeur, ensure_ascii=False)
    if ligne is None:
        db.add(Parametre(cle=cle, valeur=brut, modifie_le=utcnow()))
    else:
        ligne.valeur = brut
        ligne.modifie_le = utcnow()


def entier(db: Session, cle: str) -> int:
    valeur = lire(db, cle)
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return int(DEFAUTS[cle])


def tous(db: Session) -> ParametresOut:
    valeurs = {cle: lire(db, cle) for cle in DEFAUTS}
    return ParametresOut.model_validate(valeurs)


def modifier(db: Session, data: ParametresIn, operateur: Operateur) -> ParametresOut:
    from app.auth.services.journal import journaliser

    champs = data.model_dump(exclude_unset=True, exclude_none=True)
    if "destination_externe" in champs:
        champs["destination_externe"] = str(champs["destination_externe"]).strip()
    if "nom_organisation" in champs:
        champs["nom_organisation"] = str(champs["nom_organisation"]).strip()
        if not champs["nom_organisation"]:
            raise ErreurMetier("Le nom de l'organisation est obligatoire.")
    avant = {cle: lire(db, cle) for cle in champs}
    for cle, valeur in champs.items():
        ecrire(db, cle, valeur)
    modifs = differences(avant, champs)
    if modifs:
        journaliser(db, operateur, "PARAMETRES_MODIFIES", "parametres", None, modifs)
    db.commit()
    return tous(db)


def tous_bruts(db: Session) -> dict[str, Any]:
    return {p.cle: json.loads(p.valeur) for p in db.scalars(select(Parametre))}
