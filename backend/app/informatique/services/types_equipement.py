"""Types d'équipement (et préfixes des séries d'identifiants)."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur, differences
from app.informatique.models import Equipement, TypeEquipement
from app.informatique.schemas import TypeEquipementIn, TypeEquipementOut, TypeEquipementUpdate
from app.informatique.services.journal import journaliser
from app.informatique.services.references import normaliser_prefixe


def _nombres(db: Session) -> dict[int, int]:
    return dict(db.execute(select(Equipement.type_id, func.count()).group_by(Equipement.type_id)).all())


def vers_out(t: TypeEquipement, nb: int = 0) -> TypeEquipementOut:
    return TypeEquipementOut(id=t.id, nom=t.nom, prefixe=t.prefixe, description=t.description, actif=t.actif,
                             nb_equipements=nb)


def lister(db: Session) -> list[TypeEquipementOut]:
    nombres = _nombres(db)
    return [vers_out(t, nombres.get(t.id, 0)) for t in db.scalars(select(TypeEquipement).order_by(TypeEquipement.nom))]


def get(db: Session, type_id: int) -> TypeEquipement:
    t = db.get(TypeEquipement, type_id)
    if t is None:
        raise Introuvable("Type d'équipement introuvable.")
    return t


def _verifier(db: Session, nom: str | None, prefixe: str | None, exclure: int | None = None) -> None:
    if nom is not None:
        req = select(TypeEquipement.id).where(func.lower(TypeEquipement.nom) == nom.lower())
        if exclure is not None:
            req = req.where(TypeEquipement.id != exclure)
        if db.scalar(req) is not None:
            raise ErreurMetier("Un type porte déjà ce nom.")
    if prefixe is not None:
        req = select(TypeEquipement.id).where(TypeEquipement.prefixe == prefixe)
        if exclure is not None:
            req = req.where(TypeEquipement.id != exclure)
        if db.scalar(req) is not None:
            raise ErreurMetier(f"Le préfixe {prefixe} est déjà utilisé par un autre type.")


def _prefixe_propose(db: Session, nom: str) -> str:
    import re
    import unicodedata

    lettres = re.sub(r"[^A-Z0-9]", "", unicodedata.normalize("NFD", nom).encode("ascii", "ignore").decode().upper())
    base = (lettres or "EQP")[:3].ljust(3, "X")
    existants = set(db.scalars(select(TypeEquipement.prefixe)))
    if base not in existants:
        return base
    for i in range(2, 1000):
        if (candidat := f"{base}{i}"[:6]) not in existants:
            return candidat
    raise ErreurMetier("Impossible de proposer un préfixe unique : indiquez-le.")


def creer(db: Session, data: TypeEquipementIn, operateur: Operateur | None) -> TypeEquipementOut:
    prefixe = normaliser_prefixe(data.prefixe) if data.prefixe else _prefixe_propose(db, data.nom)
    _verifier(db, data.nom, prefixe)
    t = TypeEquipement(nom=data.nom, prefixe=prefixe, description=data.description, actif=data.actif)
    db.add(t)
    db.flush()
    journaliser(db, operateur, "TYPE_CREE", "type", t.id, {"nom": t.nom, "prefixe": t.prefixe})
    db.commit()
    return vers_out(t)


def modifier(db: Session, type_id: int, data: TypeEquipementUpdate, operateur: Operateur | None) -> TypeEquipementOut:
    t = get(db, type_id)
    champs = data.model_dump(exclude_unset=True)
    if "prefixe" in champs:
        if not champs["prefixe"]:
            raise ErreurMetier("Le préfixe est obligatoire.")
        champs["prefixe"] = normaliser_prefixe(champs["prefixe"])
    if "nom" in champs and not champs["nom"]:
        raise ErreurMetier("Le nom est obligatoire.")
    _verifier(db, champs.get("nom"), champs.get("prefixe"), exclure=t.id)
    avant = {k: getattr(t, k) for k in champs}
    for cle, valeur in champs.items():
        setattr(t, cle, valeur)
    modifs = differences(avant, champs)
    if modifs:
        # Les identifiants déjà attribués ne changent pas : seule la série des nouveaux suit le préfixe.
        journaliser(db, operateur, "TYPE_MODIFIE", "type", t.id, modifs)
    db.commit()
    return vers_out(t, _nombres(db).get(t.id, 0))
