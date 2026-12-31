"""Journaux consolidés : sécurité (Auth), Magasin, Informatique et RH, triés par date.

Chaque base garde son journal ; la vue consolidée les lit tous et fusionne les résultats.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import JournalSecurite
from app.auth.schemas import ActionJournal, JournalOut
from app.auth.services.journal import LIBELLES as LIBELLES_SECURITE
from app.core import journal as commun
from app.core.commun import debut_jour_utc, fin_jour_utc, normaliser_pagination
from app.informatique.models import Journal as JournalInformatique
from app.informatique.services.journal import LIBELLES_ACTIONS as LIBELLES_INFORMATIQUE
from app.magasin.models import Journal as JournalMagasin
from app.magasin.services.journal import LIBELLES_ACTIONS as LIBELLES_MAGASIN
from app.rh.models import Journal as JournalRh
from app.rh.services.journal import LIBELLES_ACTIONS as LIBELLES_RH

SECTEURS = {
    "securite": (JournalSecurite, LIBELLES_SECURITE),
    "magasin": (JournalMagasin, LIBELLES_MAGASIN),
    "informatique": (JournalInformatique, LIBELLES_INFORMATIQUE),
    "rh": (JournalRh, LIBELLES_RH),
}


def actions() -> list[ActionJournal]:
    return [ActionJournal(code=code, libelle=libelle, secteur=secteur)  # type: ignore[arg-type]
            for secteur, (_, libelles) in SECTEURS.items() for code, libelle in libelles.items()]


def lister(
    sessions: dict[str, Session],
    *,
    secteur: str | None = None,
    date_debut: date | None = None,
    date_fin: date | None = None,
    utilisateur_id: int | None = None,
    action: str | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[JournalOut], int, int, int]:
    commun.verifier_periode(date_debut, date_fin)
    page, page_size = normaliser_pagination(page, page_size)
    besoin = page * page_size
    lignes: list[JournalOut] = []
    total = 0
    for nom, (modele, libelles) in SECTEURS.items():
        if secteur and secteur != nom:
            continue
        db = sessions[nom]
        requete = commun.requete(
            modele, debut=debut_jour_utc(date_debut) if date_debut else None,
            fin=fin_jour_utc(date_fin) if date_fin else None, utilisateur_id=utilisateur_id, action=action, q=q,
        )
        total += db.scalar(select(func.count()).select_from(requete.order_by(None).subquery())) or 0
        for j in db.scalars(requete.limit(besoin)):
            lignes.append(JournalOut(
                id=j.id, secteur=nom, date=j.date, utilisateur_id=j.utilisateur_id,  # type: ignore[arg-type]
                utilisateur_nom=j.utilisateur_nom, action=j.action, libelle=libelles.get(j.action, j.action),
                entite=j.entite, entite_id=j.entite_id, details=commun.lire_details(j.details),
            ))
    lignes.sort(key=lambda x: (x.date, x.id), reverse=True)
    debut = (page - 1) * page_size
    return lignes[debut:debut + page_size], total, page, page_size
