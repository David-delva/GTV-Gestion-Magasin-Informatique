"""Tableau de bord RH : les urgences du jour. Un chef de service n'y voit que son équipe."""
from __future__ import annotations

from collections import Counter
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.commun import aujourd_hui_local
from app.core.deps import CompteCourant
from app.rh.models import Agent, Service
from app.rh.schemas import MembreEquipe, Repartition, RetraiteOut, TableauBordRh
from app.rh.services import agents as svc_agents
from app.rh.services import contrats as svc_contrats
from app.rh.services import documents as svc_documents
from app.rh.services import reglages
from app.rh.services.perimetre import services_visibles

LIGNES = 8  # éléments détaillés par urgence
PREAVIS_RETRAITE_JOURS = 365


def _retraites(db: Session, effectifs: list[Agent]) -> list[RetraiteOut]:
    age = reglages.entier(db, "age_retraite")
    aujourd_hui = aujourd_hui_local()
    limite = aujourd_hui + timedelta(days=PREAVIS_RETRAITE_JOURS)
    proches: list[RetraiteOut] = []
    for a in effectifs:
        depart = svc_agents.date_retraite(a.date_naissance, age)
        if depart is not None and depart <= limite:
            proches.append(RetraiteOut(
                id=a.id, nom_complet=a.nom_complet, matricule=a.matricule,
                service_nom=a.service.nom if a.service else None, date_retraite=depart,
                jours_restants=(depart - aujourd_hui).days,
            ))
    return sorted(proches, key=lambda r: r.date_retraite)


def _repartition(valeurs: list[str]) -> list[Repartition]:
    return [Repartition(libelle=libelle, nombre=nombre) for libelle, nombre in Counter(valeurs).most_common()]


def calculer(db: Session, compte: CompteCourant) -> TableauBordRh:
    visibles = services_visibles(db, compte)
    requete = select(Agent).where(Agent.actif.is_(True), Agent.supprime_le.is_(None))
    if visibles is not None:
        requete = requete.where(Agent.service_id.in_(visibles))
    effectifs = list(db.scalars(requete.order_by(func.lower(Agent.nom_complet))).unique())

    resultat = TableauBordRh(
        perimetre="tout" if visibles is None else "service",
        services=[] if visibles is None else list(db.scalars(
            select(Service.nom).where(Service.id.in_(visibles)).order_by(Service.nom))),
        effectif=len(effectifs),
        par_statut=_repartition([svc_agents.LIBELLES_STATUT[a.statut] for a in effectifs]),
        par_service=_repartition([a.service.nom if a.service else "Sans service" for a in effectifs]),
        nb_contrats_expires=0, nb_contrats_echeance=0, contrats=[],
        nb_documents_echeance=0, documents=[], nb_retraites=0, retraites=[], equipe=[],
    )
    if visibles is not None:
        # Chef de service : ni contrats, ni documents, ni dates de naissance.
        resultat.equipe = [
            MembreEquipe(id=a.id, nom_complet=a.nom_complet, poste_nom=a.poste.nom if a.poste else None,
                         statut=a.statut, telephone=a.telephone,  # type: ignore[arg-type]
                         service_nom=a.service.nom if a.service else None)
            for a in effectifs
        ]
        return resultat

    expires = list(db.scalars(svc_contrats.requete_echeance("expire")).unique())
    bientot = list(db.scalars(svc_contrats.requete_echeance("90")).unique())
    documents = [*db.scalars(svc_documents.requete_echeance("expire")).unique(),
                 *db.scalars(svc_documents.requete_echeance("90")).unique()]
    retraites = _retraites(db, effectifs)
    resultat.nb_contrats_expires = len(expires)
    resultat.nb_contrats_echeance = len(bientot)
    resultat.contrats = svc_contrats.vers_liste(db, (expires + bientot)[:LIGNES])
    resultat.nb_documents_echeance = len(documents)
    resultat.documents = [svc_documents.vers_out(d) for d in documents[:LIGNES]]
    resultat.nb_retraites = len(retraites)
    resultat.retraites = retraites[:LIGNES]
    return resultat
