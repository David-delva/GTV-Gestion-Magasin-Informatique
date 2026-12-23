"""Indicateurs et rapports du parc informatique."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.bases import utcnow
from app.core.commun import aujourd_hui_local, debut_jour_utc, fin_jour_utc
from app.core.journal import verifier_periode
from app.informatique.models import (
    STATUTS_OUVERTS,
    Affectation,
    Equipement,
    Intervention,
    Logiciel,
    MouvementInfo,
    TypeEquipement,
)
from app.informatique.schemas import CompteLibelle, EquipementAlerte, RapportInfo, TableauBordInfo
from app.informatique.services import equipements, logiciels, mouvements

ECHEANCE_GARANTIE_JOURS = 90
ETATS = ("en_service", "en_stock", "en_pret", "en_maintenance", "reforme")
LIBELLES_TYPE_INTERVENTION = {
    "panne": "Panne", "preventive": "Maintenance préventive", "installation": "Installation", "autre": "Autre",
}


def _alerte(e: Equipement, quand: date | None, detail: str) -> EquipementAlerte:
    return EquipementAlerte(id=e.id, identifiant=e.identifiant, designation=equipements.designation(e),
                            service=e.service, agent_nom=e.agent.nom_complet if e.agent else None, date=quand,
                            detail=detail)


def garanties_a_echeance(db: Session, jours: int = ECHEANCE_GARANTIE_JOURS) -> list[EquipementAlerte]:
    aujourd_hui = aujourd_hui_local()
    limite = aujourd_hui + timedelta(days=jours)
    resultats = db.scalars(select(Equipement).where(
        Equipement.etat != "reforme", Equipement.fin_garantie.is_not(None),
        Equipement.fin_garantie >= aujourd_hui, Equipement.fin_garantie <= limite,
    ).order_by(Equipement.fin_garantie))
    return [_alerte(e, e.fin_garantie, f"Garantie jusqu'au {e.fin_garantie:%d/%m/%Y}") for e in resultats
            if e.fin_garantie is not None]


def a_renouveler(db: Session, seuil_ans: int) -> list[EquipementAlerte]:
    aujourd_hui = aujourd_hui_local()
    try:
        limite = aujourd_hui.replace(year=aujourd_hui.year - seuil_ans)
    except ValueError:  # 29 février
        limite = aujourd_hui.replace(year=aujourd_hui.year - seuil_ans, day=28)
    resultats = db.scalars(select(Equipement).where(
        Equipement.etat != "reforme", Equipement.date_acquisition.is_not(None),
        Equipement.date_acquisition <= limite,
    ).order_by(Equipement.date_acquisition))
    return [_alerte(e, e.date_acquisition, f"{equipements.age_annees(e, aujourd_hui)} ans") for e in resultats]


def _groupes(db: Session, colonne, libelles: dict[str, str] | None = None) -> list[CompteLibelle]:  # type: ignore[no-untyped-def]
    lignes = db.execute(select(colonne, func.count()).select_from(Equipement)
                        .where(Equipement.etat != "reforme").group_by(colonne).order_by(func.count().desc())).all()
    return [CompteLibelle(cle="" if cle is None else str(cle),
                          libelle=(libelles or {}).get(cle, "Non renseigné" if cle in (None, "") else str(cle)),
                          nombre=n) for cle, n in lignes]


def tableau_bord(db: Session, seuil_ans: int) -> TableauBordInfo:
    par_etat = dict.fromkeys(ETATS, 0)
    par_etat.update(dict(db.execute(select(Equipement.etat, func.count()).group_by(Equipement.etat)).all()))
    noms_types = dict(db.execute(select(TypeEquipement.id, TypeEquipement.nom)).all())
    par_type = [CompteLibelle(cle=c.cle, libelle=noms_types.get(int(c.cle), c.cle), nombre=c.nombre)
                for c in _groupes(db, Equipement.type_id)]
    ouvertes = db.scalar(select(func.count()).select_from(Intervention)
                         .where(Intervention.statut.in_(STATUTS_OUVERTS))) or 0
    urgentes = db.scalar(select(func.count()).select_from(Intervention).where(
        Intervention.statut.in_(STATUTS_OUVERTS), Intervention.priorite == "urgente")) or 0
    retards = db.scalar(select(func.count()).select_from(Affectation).where(
        Affectation.date_fin.is_(None), Affectation.date_retour_prevue.is_not(None),
        Affectation.date_retour_prevue < utcnow())) or 0
    licences = list(db.scalars(select(Logiciel).where(Logiciel.actif.is_(True))))
    sorties = [logiciels.vers_out(db, lg) for lg in licences]
    return TableauBordInfo(
        total=sum(n for etat, n in par_etat.items() if etat != "reforme"),
        par_etat=par_etat,
        par_type=par_type,
        par_service=_groupes(db, Equipement.service),
        interventions_ouvertes=ouvertes,
        interventions_urgentes=urgentes,
        prets_en_retard=retards,
        garanties_a_echeance=garanties_a_echeance(db),
        a_renouveler=a_renouveler(db, seuil_ans),
        licences_a_echeance=sum(1 for s in sorties if s.expire_bientot or s.expire),
        licences_depassees=sum(1 for s in sorties if s.depassement),
        seuil_renouvellement_ans=seuil_ans,
    )


def rapport(db: Session, date_debut: date | None, date_fin: date | None) -> RapportInfo:
    verifier_periode(date_debut, date_fin)
    filtre = []
    if date_debut:
        filtre.append(Intervention.date_demande >= debut_jour_utc(date_debut))
    if date_fin:
        filtre.append(Intervention.date_demande < fin_jour_utc(date_fin))
    liste = list(db.scalars(select(Intervention).where(*filtre)))
    terminees = [i for i in liste if i.statut == "terminee" and i.date_fin is not None]
    durees = [(i.date_fin - (i.date_debut or i.date_demande)).total_seconds() / 3600 for i in terminees  # type: ignore[operator]
              if i.date_fin is not None]
    par_type: dict[str, int] = {}
    par_equipement: dict[str, int] = {}
    for i in liste:
        par_type[i.type] = par_type.get(i.type, 0) + 1
        if i.type == "panne":
            par_equipement[i.equipement.identifiant] = par_equipement.get(i.equipement.identifiant, 0) + 1
    filtre_mvt = []
    if date_debut:
        filtre_mvt.append(MouvementInfo.date >= debut_jour_utc(date_debut))
    if date_fin:
        filtre_mvt.append(MouvementInfo.date < fin_jour_utc(date_fin))
    mvts = db.execute(select(MouvementInfo.type, func.count()).where(*filtre_mvt).group_by(MouvementInfo.type)).all()
    valeur = db.scalar(select(func.coalesce(func.sum(Equipement.valeur_achat), 0))
                       .where(Equipement.etat != "reforme")) or 0
    return RapportInfo(
        date_debut=date_debut, date_fin=date_fin,
        nb_interventions=len(liste), nb_interventions_terminees=len(terminees),
        duree_moyenne_heures=round(sum(durees) / len(durees), 1) if durees else None,
        cout_total=sum(i.cout or 0 for i in liste if i.statut != "annulee"),
        pannes_par_type=[CompteLibelle(cle=k, libelle=LIBELLES_TYPE_INTERVENTION.get(k, k), nombre=v)
                         for k, v in sorted(par_type.items(), key=lambda x: -x[1])],
        equipements_plus_en_panne=[CompteLibelle(cle=k, libelle=k, nombre=v)
                                   for k, v in sorted(par_equipement.items(), key=lambda x: -x[1])[:10]],
        mouvements_par_type=[CompteLibelle(cle=t, libelle=mouvements.LIBELLES.get(t, t), nombre=n) for t, n in mvts],
        valeur_parc=int(valeur),
    )
