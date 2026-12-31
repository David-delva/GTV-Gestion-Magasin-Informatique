"""Emprunteurs : personnes ou services qui empruntent du matériel (sans compte de connexion)."""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.config import dossier_photos_emprunteurs
from app.core import photos
from app.core.commun import paginer
from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur
from app.magasin.models import Emprunteur, Mouvement
from app.magasin.schemas import EmprunteurCreate, EmprunteurOut, EmprunteurUpdate
from app.magasin.services.journal import differences, journaliser
from app.magasin.services.mouvements import condition_en_cours
from app.core.commun import appliquer_tri


def vers_out(e: Emprunteur) -> EmprunteurOut:
    return EmprunteurOut.model_validate(e)


def _get(db: Session, emprunteur_id: int) -> Emprunteur:
    e = db.get(Emprunteur, emprunteur_id)
    if e is None:
        raise Introuvable("Emprunteur introuvable.")
    return e


def get(db: Session, emprunteur_id: int) -> EmprunteurOut:
    return vers_out(_get(db, emprunteur_id))


COLONNES_TRI = {
    "nom_complet": func.lower(Emprunteur.nom_complet),
    "service": func.lower(Emprunteur.service),
    "email": func.lower(Emprunteur.email),
    "telephone": Emprunteur.telephone,
    "actif": Emprunteur.actif,
}


def lister(
    db: Session,
    *,
    actif: bool | None = None,
    q: str | None = None,
    service: str | None = None,
    tri: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[EmprunteurOut], int, int, int]:
    requete = select(Emprunteur)
    if actif is not None:
        requete = requete.where(Emprunteur.actif == actif)
    if service:
        requete = requete.where(func.lower(Emprunteur.service) == service.strip().lower())
    if q and q.strip():
        motif = f"%{q.strip().lower()}%"
        requete = requete.where(
            or_(
                func.lower(Emprunteur.nom_complet).like(motif),
                func.lower(Emprunteur.email).like(motif),
                func.lower(Emprunteur.service).like(motif),
                func.lower(Emprunteur.telephone).like(motif),
            )
        )
    requete = appliquer_tri(requete.order_by(Emprunteur.nom_complet.asc(), Emprunteur.id.asc()), tri, COLONNES_TRI)
    items, total, page, page_size = paginer(db, requete, page, page_size)
    return [vers_out(e) for e in items], total, page, page_size


def creer(db: Session, data: EmprunteurCreate, operateur: Operateur) -> EmprunteurOut:
    e = Emprunteur(**data.model_dump())
    db.add(e)
    db.flush()
    journaliser(db, operateur, "EMPRUNTEUR_CREE", "emprunteur", e.id, {"nom": e.nom_complet, "service": e.service})
    db.commit()
    db.refresh(e)
    return vers_out(e)


def modifier(db: Session, emprunteur_id: int, data: EmprunteurUpdate, operateur: Operateur) -> EmprunteurOut:
    e = _get(db, emprunteur_id)
    champs = data.model_dump(exclude_unset=True)
    if "nom_complet" in champs and champs["nom_complet"] is None:
        raise ErreurMetier("Le nom complet est obligatoire.")
    if "actif" in champs and champs["actif"] is None:
        del champs["actif"]
    if champs.get("actif") is False and e.actif:
        en_cours = db.scalar(
            select(func.count(Mouvement.id)).where(Mouvement.emprunteur_id == e.id, condition_en_cours())
        ) or 0
        if en_cours:
            raise ErreurMetier(
                f"Cet emprunteur a encore {en_cours} prêt(s) en cours : enregistrez d'abord leur retour."
            )
    avant = {c: getattr(e, c) for c in champs}
    for cle, valeur in champs.items():
        setattr(e, cle, valeur)
    modifs = differences(avant, champs)
    if modifs:
        journaliser(db, operateur, "EMPRUNTEUR_MODIFIE", "emprunteur", e.id, {"nom": e.nom_complet, **modifs})
    db.commit()
    db.refresh(e)
    return vers_out(e)


# ---------- Photo ----------
def _dossier(emprunteur_id: int) -> Path:
    return dossier_photos_emprunteurs() / str(emprunteur_id)


def photo(db: Session, emprunteur_id: int) -> bytes:
    e = _get(db, emprunteur_id)
    return photos.lire(e, _dossier(e.id))


def enregistrer_photo(db: Session, emprunteur_id: int, donnees: bytes, operateur: Operateur) -> EmprunteurOut:
    e = _get(db, emprunteur_id)
    photos.poser(db, e, _dossier(e.id), donnees,
                 lambda: journaliser(db, operateur, "PHOTO_AJOUTEE", "emprunteur", e.id, {"nom": e.nom_complet}))
    db.refresh(e)
    return vers_out(e)


def retirer_photo(db: Session, emprunteur_id: int, operateur: Operateur) -> None:
    e = _get(db, emprunteur_id)
    photos.enlever(db, e, _dossier(e.id),
                   lambda: journaliser(db, operateur, "PHOTO_SUPPRIMEE", "emprunteur", e.id, {"nom": e.nom_complet}))
