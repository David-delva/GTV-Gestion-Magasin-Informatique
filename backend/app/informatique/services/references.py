"""Identifiants du parc (GTV-IT-<PRÉFIXE>-<n°>) et codes-barres EAN-13 internes (préfixe 21).

Le préfixe GS1 « 20 » est utilisé par le Magasin ; le parc informatique utilise « 21 » : un code scanné
désigne donc sans ambiguïté l'un ou l'autre secteur.
"""
from __future__ import annotations

import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ErreurMetier
from app.informatique.models import Equipement, TypeEquipement
from app.magasin.services.references import chiffre_controle_ean13, ean13_valide  # noqa: F401

PREFIXE_IDENTIFIANT = "GTV-IT"
LARGEUR_NUMERO = 3
PREFIXE_EAN_INFORMATIQUE = "21"
FORMAT_PREFIXE = re.compile(r"^[A-Z0-9]{2,6}$")


def normaliser_prefixe(prefixe: str) -> str:
    p = prefixe.strip().upper()
    if not FORMAT_PREFIXE.match(p):
        raise ErreurMetier("Le préfixe doit contenir 2 à 6 lettres majuscules ou chiffres (ex. PC).")
    return p


def prochain_identifiant(db: Session, type_id: int) -> str:
    """Identifiant suivant de la série du type : GTV-IT-<PRÉFIXE>-<max + 1> sur 3 chiffres minimum."""
    type_ = db.get(TypeEquipement, type_id)
    if type_ is None:
        raise ErreurMetier("Type d'équipement inexistant.")
    debut = f"{PREFIXE_IDENTIFIANT}-{type_.prefixe}-"
    motif = re.compile(rf"^{re.escape(debut)}(\d+)$")
    numeros = [
        int(m.group(1))
        for ident in db.scalars(select(Equipement.identifiant).where(Equipement.identifiant.like(f"{debut}%")))
        if (m := motif.match(ident))
    ]
    return f"{debut}{max(numeros, default=0) + 1:0{LARGEUR_NUMERO}d}"


def identifiant_existe(db: Session, identifiant: str, exclure_id: int | None = None) -> bool:
    requete = select(Equipement.id).where(func.upper(Equipement.identifiant) == identifiant.upper())
    if exclure_id is not None:
        requete = requete.where(Equipement.id != exclure_id)
    return db.scalar(requete) is not None


def ean13_informatique(numero: int) -> str:
    corps = f"{PREFIXE_EAN_INFORMATIQUE}{numero:010d}"
    return corps + chiffre_controle_ean13(corps)


def generer_code_barre(db: Session, equipement_id: int) -> str:
    numero = equipement_id
    for _ in range(100):
        code = ean13_informatique(numero)
        if db.scalar(select(Equipement.id).where(Equipement.code_barre == code)) is None:
            return code
        numero = (numero + 1_000_000_000 // 10) % 10_000_000_000
    raise ErreurMetier("Impossible de générer un code-barre unique.")
