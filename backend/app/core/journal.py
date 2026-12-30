"""Journal d'activité commun aux quatre bases.

Chaque base a sa propre table `journal` (même colonnes, via `JournalMixin`). `ecrire()` ajoute la ligne
à la session courante sans valider : elle est enregistrée dans la même transaction que l'action
(pas de trace d'une action annulée, pas d'action sans trace).
"""
from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any, Protocol

from sqlalchemy import Integer, String, Text, func, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.bases import UTCDateTime, utcnow
from app.core.errors import ErreurMetier


class Operateur(Protocol):
    """Qui agit : le compte connecté (CompteCourant) ou un modèle Compte."""

    @property
    def id(self) -> int: ...

    @property
    def nom_complet(self) -> str: ...


class JournalMixin:
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    date: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, index=True)
    # Identifiant du compte dans la base Auth (pas de clé étrangère entre bases) et nom recopié
    utilisateur_id: Mapped[int | None] = mapped_column(Integer)
    utilisateur_nom: Mapped[str | None] = mapped_column(String(150))
    action: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    entite: Mapped[str | None] = mapped_column(String(30))
    entite_id: Mapped[str | None] = mapped_column(String(100))
    details: Mapped[str | None] = mapped_column(Text)


def texte(valeur: Any) -> Any:
    """Rend une valeur sérialisable en JSON (dates, montants…)."""
    if isinstance(valeur, (str, int, float, bool)) or valeur is None:
        return valeur
    return str(valeur)


def ecrire(
    db: Session,
    modele: type[JournalMixin],
    operateur: Operateur | None,
    action: str,
    entite: str | None = None,
    entite_id: int | str | None = None,
    details: dict[str, Any] | None = None,
    *,
    nom: str | None = None,
) -> None:
    db.add(
        modele(
            utilisateur_id=operateur.id if operateur is not None else None,
            utilisateur_nom=operateur.nom_complet if operateur is not None else nom,
            action=action,
            entite=entite,
            entite_id=str(entite_id) if entite_id is not None else None,
            details=json.dumps({k: texte(v) for k, v in details.items()}, ensure_ascii=False) if details else None,
        )
    )


def differences(avant: dict[str, Any], apres: dict[str, Any]) -> dict[str, Any]:
    """Champs modifiés : {champ: "ancien → nouveau"}."""
    return {
        cle: f"{texte(avant.get(cle)) if avant.get(cle) is not None else '∅'} → "
        f"{texte(valeur) if valeur is not None else '∅'}"
        for cle, valeur in apres.items()
        if avant.get(cle) != valeur
    }


def lire_details(brut: str | None) -> dict[str, Any] | None:
    if not brut:
        return None
    try:
        charge = json.loads(brut)
    except ValueError:
        return {"texte": brut}
    return charge if isinstance(charge, dict) else {"valeur": charge}


def requete(
    modele: type[JournalMixin],
    *,
    debut: datetime | None = None,
    fin: datetime | None = None,
    utilisateur_id: int | None = None,
    action: str | None = None,
    entite: str | None = None,
    q: str | None = None,
):  # type: ignore[no-untyped-def]
    req = select(modele)
    if debut is not None:
        req = req.where(modele.date >= debut)
    if fin is not None:
        req = req.where(modele.date < fin)
    if utilisateur_id is not None:
        req = req.where(modele.utilisateur_id == utilisateur_id)
    if action:
        req = req.where(modele.action == action)
    if entite:
        req = req.where(modele.entite == entite)
    if q and q.strip():
        motif = f"%{q.strip().lower()}%"
        req = req.where(
            or_(
                func.lower(modele.details).like(motif),
                func.lower(modele.utilisateur_nom).like(motif),
                func.lower(modele.entite_id).like(motif),
            )
        )
    return req.order_by(modele.date.desc(), modele.id.desc())


def verifier_periode(date_debut: date | None, date_fin: date | None) -> None:
    if date_debut and date_fin and date_debut > date_fin:
        raise ErreurMetier("La date de début doit précéder la date de fin.")
