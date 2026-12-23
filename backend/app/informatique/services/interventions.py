"""Demandes d'intervention et maintenance.

Une intervention peut immobiliser l'équipement (état en_maintenance) ; son état d'avant est mémorisé et
rétabli à la clôture (réparé) ou à l'annulation. Un équipement irréparable est réformé.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.bases import utcnow
from app.core.commun import debut_jour_utc, fin_jour_utc, fuseau_local, paginer
from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur, differences
from app.informatique.models import STATUTS_OUVERTS, Equipement, Intervention
from app.informatique.schemas import (
    AnnulationIn,
    ClotureInterventionIn,
    InterventionCreate,
    InterventionOut,
    InterventionUpdate,
)
from app.informatique.services import affectations, equipements, mouvements
from app.informatique.services.journal import journaliser
from app.core.commun import appliquer_tri


def _duree(i: Intervention) -> float | None:
    if i.date_fin is None:
        return None
    return round((i.date_fin - (i.date_debut or i.date_demande)).total_seconds() / 3600, 1)


def vers_out(i: Intervention) -> InterventionOut:
    return InterventionOut(
        id=i.id, numero=i.numero, equipement_id=i.equipement_id, equipement_identifiant=i.equipement.identifiant,
        equipement_designation=equipements.designation(i.equipement), type=i.type,  # type: ignore[arg-type]
        priorite=i.priorite, statut=i.statut, date_demande=i.date_demande,  # type: ignore[arg-type]
        demandeur=i.demandeur, description=i.description, diagnostic=i.diagnostic, actions=i.actions,
        pieces=i.pieces, technicien_nom=i.technicien_nom, prestataire=i.prestataire, date_debut=i.date_debut,
        date_fin=i.date_fin, duree_heures=_duree(i), cout=i.cout, immobilise=i.immobilise, resultat=i.resultat,
        cree_par=i.cree_par,
    )


def get(db: Session, intervention_id: int) -> Intervention:
    i = db.get(Intervention, intervention_id)
    if i is None:
        raise Introuvable("Intervention introuvable.")
    return i


COLONNES_TRI = {
    "numero": Intervention.numero,
    "date_demande": Intervention.date_demande,
    "statut": Intervention.statut,
    "priorite": Intervention.priorite,
    "type": Intervention.type,
    "equipement": Equipement.identifiant,
    "technicien": func.lower(Intervention.technicien_nom),
    "demandeur": func.lower(Intervention.demandeur),
    "cout": Intervention.cout,
}


def lister(
    db: Session, *, statut: str | None = None, ouvertes: bool | None = None, equipement_id: int | None = None,
    type_: str | None = None, priorite: str | None = None, q: str | None = None,
    date_debut: date | None = None, date_fin: date | None = None, tri: str | None = None, page: int = 1,
    page_size: int = 50,
) -> tuple[list[InterventionOut], int, int, int]:
    requete = select(Intervention).join(Equipement, Intervention.equipement_id == Equipement.id)
    if statut:
        requete = requete.where(Intervention.statut == statut)
    if ouvertes is True:
        requete = requete.where(Intervention.statut.in_(STATUTS_OUVERTS))
    elif ouvertes is False:
        requete = requete.where(Intervention.statut.not_in(STATUTS_OUVERTS))
    if equipement_id is not None:
        requete = requete.where(Intervention.equipement_id == equipement_id)
    if type_:
        requete = requete.where(Intervention.type == type_)
    if priorite:
        requete = requete.where(Intervention.priorite == priorite)
    if date_debut:
        requete = requete.where(Intervention.date_demande >= debut_jour_utc(date_debut))
    if date_fin:
        requete = requete.where(Intervention.date_demande < fin_jour_utc(date_fin))
    if q and q.strip():
        motif = f"%{q.strip().lower()}%"
        requete = requete.where(or_(
            func.lower(Intervention.numero).like(motif), func.lower(Intervention.description).like(motif),
            func.lower(Equipement.identifiant).like(motif), func.lower(Intervention.demandeur).like(motif),
            func.lower(Intervention.technicien_nom).like(motif),
        ))
    requete = appliquer_tri(requete.order_by(Intervention.date_demande.desc(), Intervention.id.desc()), tri,
                            COLONNES_TRI)
    items, total, page, page_size = paginer(db, requete, page, page_size)
    return [vers_out(i) for i in items], total, page, page_size


def _numero(db: Session) -> str:
    annee = datetime.now(fuseau_local()).year
    debut = f"INT-{annee}-"
    derniers = db.scalars(select(Intervention.numero).where(Intervention.numero.like(f"{debut}%")))
    numeros = [int(n.rsplit("-", 1)[1]) for n in derniers if n.rsplit("-", 1)[1].isdigit()]
    return f"{debut}{max(numeros, default=0) + 1:04d}"


def creer(db: Session, data: InterventionCreate, operateur: Operateur | None) -> InterventionOut:
    e = equipements.get(db, data.equipement_id)
    if e.etat == "reforme":
        raise ErreurMetier("Cet équipement est réformé : aucune intervention n'est possible.")
    i = Intervention(
        numero=_numero(db), equipement_id=e.id, type=data.type, priorite=data.priorite, description=data.description,
        demandeur=data.demandeur, cree_par=operateur.nom_complet if operateur else None,
    )
    etat_avant = e.etat
    if data.immobiliser and e.etat != "en_maintenance":
        resultat = db.execute(
            update(Equipement).where(Equipement.id == e.id, Equipement.etat == etat_avant)
            .values(etat="en_maintenance", modifie_le=utcnow()).execution_options(synchronize_session=False)
        )
        if resultat.rowcount != 1:  # type: ignore[attr-defined]
            db.rollback()
            raise ErreurMetier("L'équipement vient de changer d'état. Rechargez la fiche puis réessayez.")
        i.immobilise = True
        i.etat_avant = etat_avant
    db.add(i)
    db.flush()
    db.expire(e)
    if i.immobilise:
        mouvements.enregistrer(db, e, "maintenance", operateur, etat_avant=etat_avant, motif=data.description,
                               intervention_id=i.id)
    journaliser(db, operateur, "INTERVENTION_CREEE", "intervention", i.numero, {
        "identifiant": e.identifiant, "type": data.type, "priorite": data.priorite, "immobilise": i.immobilise})
    db.commit()
    db.refresh(i)
    return vers_out(i)


def _verifier_ouverte(i: Intervention) -> None:
    if i.statut not in STATUTS_OUVERTS:
        raise ErreurMetier(f"L'intervention {i.numero} est déjà {'clôturée' if i.statut == 'terminee' else 'annulée'}.")


def modifier(db: Session, intervention_id: int, data: InterventionUpdate, operateur: Operateur | None) -> InterventionOut:
    i = get(db, intervention_id)
    _verifier_ouverte(i)
    champs = data.model_dump(exclude_unset=True)
    if champs.get("statut") is None:
        champs.pop("statut", None)
    if champs.get("priorite") is None:
        champs.pop("priorite", None)
    avant = {k: getattr(i, k) for k in champs}
    for cle, valeur in champs.items():
        setattr(i, cle, valeur)
    if i.statut != "ouverte" and i.date_debut is None:
        i.date_debut = utcnow()
        if not i.technicien_nom and operateur is not None:
            i.technicien_nom = operateur.nom_complet
    modifs = differences(avant, champs)
    if modifs:
        journaliser(db, operateur, "INTERVENTION_MODIFIEE", "intervention", i.numero, modifs)
    db.commit()
    db.refresh(i)
    return vers_out(i)


def _liberer(db: Session, i: Intervention, operateur: Operateur | None, motif: str) -> None:
    """Fin d'immobilisation : rend la main à une autre intervention ouverte ou rétablit l'état d'avant."""
    if not i.immobilise:
        return
    autre = db.scalar(select(Intervention).where(
        Intervention.equipement_id == i.equipement_id, Intervention.id != i.id,
        Intervention.statut.in_(STATUTS_OUVERTS)).order_by(Intervention.id).limit(1))
    if autre is not None:
        autre.immobilise = True
        autre.etat_avant = i.etat_avant
        i.immobilise = False
        return
    etat = i.etat_avant or "en_stock"
    resultat = db.execute(
        update(Equipement).where(Equipement.id == i.equipement_id, Equipement.etat == "en_maintenance")
        .values(etat=etat, modifie_le=utcnow()).execution_options(synchronize_session=False)
    )
    if resultat.rowcount != 1:  # type: ignore[attr-defined]
        db.rollback()
        raise ErreurMetier("L'équipement n'est plus en maintenance. Rechargez la fiche.")
    e = equipements.get(db, i.equipement_id)
    db.expire(e)
    mouvements.enregistrer(db, e, "fin_maintenance", operateur, etat_avant="en_maintenance", motif=motif,
                           intervention_id=i.id)


