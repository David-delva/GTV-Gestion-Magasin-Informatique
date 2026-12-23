"""Listes PDF du parc informatique : équipements, affectations, interventions, logiciels.

Mêmes données que les exports Excel, colonnes resserrées pour tenir sur un A4 paysage.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import pdf
from app.informatique.models import Affectation, Intervention, Logiciel
from app.informatique.services import equipements as svc_equipements
from app.informatique.services import logiciels as svc_logiciels
from app.informatique.services.exports import LIBELLES_ETAT, LIBELLES_STATUT
from app.informatique.services.rapports_pdf import LIBELLES_PRIORITE, SECTEUR

LIBELLES_RESULTAT = {"repare": "Réparé", "irreparable": "Irréparable"}


def _edition(nb: int, libelle: str, precisions: list[str] | None = None) -> str:
    texte = f"{nb} {libelle} · édité le {pdf.maintenant_local():%d/%m/%Y à %H:%M}"
    return f"{texte} · {', '.join(precisions)}" if precisions else texte


def equipements(db: Session, *, auteur: str | None = None, **filtres: object) -> bytes:
    items, total, _, _ = svc_equipements.lister(db, page=1, page_size=100_000, **filtres)  # type: ignore[arg-type]
    precisions = ["sélection"] if filtres.get("ids") else []
    if filtres.get("q"):
        precisions.append(f"recherche « {filtres['q']} »")
    if filtres.get("etat"):
        precisions.append(f"état : {LIBELLES_ETAT.get(str(filtres['etat']), str(filtres['etat'])).lower()}")
    if filtres.get("service"):
        precisions.append(f"service : {filtres['service']}")
    if filtres.get("type_id") is not None and items:
        precisions.append(f"type : {items[0].type_nom}")
    valeur = sum(e.valeur_achat or 0 for e in items)
    return pdf.liste(
        "Parc informatique", SECTEUR,
        ["Identifiant", "Type", "Marque / modèle", "N° de série", "État", "Service", "Agent", "Emplacement",
         "Acquisition", "Fin garantie", "Valeur"],
        [[e.identifiant, e.type_nom, " ".join(x for x in (e.marque, e.modele) if x), e.numero_serie or "",
          LIBELLES_ETAT.get(e.etat, e.etat), e.service or "", e.agent_nom or "", e.emplacement or "",
          pdf.date_fr(e.date_acquisition), pdf.date_fr(e.fin_garantie), pdf.fcfa(e.valeur_achat)] for e in items],
        (11, 9, 11, 9, 7, 8, 9, 8, 8, 8, 12),
        auteur=auteur, sous_titre=_edition(total, "équipement(s)", precisions), droite=(10,),
        total=["Total", "", "", "", "", "", "", "", "", "", pdf.fcfa(valeur)] if valeur else None,
        vide="Aucun équipement ne correspond.",
    )


def affectations(db: Session, en_cours: bool | None = None, *, auteur: str | None = None) -> bytes:
    requete = select(Affectation).order_by(Affectation.date_debut.desc())
    if en_cours is True:
        requete = requete.where(Affectation.date_fin.is_(None))
    lignes = list(db.scalars(requete))
    return pdf.liste(
        "Affectations et prêts", SECTEUR,
        ["Équipement", "Désignation", "Type", "Agent", "Service", "Date", "Responsable", "Motif"],
        [[a.equipement.identifiant, svc_equipements.designation(a.equipement),
          "Prêt" if a.type == "pret" else "Affectation", a.agent.nom_complet if a.agent else "", a.service or "",
          pdf.date_fr(a.date_debut), a.responsable_nom or "", a.motif or ""] for a in lignes],
        (11, 18, 8, 13, 10, 12, 12, 16),
        auteur=auteur, sous_titre=_edition(len(lignes), "ligne(s)", ["en cours uniquement"] if en_cours else None),
        vide="Aucune affectation.",
    )


def interventions(db: Session, *, auteur: str | None = None) -> bytes:
    lignes = list(db.scalars(select(Intervention).order_by(Intervention.date_demande.desc())))
    cout = sum(i.cout or 0 for i in lignes if i.statut != "annulee")
    return pdf.liste(
        "Interventions de maintenance", SECTEUR,
        ["N°", "Équipement", "Type", "Priorité", "Statut", "Demande", "Description", "Intervenant", "Fin",
         "Résultat", "Coût"],
        [[i.numero, i.equipement.identifiant, i.type, LIBELLES_PRIORITE.get(i.priorite, i.priorite),
          LIBELLES_STATUT.get(i.statut, i.statut), pdf.date_fr(i.date_demande), i.description,
          i.technicien_nom or i.prestataire or "", pdf.date_fr(i.date_fin),
          LIBELLES_RESULTAT.get(i.resultat or "", ""), pdf.fcfa(i.cout)] for i in lignes],
        (8, 10, 8, 7, 9, 9, 20, 10, 9, 7, 12),
        auteur=auteur, sous_titre=_edition(len(lignes), "intervention(s)"), droite=(10,),
        total=["Total (hors annulées)", "", "", "", "", "", "", "", "", "", pdf.fcfa(cout)] if cout else None,
        alerte=[i.priorite == "urgente" and i.statut not in ("terminee", "annulee") for i in lignes],
        vide="Aucune intervention.",
    )


def logiciels(db: Session, *, auteur: str | None = None) -> bytes:
    lignes = [svc_logiciels.vers_out(db, lg) for lg in db.scalars(select(Logiciel).order_by(Logiciel.nom))]

    def statut(lg: object) -> str:
        if getattr(lg, "expire", False):
            return "Expirée"
        if getattr(lg, "expire_bientot", False):
            return "À renouveler"
        return "Dépassement" if getattr(lg, "depassement", False) else "OK"

    return pdf.liste(
        "Logiciels et licences", SECTEUR,
        ["Nom", "Éditeur", "Version", "Licence", "Référence", "Licences", "Installations", "Expiration", "Statut",
         "Coût"],
        [[lg.nom, lg.editeur or "", lg.version or "", lg.type_licence, lg.reference_licence or "", lg.nb_licences,
          lg.nb_installations, pdf.date_fr(lg.date_expiration), statut(lg), pdf.fcfa(lg.cout)] for lg in lignes],
        (16, 12, 8, 10, 13, 7, 8, 9, 9, 9),
        auteur=auteur, sous_titre=_edition(len(lignes), "logiciel(s)"), droite=(5, 6, 9),
        alerte=[statut(lg) != "OK" for lg in lignes],
        vide="Aucun logiciel enregistré.",
    )
