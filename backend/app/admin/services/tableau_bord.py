"""Tableau de bord général du Super Admin : indicateurs du Magasin et de l'Informatique, sécurité, sauvegardes, alertes.

Chaque secteur est lu par ses propres services, dans sa propre base (aucune jointure entre bases).
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.admin.schemas import (
    AlerteOut,
    IndicateursInformatique,
    IndicateursMagasin,
    IndicateursSecurite,
    TableauBordGeneral,
)
from app.admin.services import sauvegardes
from app.auth.models import Compte, JournalSecurite, SessionCompte, VerrouConnexion
from app.auth.services import parametres
from app.bases import utcnow
from app.informatique.services import stats as stats_info
from app.magasin.services import stats as stats_magasin


def _securite(db_auth: Session) -> IndicateursSecurite:
    maintenant = utcnow()
    depuis = maintenant - timedelta(hours=24)

    def compter(*conditions) -> int:  # type: ignore[no-untyped-def]
        return db_auth.scalar(select(func.count()).select_from(Compte).where(*conditions)) or 0

    def evenements(action: str) -> int:
        return db_auth.scalar(select(func.count()).select_from(JournalSecurite).where(
            JournalSecurite.action == action, JournalSecurite.date >= depuis)) or 0

    alerte = parametres.lire(db_auth, "horloge_alerte")
    return IndicateursSecurite(
        comptes_actifs=compter(Compte.actif.is_(True)),
        comptes_inactifs=compter(Compte.actif.is_(False)),
        comptes_mdp_a_changer=compter(Compte.actif.is_(True), Compte.doit_changer_mdp.is_(True)),
        sessions_ouvertes=db_auth.scalar(select(func.count()).select_from(SessionCompte).where(
            SessionCompte.revoquee.is_(False), SessionCompte.expire_le > maintenant)) or 0,
        echecs_24h=evenements("CONNEXION_ECHEC") + evenements("RECUPERATION_ECHEC"),
        blocages_24h=evenements("COMPTE_BLOQUE"),
        identifiants_bloques=db_auth.scalar(select(func.count()).select_from(VerrouConnexion).where(
            VerrouConnexion.bloque_jusqu.is_not(None), VerrouConnexion.bloque_jusqu > maintenant)) or 0,
        horloge_alerte={k: str(v) for k, v in alerte.items()} if isinstance(alerte, dict) else None,
    )


def calculer(db_auth: Session, db_magasin: Session, db_info: Session) -> TableauBordGeneral:
    d = stats_magasin.dashboard(db_magasin)
    magasin = IndicateursMagasin(
        total=d.total, disponibles=d.par_etat.get("disponible", 0), en_pret=d.par_etat.get("en_pret", 0),
        en_reparation=d.par_etat.get("en_reparation", 0), hors_service=d.par_etat.get("hors_service", 0),
        retards=d.nb_retards, sorties_jour=d.sorties_jour,
    )
    tb = stats_info.tableau_bord(db_info, parametres.entier(db_auth, "seuil_renouvellement_ans"))
    informatique = IndicateursInformatique(
        total=tb.total, en_service=tb.par_etat.get("en_service", 0), en_stock=tb.par_etat.get("en_stock", 0),
        en_pret=tb.par_etat.get("en_pret", 0),
        en_maintenance=tb.par_etat.get("en_maintenance", 0), interventions_ouvertes=tb.interventions_ouvertes,
        interventions_urgentes=tb.interventions_urgentes, garanties_a_echeance=len(tb.garanties_a_echeance),
        a_renouveler=len(tb.a_renouveler), licences_a_echeance=tb.licences_a_echeance,
        licences_depassees=tb.licences_depassees, prets_en_retard=tb.prets_en_retard,
    )
    securite = _securite(db_auth)
    etat_sauvegardes = sauvegardes.etat()

    alertes: list[AlerteOut] = []
    if etat_sauvegardes.alerte:
        alertes.append(AlerteOut(niveau="critique", secteur="sauvegarde", message=etat_sauvegardes.alerte))
    if securite.horloge_alerte:
        alertes.append(AlerteOut(niveau="attention", secteur="securite", message=(
            f"L'horloge du poste a fait un {securite.horloge_alerte.get('sens', 'saut')} de "
            f"{securite.horloge_alerte.get('ecart', '?')} : vérifiez la date et l'heure de Windows.")))
    if securite.identifiants_bloques:
        alertes.append(AlerteOut(niveau="attention", secteur="securite",
                                 message=f"{securite.identifiants_bloques} identifiant(s) bloqué(s) après des échecs."))
    if magasin.retards:
        alertes.append(AlerteOut(niveau="attention", secteur="magasin",
                                 message=f"{magasin.retards} matériel(s) du Magasin en retard de retour."))
    if informatique.prets_en_retard:
        alertes.append(AlerteOut(niveau="attention", secteur="informatique",
                                 message=f"{informatique.prets_en_retard} équipement(s) informatique(s) en retard de retour."))
    if informatique.licences_depassees:
        alertes.append(AlerteOut(niveau="attention", secteur="informatique",
                                 message=f"{informatique.licences_depassees} logiciel(s) installé(s) au-delà des licences "
                                         "achetées."))
    if informatique.interventions_urgentes:
        alertes.append(AlerteOut(niveau="attention", secteur="informatique",
                                 message=f"{informatique.interventions_urgentes} intervention(s) urgente(s) en cours."))
    if informatique.garanties_a_echeance:
        alertes.append(AlerteOut(niveau="info", secteur="informatique",
                                 message=f"{informatique.garanties_a_echeance} garantie(s) expirent sous 90 jours."))
    if informatique.licences_a_echeance:
        alertes.append(AlerteOut(niveau="info", secteur="informatique",
                                 message=f"{informatique.licences_a_echeance} licence(s) expirées ou à renouveler."))
    return TableauBordGeneral(magasin=magasin, informatique=informatique, securite=securite,
                              sauvegardes=etat_sauvegardes, alertes=alertes)