def cloturer(db: Session, intervention_id: int, data: ClotureInterventionIn, operateur: Operateur | None) -> InterventionOut:
    i = get(db, intervention_id)
    _verifier_ouverte(i)
    for champ in ("actions", "diagnostic", "pieces", "cout"):
        valeur = getattr(data, champ)
        if valeur is not None:
            setattr(i, champ, valeur)
    maintenant = utcnow()
    i.statut = "terminee"
    i.resultat = data.resultat
    i.date_debut = i.date_debut or i.date_demande
    i.date_fin = maintenant
    if not i.technicien_nom and operateur is not None:
        i.technicien_nom = operateur.nom_complet
    if data.resultat == "repare":
        _liberer(db, i, operateur, f"Intervention {i.numero} : réparé")
    else:
        autres = db.scalar(select(Intervention.numero).where(
            Intervention.equipement_id == i.equipement_id, Intervention.id != i.id,
            Intervention.statut.in_(STATUTS_OUVERTS)).limit(1))
        if autres:
            raise ErreurMetier(f"L'intervention {autres} est encore ouverte sur cet équipement : clôturez-la d'abord.")
        e = equipements.get(db, i.equipement_id)
        etat_avant = e.etat
        actuelle = affectations._cloturer_en_cours(db, e.id, operateur)
        e.etat = "reforme"
        e.agent_id = None
        i.immobilise = False
        db.flush()
        mouvements.enregistrer(db, e, "reforme", operateur, etat_avant=etat_avant,
                               motif=f"Irréparable (intervention {i.numero})",
                               affectation_id=actuelle.id if actuelle else None, intervention_id=i.id)
        journaliser(db, operateur, "REFORME", "equipement", e.id,
                    {"identifiant": e.identifiant, "motif": f"Irréparable (intervention {i.numero})"})
    journaliser(db, operateur, "INTERVENTION_CLOTUREE", "intervention", i.numero, {
        "identifiant": i.equipement.identifiant, "resultat": data.resultat, "cout": i.cout})
    db.commit()
    db.refresh(i)
    return vers_out(i)


def annuler(db: Session, intervention_id: int, data: AnnulationIn, operateur: Operateur | None) -> InterventionOut:
    i = get(db, intervention_id)
    _verifier_ouverte(i)
    i.statut = "annulee"
    i.date_fin = utcnow()
    _liberer(db, i, operateur, f"Intervention {i.numero} annulée")
    journaliser(db, operateur, "INTERVENTION_ANNULEE", "intervention", i.numero,
                {"identifiant": i.equipement.identifiant, "motif": data.motif})
    db.commit()
    db.refresh(i)
    return vers_out(i)
