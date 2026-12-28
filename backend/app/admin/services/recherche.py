"""Recherche globale (Ctrl+K) : matériel, emprunteurs, bons, réservations, équipements, agents, interventions,
logiciels, comptes. Chaque groupe n'est cherché que si le compte a le droit de le consulter."""
from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import CompteCourant

PAR_GROUPE = 5
LONGUEUR_MIN = 2
# Numéro d'un bon : tel qu'imprimé (S-000147), ou seulement 147, #147, « Bon n° 147 », BON-147
NUMERO_BON = re.compile(r"(?:bon\s*)?(?:n°\s*|#\s*)?(?:s\s*-?\s*|-\s*)?(\d{1,9})", re.IGNORECASE)


class Resultat(BaseModel):
    type: str
    id: int
    titre: str
    sous_titre: str | None = None
    badge: str | None = None


class Groupe(BaseModel):
    type: str
    libelle: str
    items: list[Resultat]


class RechercheOut(BaseModel):
    q: str
    groupes: list[Groupe]
    # Code-barres ou identifiant saisi exactement (douchette) : élément à ouvrir directement
    exact: Resultat | None = None


def _motif(q: str) -> str:
    return f"%{q.lower()}%"


def _commence(col: Any, q: str) -> Any:
    """Classement : correspondance exacte, puis début de chaîne, puis le reste."""
    bas = func.lower(col)
    return case((bas == q.lower(), 0), (bas.like(f"{q.lower()}%"), 1), else_=2)


# ---------- Magasin ----------
def _magasin(db: Session, q: str) -> tuple[list[Groupe], Resultat | None]:
    from app.magasin.models import Emprunteur, Materiel, Mouvement, Reservation
    from app.magasin.services.exports import LIBELLES_ETAT

    groupes: list[Groupe] = []
    m = _motif(q)
    exact = None
    trouve = db.scalars(select(Materiel).where(or_(Materiel.code_barre == q, func.lower(Materiel.reference) == q.lower()))
                        .limit(1)).first()
    if trouve:
        exact = Resultat(type="materiel", id=trouve.id, titre=trouve.reference, sous_titre=trouve.designation)
    materiels = db.scalars(
        select(Materiel).where(or_(
            func.lower(Materiel.reference).like(m), func.lower(Materiel.designation).like(m),
            func.lower(Materiel.code_barre).like(m), func.lower(Materiel.numero_serie).like(m),
            func.lower(Materiel.marque).like(m), func.lower(Materiel.modele).like(m),
        )).order_by(_commence(Materiel.reference, q), Materiel.reference).limit(PAR_GROUPE)
    ).unique().all()
    groupes.append(Groupe(type="materiel", libelle="Matériel", items=[
        Resultat(type="materiel", id=x.id, titre=f"{x.reference} · {x.designation}",
                 sous_titre=x.categorie.nom if x.categorie else None, badge=LIBELLES_ETAT.get(x.etat, x.etat))
        for x in materiels]))

    emprunteurs = db.scalars(
        select(Emprunteur).where(or_(
            func.lower(Emprunteur.nom_complet).like(m), func.lower(Emprunteur.service).like(m),
            func.lower(Emprunteur.telephone).like(m), func.lower(Emprunteur.email).like(m),
        )).order_by(_commence(Emprunteur.nom_complet, q), Emprunteur.nom_complet).limit(PAR_GROUPE)
    ).all()
    groupes.append(Groupe(type="emprunteur", libelle="Emprunteurs", items=[
        Resultat(type="emprunteur", id=x.id, titre=x.nom_complet, sous_titre=x.service,
                 badge=None if x.actif else "Désactivé") for x in emprunteurs]))

    numero = NUMERO_BON.fullmatch(q)
    if numero:
        bon = db.get(Mouvement, int(numero[1]))
        if bon is not None:
            groupes.append(Groupe(type="mouvement", libelle="Bons de sortie", items=[Resultat(
                type="mouvement", id=bon.id, titre=f"Bon n° S-{bon.id:06d} · {bon.materiel.reference}",
                sous_titre=bon.emprunteur.nom_complet,
                badge="Rendu" if bon.date_retour_effective else "En cours")]))

    reservations = db.scalars(
        select(Reservation).where(or_(
            func.lower(Reservation.numero).like(m), func.lower(Reservation.motif).like(m),
            Reservation.emprunteur_id.in_(select(Emprunteur.id).where(func.lower(Emprunteur.nom_complet).like(m))),
        )).order_by(Reservation.date_debut.desc()).limit(PAR_GROUPE)
    ).unique().all()
    from app.magasin.services.listes_pdf import LIBELLES_STATUT_RESERVATION
    from app.magasin.services.reservations import statut_calcule

    groupes.append(Groupe(type="reservation", libelle="Réservations", items=[
        Resultat(type="reservation", id=x.id, titre=f"{x.numero} · {x.motif}", sous_titre=x.emprunteur.nom_complet,
                 badge=LIBELLES_STATUT_RESERVATION.get(statut_calcule(x), x.statut)) for x in reservations]))
    return groupes, exact


