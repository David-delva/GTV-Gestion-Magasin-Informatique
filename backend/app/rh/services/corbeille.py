"""Corbeille RH : éléments masqués, restaurables, ou supprimés définitivement après confirmation."""
from __future__ import annotations

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur
from app.rh.models import Agent, Contrat, Dirigeant, Document, Evenement, Service
from app.rh.schemas import ElementCorbeille
from app.rh.services import contrats as svc_contrats
from app.rh.services import direction as svc_direction
from app.rh.services import documents as svc_documents
from app.rh.services import photos as svc_photos
from app.rh.services.journal import journaliser

MOT_DE_CONFIRMATION = "SUPPRIMER"
MODELES: dict[str, type[Agent] | type[Contrat] | type[Document] | type[Dirigeant]] = {
    "agent": Agent, "contrat": Contrat, "document": Document, "dirigeant": Dirigeant,
}


def _libelle(type_: str, x) -> tuple[str, str | None]:  # type: ignore[no-untyped-def]
    if type_ == "agent":
        return x.nom_complet, x.matricule
    if type_ == "dirigeant":
        return x.nom, x.periode
    if type_ == "contrat":
        return f"{svc_contrats.LIBELLES_TYPE[x.type]} du {x.date_debut:%d/%m/%Y}", x.agent.nom_complet
    return x.titre, x.agent.nom_complet


def lister(db: Session) -> list[ElementCorbeille]:
    elements: list[ElementCorbeille] = []
    for type_, modele in MODELES.items():
        for x in db.scalars(select(modele).where(modele.supprime_le.is_not(None))).unique():
            libelle, detail = _libelle(type_, x)
            elements.append(ElementCorbeille(type=type_, id=x.id, libelle=libelle, detail=detail,  # type: ignore[arg-type]
                                             supprime_le=x.supprime_le, supprime_par=x.supprime_par))
    return sorted(elements, key=lambda e: e.supprime_le, reverse=True)


def _get(db: Session, type_: str, element_id: int):  # type: ignore[no-untyped-def]
    x = db.get(MODELES[type_], element_id)
    if x is None or x.supprime_le is None:
        raise Introuvable("Élément absent de la corbeille.")
    return x


def restaurer(db: Session, type_: str, element_id: int, operateur: Operateur) -> None:
    x = _get(db, type_, element_id)
    if type_ in ("contrat", "document") and x.agent.supprime_le is not None:
        raise ErreurMetier(f"Restaurez d'abord le dossier de {x.agent.nom_complet}.")
    if type_ == "contrat" and x.remplace_id is not None:
        concurrent = db.scalar(select(Contrat.id).where(
            Contrat.remplace_id == x.remplace_id, Contrat.supprime_le.is_(None)))
        if concurrent is not None:
            raise ErreurMetier("Le contrat précédent a été renouvelé entre-temps : restauration impossible.")
    x.supprime_le = None
    x.supprime_par = None
    libelle, _ = _libelle(type_, x)
    journaliser(db, operateur, "CORBEILLE_RESTAURATION", type_, x.id, {"element": libelle})
    db.commit()


def supprimer_definitivement(db: Session, type_: str, element_id: int, confirmation: str, operateur: Operateur) -> None:
    if confirmation.strip() != MOT_DE_CONFIRMATION:
        raise ErreurMetier(f"Saisissez {MOT_DE_CONFIRMATION} pour confirmer la suppression définitive.")
    x = _get(db, type_, element_id)
    libelle, detail = _libelle(type_, x)
    fichiers_a_effacer = []
    dossier_a_effacer = None
    portrait_a_effacer = x.id if type_ == "dirigeant" else None
    if type_ == "agent":
        db.execute(delete(Document).where(Document.agent_id == x.id))
        db.execute(delete(Contrat).where(Contrat.agent_id == x.id))
        db.execute(delete(Evenement).where(Evenement.agent_id == x.id))
        db.execute(update(Service).where(Service.chef_agent_id == x.id).values(chef_agent_id=None))
        # L'historique de la direction garde la personne, sans le lien (l'identifiant pourra resservir)
        db.execute(update(Dirigeant).where(Dirigeant.agent_id == x.id).values(agent_id=None))
        dossier_a_effacer = x.id
    elif type_ == "contrat":
        db.execute(update(Contrat).where(Contrat.remplace_id == x.id).values(remplace_id=x.remplace_id))
    elif type_ == "document":
        fichiers_a_effacer.append(svc_documents.chemin(x))
    db.expunge(x)
    db.execute(delete(MODELES[type_]).where(MODELES[type_].id == element_id))
    journaliser(db, operateur, "SUPPRESSION_DEFINITIVE", type_, element_id, {"element": libelle, "detail": detail})
    db.commit()
    # Fichiers effacés une fois la suppression enregistrée
    for fichier in fichiers_a_effacer:
        fichier.unlink(missing_ok=True)
    if dossier_a_effacer is not None:
        svc_documents.supprimer_dossier(dossier_a_effacer)
        svc_photos.supprimer_dossier(dossier_a_effacer)
    if portrait_a_effacer is not None:
        svc_direction.supprimer_dossier(portrait_a_effacer)
