"""Statistiques : tableau de bord et rapports."""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from app.core.errors import ErreurMetier
from app.bases import utcnow
from app.magasin.models import ETATS_MATERIEL, Categorie, Materiel, Emprunteur, Mouvement
from app.magasin.schemas import (
    CategorieSorties,
    DashboardOut,
    ParCategorie,
    RapportOut,
    TopEmprunteur,
    TopMateriel,
)
from app.magasin.services import mouvements as svc_mouvements
from app.core.commun import aujourd_hui_local, debut_jour_utc, fin_jour_utc

SANS_CATEGORIE = "Sans catégorie"


def dashboard(db: Session) -> DashboardOut:
    maintenant = utcnow()
    par_etat = {etat: 0 for etat in ETATS_MATERIEL}
    for etat, nb in db.execute(select(Materiel.etat, func.count(Materiel.id)).group_by(Materiel.etat)):
        par_etat[etat] = nb
    total = sum(par_etat.values())

    jour = aujourd_hui_local()
    debut, fin = debut_jour_utc(jour), fin_jour_utc(jour)
    sorties_jour = db.scalar(
        select(func.count(Mouvement.id)).where(
            Mouvement.type_mouvement == "SORTIE", Mouvement.date_mouvement >= debut, Mouvement.date_mouvement < fin
        )
    ) or 0
    retours_jour = db.scalar(
        select(func.count(Mouvement.id)).where(
            Mouvement.date_retour_effective >= debut, Mouvement.date_retour_effective < fin
        )
    ) or 0
    nb_retards = db.scalar(
        select(func.count(Mouvement.id)).where(svc_mouvements.condition_en_retard(maintenant))
    ) or 0

    lignes = db.execute(
        select(
            Categorie.id,
            Categorie.nom,
            func.count(Materiel.id),
            func.sum(case((Materiel.etat == "disponible", 1), else_=0)),
            func.sum(case((Materiel.etat == "en_pret", 1), else_=0)),
        )
        .select_from(Materiel)
        .outerjoin(Categorie, Materiel.categorie_id == Categorie.id)
        .group_by(Categorie.id, Categorie.nom)
        .order_by(func.count(Materiel.id).desc())
    )
    par_categorie = [
        ParCategorie(
            categorie_id=cid,
            categorie=nom or SANS_CATEGORIE,
            total=nb,
            disponible=int(dispo or 0),
            en_pret=int(pret or 0),
        )
        for cid, nom, nb, dispo, pret in lignes
    ]

    derniers = list(
        db.scalars(
            select(Mouvement).order_by(Mouvement.date_mouvement.desc(), Mouvement.id.desc()).limit(5)
        ).unique()
    )
    return DashboardOut(
        total=total,
        par_etat=par_etat,
        sorties_jour=sorties_jour,
        retours_jour=retours_jour,
        nb_retards=nb_retards,
        par_categorie=par_categorie,
        derniers_mouvements=svc_mouvements.vers_out_liste(derniers),
    )


def rapports(db: Session, date_debut: date | None, date_fin: date | None) -> RapportOut:
    fin_j = date_fin or aujourd_hui_local()
    debut_j = date_debut or (fin_j - timedelta(days=29))
    if debut_j > fin_j:
        raise ErreurMetier("La date de début doit précéder la date de fin.")
    debut, fin = debut_jour_utc(debut_j), fin_jour_utc(fin_j)
    maintenant = utcnow()

    sorties = list(
        db.scalars(
            select(Mouvement).where(
                Mouvement.type_mouvement == "SORTIE",
                Mouvement.date_mouvement >= debut,
                Mouvement.date_mouvement < fin,
            )
        ).unique()
    )

    nb_retours = db.scalar(
        select(func.count(Mouvement.id)).where(
            and_(Mouvement.date_retour_effective >= debut, Mouvement.date_retour_effective < fin)
        )
    ) or 0
    # Retards de la période : prêts en retard actuellement, ou rendus après la date prévue
    nb_retards = sum(
        1
        for m in sorties
        if m.date_retour_prevue is not None
        and (
            (m.date_retour_effective is None and m.date_retour_prevue < maintenant)
            or (m.date_retour_effective is not None and m.date_retour_effective > m.date_retour_prevue)
        )
    )

    durees = [
        (m.date_retour_effective - m.date_mouvement).total_seconds() / 3600
        for m in sorties
        if m.date_retour_effective is not None
    ]
    duree_moyenne = round(sum(durees) / len(durees), 1) if durees else None

    compte_mat: Counter[int] = Counter(m.materiel_id for m in sorties)
    materiels = {m.materiel_id: m.materiel for m in sorties}
    top_materiels = [
        TopMateriel(
            materiel_id=mid,
            reference=materiels[mid].reference,
            designation=materiels[mid].designation,
            nb_sorties=nb,
        )
        for mid, nb in sorted(compte_mat.items(), key=lambda kv: (-kv[1], materiels[kv[0]].reference))[:10]
    ]

    compte_emp: Counter[int] = Counter(m.emprunteur_id for m in sorties)
    emprunteurs: dict[int, Emprunteur] = {m.emprunteur_id: m.emprunteur for m in sorties}
    top_emprunteurs = [
        TopEmprunteur(
            emprunteur_id=uid,
            nom_complet=emprunteurs[uid].nom_complet,
            service=emprunteurs[uid].service,
            nb_sorties=nb,
        )
        for uid, nb in sorted(compte_emp.items(), key=lambda kv: (-kv[1], emprunteurs[kv[0]].nom_complet))[:10]
    ]

    compte_cat: Counter[str] = Counter(
        (m.materiel.categorie.nom if m.materiel.categorie else SANS_CATEGORIE) for m in sorties
    )
    par_categorie = [
        CategorieSorties(categorie=nom, nb_sorties=nb)
        for nom, nb in sorted(compte_cat.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    return RapportOut(
        date_debut=debut_j,
        date_fin=fin_j,
        nb_sorties=len(sorties),
        nb_retours=nb_retours,
        nb_retards=nb_retards,
        duree_moyenne_heures=duree_moyenne,
        top_materiels=top_materiels,
        top_emprunteurs=top_emprunteurs,
        par_categorie=par_categorie,
    )