# ---------- Informatique ----------
def _informatique(db: Session, q: str) -> tuple[list[Groupe], Resultat | None]:
    from app.informatique.models import Agent, Equipement, Intervention, Logiciel
    from app.informatique.services.equipements import designation
    from app.informatique.services.exports import LIBELLES_ETAT

    groupes: list[Groupe] = []
    m = _motif(q)
    exact = None
    trouve = db.scalars(select(Equipement).where(or_(
        Equipement.code_barre == q, func.lower(Equipement.identifiant) == q.lower(),
    )).limit(1)).first()
    if trouve:
        exact = Resultat(type="equipement", id=trouve.id, titre=trouve.identifiant, sous_titre=designation(trouve))
    equipements = db.scalars(
        select(Equipement).outerjoin(Agent, Agent.id == Equipement.agent_id).where(or_(
            func.lower(Equipement.identifiant).like(m), func.lower(Equipement.code_barre).like(m),
            func.lower(Equipement.numero_serie).like(m), func.lower(Equipement.marque).like(m),
            func.lower(Equipement.modele).like(m), func.lower(Agent.nom_complet).like(m),
        )).order_by(_commence(Equipement.identifiant, q), Equipement.identifiant).limit(PAR_GROUPE)
    ).unique().all()
    groupes.append(Groupe(type="equipement", libelle="Équipements", items=[
        Resultat(type="equipement", id=x.id, titre=f"{x.identifiant} · {designation(x)}",
                 sous_titre=x.agent.nom_complet if x.agent else x.service, badge=LIBELLES_ETAT.get(x.etat, x.etat))
        for x in equipements]))

    agents = db.scalars(select(Agent).where(or_(
        func.lower(Agent.nom_complet).like(m), func.lower(Agent.matricule).like(m), func.lower(Agent.service).like(m),
    )).order_by(_commence(Agent.nom_complet, q), Agent.nom_complet).limit(PAR_GROUPE)).all()
    groupes.append(Groupe(type="agent", libelle="Agents", items=[
        Resultat(type="agent", id=x.id, titre=x.nom_complet,
                 sous_titre=" · ".join(v for v in (x.fonction, x.service) if v) or None,
                 badge=None if x.actif else "Inactif") for x in agents]))

    interventions = db.scalars(select(Intervention).join(Equipement, Equipement.id == Intervention.equipement_id).where(or_(
        func.lower(Intervention.numero).like(m), func.lower(Intervention.description).like(m),
        func.lower(Equipement.identifiant).like(m),
    )).order_by(Intervention.date_demande.desc()).limit(PAR_GROUPE)).unique().all()
    groupes.append(Groupe(type="intervention", libelle="Interventions", items=[
        Resultat(type="intervention", id=x.id, titre=f"{x.numero} · {x.equipement.identifiant}",
                 sous_titre=(x.description or "")[:90], badge=x.statut.replace("_", " ").capitalize())
        for x in interventions]))

    logiciels = db.scalars(select(Logiciel).where(or_(
        func.lower(Logiciel.nom).like(m), func.lower(Logiciel.editeur).like(m),
        func.lower(Logiciel.reference_licence).like(m),
    )).order_by(_commence(Logiciel.nom, q), Logiciel.nom).limit(PAR_GROUPE)).all()
    groupes.append(Groupe(type="logiciel", libelle="Logiciels", items=[
        Resultat(type="logiciel", id=x.id, titre=" ".join(v for v in (x.nom, x.version) if v), sous_titre=x.editeur)
        for x in logiciels]))
    return groupes, exact


# ---------- Comptes ----------
def _comptes(db: Session, q: str) -> list[Groupe]:
    from app.auth.models import Compte

    m = _motif(q)
    comptes = db.scalars(select(Compte).where(or_(
        func.lower(Compte.nom_complet).like(m), func.lower(Compte.email).like(m), func.lower(Compte.service).like(m),
    )).order_by(_commence(Compte.nom_complet, q), Compte.nom_complet).limit(PAR_GROUPE)).unique().all()
    return [Groupe(type="compte", libelle="Comptes", items=[
        Resultat(type="compte", id=x.id, titre=x.nom_complet, sous_titre=x.email,
                 badge=None if x.actif else "Désactivé") for x in comptes])]


def rechercher(compte: CompteCourant, q: str) -> RechercheOut:
    from app.bases.registre import AUTH, INFORMATIQUE, MAGASIN

    q = q.strip()[:100]
    if len(q) < LONGUEUR_MIN and not q.isdigit():
        return RechercheOut(q=q, groupes=[])
    groupes: list[Groupe] = []
    exact: Resultat | None = None
    sources: list[tuple[str, Any, Callable[[Session, str], Any]]] = [
        ("magasin.lecture", MAGASIN, _magasin),
        ("informatique.lecture", INFORMATIQUE, _informatique),
        ("admin.comptes", AUTH, _comptes),
    ]
    for permission, base, fonction in sources:
        if not compte.peut(permission):
            continue
        with base.session() as db:
            resultat = fonction(db, q)
        if isinstance(resultat, tuple):
            trouves, trouve_exact = resultat
            exact = exact or trouve_exact
        else:
            trouves = resultat
        groupes.extend(trouves)
    return RechercheOut(q=q, groupes=[g for g in groupes if g.items], exact=exact)
