"""Exports Excel du parc informatique : équipements, affectations, interventions, logiciels."""
from __future__ import annotations

from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.informatique.models import Affectation, Intervention, Logiciel
from app.informatique.services import equipements as svc_equipements
from app.informatique.services import logiciels as svc_logiciels
from app.magasin.services.exports import FORMAT_FCFA, MIME_XLSX, _feuille, _local, _octets, horodatage  # noqa: F401

LIBELLES_ETAT = {
    "en_service": "En service", "en_stock": "En stock", "en_pret": "En prêt",
    "en_maintenance": "En maintenance", "reforme": "Réformé",
}
LIBELLES_STATUT = {
    "ouverte": "Ouverte", "en_cours": "En cours", "en_attente_pieces": "En attente de pièces",
    "terminee": "Terminée", "annulee": "Annulée",
}


def _classeur(titre_onglet: str):  # type: ignore[no-untyped-def]
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = titre_onglet
    return wb, ws


def xlsx_equipements(db: Session, **filtres: object) -> bytes:
    items, total, _, _ = svc_equipements.lister(db, page=1, page_size=100_000, **filtres)  # type: ignore[arg-type]
    wb, ws = _classeur("Parc")
    _feuille(ws, f"Parc informatique ({total})",
             ["Identifiant", "Type", "Marque", "Modèle", "N° de série", "État", "Service", "Agent", "Emplacement",
              "Acquisition", "Valeur d'achat", "Fin de garantie", "Âge (ans)", "Fournisseur", "Code-barre"],
             ([e.identifiant, e.type_nom, e.marque or "", e.modele or "", e.numero_serie or "",
               LIBELLES_ETAT.get(e.etat, e.etat), e.service or "", e.agent_nom or "", e.emplacement or "",
               e.date_acquisition, e.valeur_achat, e.fin_garantie, e.age_annees, e.fournisseur or "",
               e.code_barre or ""] for e in items),
             {10: FORMAT_FCFA})
    return _octets(wb)


def xlsx_affectations(db: Session, en_cours: bool | None = None) -> bytes:
    requete = select(Affectation).order_by(Affectation.date_debut.desc())
    if en_cours is True:
        requete = requete.where(Affectation.date_fin.is_(None))
    lignes = list(db.scalars(requete))
    wb, ws = _classeur("Affectations")
    _feuille(ws, f"Affectations et prêts ({len(lignes)})",
             ["Équipement", "Désignation", "Type", "Agent", "Service", "Emplacement", "Début", "Retour prévu", "Fin",
              "Responsable", "Motif"],
             ([a.equipement.identifiant, svc_equipements.designation(a.equipement),
               "Prêt" if a.type == "pret" else "Affectation", a.agent.nom_complet if a.agent else "",
               a.service or "", a.emplacement or "", _local(a.date_debut), _local(a.date_retour_prevue),
               _local(a.date_fin), a.responsable_nom or "", a.motif or ""] for a in lignes))
    return _octets(wb)


def xlsx_interventions(db: Session) -> bytes:
    lignes = list(db.scalars(select(Intervention).order_by(Intervention.date_demande.desc())))
    wb, ws = _classeur("Interventions")
    _feuille(ws, f"Interventions ({len(lignes)})",
             ["N°", "Équipement", "Type", "Priorité", "Statut", "Demande", "Demandeur", "Description", "Diagnostic",
              "Actions", "Pièces", "Technicien", "Prestataire", "Fin", "Coût", "Résultat"],
             ([i.numero, i.equipement.identifiant, i.type, i.priorite, LIBELLES_STATUT.get(i.statut, i.statut),
               _local(i.date_demande), i.demandeur or "", i.description, i.diagnostic or "", i.actions or "",
               i.pieces or "", i.technicien_nom or "", i.prestataire or "", _local(i.date_fin), i.cout,
               {"repare": "Réparé", "irreparable": "Irréparable"}.get(i.resultat or "", "")] for i in lignes),
             {14: FORMAT_FCFA})
    return _octets(wb)


def xlsx_logiciels(db: Session) -> bytes:
    lignes = [svc_logiciels.vers_out(db, lg) for lg in db.scalars(select(Logiciel).order_by(Logiciel.nom))]
    wb, ws = _classeur("Logiciels")
    _feuille(ws, f"Logiciels et licences ({len(lignes)})",
             ["Nom", "Éditeur", "Version", "Licence", "Référence", "Licences", "Installations", "Expiration",
              "Statut", "Coût"],
             ([lg.nom, lg.editeur or "", lg.version or "", lg.type_licence, lg.reference_licence or "",
               lg.nb_licences, lg.nb_installations, lg.date_expiration,
               "Expirée" if lg.expire else "À renouveler" if lg.expire_bientot else
               "Dépassement" if lg.depassement else "OK", lg.cout] for lg in lignes),
             {9: FORMAT_FCFA})
    return _octets(wb)
