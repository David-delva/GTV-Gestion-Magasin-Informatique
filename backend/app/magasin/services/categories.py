"""Gestion des catégories."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.journal import Operateur
from app.core.errors import ErreurMetier, Introuvable
from app.magasin.models import Categorie, Materiel
from app.magasin.schemas import CategorieIn, CategorieOut
from app.magasin.services import references as refs
from app.magasin.services.journal import differences, journaliser


def _vers_out(db: Session, cat: Categorie) -> CategorieOut:
    nb = db.scalar(select(func.count(Materiel.id)).where(Materiel.categorie_id == cat.id)) or 0
    return CategorieOut(id=cat.id, nom=cat.nom, description=cat.description, prefixe=cat.prefixe, nb_materiels=nb)


def lister(db: Session) -> list[CategorieOut]:
    comptes: dict[int | None, int] = {
        cid: nb
        for cid, nb in db.execute(
            select(Materiel.categorie_id, func.count(Materiel.id)).group_by(Materiel.categorie_id)
        )
    }
    return [
        CategorieOut(
            id=c.id, nom=c.nom, description=c.description, prefixe=c.prefixe, nb_materiels=comptes.get(c.id, 0)
        )
        for c in db.scalars(select(Categorie).order_by(Categorie.nom))
    ]


def _get(db: Session, categorie_id: int) -> Categorie:
    cat = db.get(Categorie, categorie_id)
    if cat is None:
        raise Introuvable("Catégorie introuvable.")
    return cat


def _verifier_nom_unique(db: Session, nom: str, exclure_id: int | None = None) -> None:
    requete = select(Categorie.id).where(func.lower(Categorie.nom) == nom.lower())
    if exclure_id is not None:
        requete = requete.where(Categorie.id != exclure_id)
    if db.scalar(requete) is not None:
        raise ErreurMetier(f"Une catégorie nommée « {nom} » existe déjà.")


def _verifier_prefixe(db: Session, prefixe: str, exclure_id: int | None = None) -> str:
    p = refs.normaliser_prefixe(prefixe)
    if p in refs.prefixes_existants(db, exclure_id):
        raise ErreurMetier(f"Le préfixe « {p} » est déjà utilisé par une autre catégorie.")
    return p


def creer(db: Session, data: CategorieIn, operateur: Operateur | None = None) -> CategorieOut:
    _verifier_nom_unique(db, data.nom)
    prefixe = (
        _verifier_prefixe(db, data.prefixe)
        if data.prefixe
        else refs.proposer_prefixe(data.nom, refs.prefixes_existants(db))
    )
    cat = Categorie(nom=data.nom, description=data.description, prefixe=prefixe)
    db.add(cat)
    db.flush()
    journaliser(db, operateur, "CATEGORIE_CREEE", "categorie", cat.id, {"nom": cat.nom, "prefixe": cat.prefixe})
    db.commit()
    return _vers_out(db, cat)


def modifier(db: Session, categorie_id: int, data: CategorieIn, operateur: Operateur | None = None) -> CategorieOut:
    cat = _get(db, categorie_id)
    avant = {"nom": cat.nom, "description": cat.description, "prefixe": cat.prefixe}
    _verifier_nom_unique(db, data.nom, exclure_id=cat.id)
    if data.prefixe and data.prefixe.upper() != cat.prefixe:
        # Les références déjà attribuées ne changent pas : seule la suite de la série utilise le nouveau préfixe.
        cat.prefixe = _verifier_prefixe(db, data.prefixe, exclure_id=cat.id)
    cat.nom = data.nom
    cat.description = data.description
    modifs = differences(avant, {"nom": cat.nom, "description": cat.description, "prefixe": cat.prefixe})
    if modifs:
        journaliser(db, operateur, "CATEGORIE_MODIFIEE", "categorie", cat.id, modifs)
    db.commit()
    return _vers_out(db, cat)


def supprimer(db: Session, categorie_id: int, operateur: Operateur | None = None) -> None:
    cat = _get(db, categorie_id)
    nb = db.scalar(select(func.count(Materiel.id)).where(Materiel.categorie_id == cat.id)) or 0
    if nb:
        raise ErreurMetier(f"Impossible de supprimer cette catégorie : {nb} matériel(s) y sont rattachés.")
    journaliser(db, operateur, "CATEGORIE_SUPPRIMEE", "categorie", cat.id, {"nom": cat.nom})
    db.delete(cat)
    db.commit()
