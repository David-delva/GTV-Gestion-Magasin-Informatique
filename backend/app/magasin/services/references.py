"""Séries de références par catégorie (GTV-<PRÉFIXE>-<n°>) et codes-barres EAN-13 internes."""
from __future__ import annotations

import re
import unicodedata

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.journal import Operateur
from app.core.errors import ErreurMetier, Introuvable
from app.magasin.models import Categorie, Materiel

PREFIXE_REFERENCE = "GTV"
PREFIXE_SANS_CATEGORIE = "GEN"
LARGEUR_NUMERO = 3
FORMAT_PREFIXE = re.compile(r"^[A-Z0-9]{2,6}$")

# Préfixes des catégories standard (cohérents avec les références de démonstration)
PREFIXES_DEFAUT: dict[str, str] = {
    "Caméras & optiques": "CAM",
    "Son & micros": "SON",
    "Éclairage": "ECL",
    "Vidéo & régie": "VID",
    "Informatique & stockage": "INF",
    "Machinerie & plateau": "MAC",
    "Outillage & maintenance": "OUT",
    "Transport & flight cases": "TRA",
    "Consommables": "CON",
}

# EAN-13 « usage interne » : le préfixe GS1 20 est réservé à la circulation restreinte.
PREFIXE_EAN_INTERNE = "20"


# ---------------------------------------------------------------- préfixes
def _lettres(nom: str) -> str:
    sans_accents = unicodedata.normalize("NFD", nom).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Za-z0-9]", "", sans_accents).upper()


def proposer_prefixe(nom: str, existants: set[str]) -> str:
    """Préfixe de 3 caractères tiré du nom, rendu unique par un suffixe numérique si besoin."""
    if nom in PREFIXES_DEFAUT and PREFIXES_DEFAUT[nom] not in existants:
        return PREFIXES_DEFAUT[nom]
    base = (_lettres(nom) or "CAT")[:3].ljust(3, "X")
    if base not in existants and base != PREFIXE_SANS_CATEGORIE:
        return base
    for i in range(2, 1000):
        candidat = f"{base[:3]}{i}"[:6]
        if candidat not in existants:
            return candidat
    raise ErreurMetier("Impossible de générer un préfixe unique pour cette catégorie.")


def normaliser_prefixe(prefixe: str) -> str:
    p = prefixe.strip().upper()
    if not FORMAT_PREFIXE.match(p):
        raise ErreurMetier("Le préfixe doit contenir 2 à 6 lettres majuscules ou chiffres (ex. CAM).")
    if p == PREFIXE_SANS_CATEGORIE:
        raise ErreurMetier(f"Le préfixe {PREFIXE_SANS_CATEGORIE} est réservé au matériel sans catégorie.")
    return p


def prefixes_existants(db: Session, exclure_id: int | None = None) -> set[str]:
    requete = select(Categorie.prefixe).where(Categorie.prefixe.is_not(None))
    if exclure_id is not None:
        requete = requete.where(Categorie.id != exclure_id)
    return {p for p in db.scalars(requete) if p}


def completer_prefixes(db: Session) -> None:
    """Attribue un préfixe aux catégories qui n'en ont pas (bases créées avant cette fonctionnalité)."""
    existants = prefixes_existants(db)
    for cat in db.scalars(select(Categorie).where(Categorie.prefixe.is_(None)).order_by(Categorie.id)):
        cat.prefixe = proposer_prefixe(cat.nom, existants)
        existants.add(cat.prefixe)
    db.commit()


# ---------------------------------------------------------------- références
def prefixe_pour(db: Session, categorie_id: int | None) -> str:
    if categorie_id is None:
        return PREFIXE_SANS_CATEGORIE
    cat = db.get(Categorie, categorie_id)
    if cat is None:
        raise ErreurMetier("Catégorie inexistante.")
    if not cat.prefixe:
        completer_prefixes(db)
        db.refresh(cat)
    assert cat.prefixe is not None
    return cat.prefixe


def prochaine_reference(db: Session, categorie_id: int | None) -> str:
    """Référence suivante de la série : GTV-<PRÉFIXE>-<max + 1>, sur 3 chiffres minimum."""
    prefixe = prefixe_pour(db, categorie_id)
    debut = f"{PREFIXE_REFERENCE}-{prefixe}-"
    motif = re.compile(rf"^{re.escape(debut)}(\d+)$", re.IGNORECASE)
    numeros = [
        int(m.group(1))
        for ref in db.scalars(select(Materiel.reference).where(func.upper(Materiel.reference).like(f"{debut}%")))
        if (m := motif.match(ref))
    ]
    suivant = max(numeros, default=0) + 1
    return f"{debut}{suivant:0{LARGEUR_NUMERO}d}"


def reference_existe(db: Session, reference: str, exclure_id: int | None = None) -> bool:
    requete = select(Materiel.id).where(func.lower(Materiel.reference) == reference.lower())
    if exclure_id is not None:
        requete = requete.where(Materiel.id != exclure_id)
    return db.scalar(requete) is not None


# ---------------------------------------------------------------- codes-barres
def chiffre_controle_ean13(douze_chiffres: str) -> str:
    total = sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(douze_chiffres))
    return str((10 - total % 10) % 10)


def ean13_valide(code: str) -> bool:
    return bool(re.fullmatch(r"\d{13}", code)) and chiffre_controle_ean13(code[:12]) == code[12]


def ean13_interne(numero: int) -> str:
    corps = f"{PREFIXE_EAN_INTERNE}{numero:010d}"
    return corps + chiffre_controle_ean13(corps)


def _code_libre(db: Session, code: str) -> bool:
    return db.scalar(select(Materiel.id).where(func.lower(Materiel.code_barre) == code.lower())) is None


def generer_code_barre(db: Session, materiel: Materiel) -> str:
    """Code EAN-13 interne dérivé de l'identifiant du matériel (unique ; décalé en cas de conflit)."""
    numero = materiel.id
    for _ in range(100):
        code = ean13_interne(numero)
        if _code_libre(db, code):
            return code
        numero += 1_000_000_000 // 10  # saute dans une autre plage
        numero %= 10_000_000_000
    raise ErreurMetier("Impossible de générer un code-barre unique.")


def attribuer_code_barre(db: Session, materiel_id: int, operateur: Operateur | None = None) -> Materiel:
    from app.magasin.services.journal import journaliser

    m = db.get(Materiel, materiel_id)
    if m is None:
        raise Introuvable("Matériel introuvable.")
    if m.code_barre:
        raise ErreurMetier("Ce matériel a déjà un code-barre.")
    m.code_barre = generer_code_barre(db, m)
    journaliser(db, operateur, "CODE_BARRE_GENERE", "materiel", m.id, {"reference": m.reference, "code_barre": m.code_barre})
    db.commit()
    db.refresh(m)
    return m
