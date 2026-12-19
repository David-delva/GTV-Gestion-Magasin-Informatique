"""Historique des mouvements d'équipements (chaque changement de situation)."""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.commun import debut_jour_utc, fin_jour_utc, paginer
from app.core.journal import Operateur
from app.informatique.models import Equipement, MouvementInfo
from app.informatique.schemas import MouvementOut

LIBELLES: dict[str, str] = {
    "entree": "Entrée dans le parc",
    "affectation": "Affectation",
    "transfert": "Transfert",
    "retour": "Retour",
    "mise_en_reserve": "Mise en réserve",
    "pret": "Prêt temporaire",
    "fin_pret": "Fin de prêt",
    "maintenance": "Mise en maintenance",
    "fin_maintenance": "Fin de maintenance",
    "reforme": "Réforme",
}


def enregistrer(
    db: Session,
    equipement: Equipement,
    type_: str,
    operateur: Operateur | None,
    *,
    etat_avant: str | None,
    motif: str | None = None,
    agent_nom: str | None = None,
    affectation_id: int | None = None,
    intervention_id: int | None = None,
) -> MouvementInfo:
    """Ajoute un mouvement (sans valider) ; à appeler après la mise à jour de l'équipement."""
    m = MouvementInfo(
        equipement_id=equipement.id, type=type_, etat_avant=etat_avant, etat_apres=equipement.etat,
        agent_nom=agent_nom, service=equipement.service, emplacement=equipement.emplacement, motif=motif,
        operateur_id=operateur.id if operateur else None,
        operateur_nom=operateur.nom_complet if operateur else "Système",
        affectation_id=affectation_id, intervention_id=intervention_id,
    )
    db.add(m)
    return m


def vers_out(m: MouvementInfo) -> MouvementOut:
    return MouvementOut(
        id=m.id, equipement_id=m.equipement_id, equipement_identifiant=m.equipement.identifiant, type=m.type,
        libelle=LIBELLES.get(m.type, m.type), date=m.date, etat_avant=m.etat_avant, etat_apres=m.etat_apres,
        agent_nom=m.agent_nom, service=m.service, emplacement=m.emplacement, motif=m.motif,
        operateur_nom=m.operateur_nom,
    )


def lister(
    db: Session, *, equipement_id: int | None = None, type_: str | None = None,
    date_debut: date | None = None, date_fin: date | None = None, page: int = 1, page_size: int = 50,
) -> tuple[list[MouvementOut], int, int, int]:
    requete = select(MouvementInfo)
    if equipement_id is not None:
        requete = requete.where(MouvementInfo.equipement_id == equipement_id)
    if type_:
        requete = requete.where(MouvementInfo.type == type_)
    if date_debut:
        requete = requete.where(MouvementInfo.date >= debut_jour_utc(date_debut))
    if date_fin:
        requete = requete.where(MouvementInfo.date < fin_jour_utc(date_fin))
    requete = requete.order_by(MouvementInfo.date.desc(), MouvementInfo.id.desc())
    items, total, page, page_size = paginer(db, requete, page, page_size)
    return [vers_out(m) for m in items], total, page, page_size
