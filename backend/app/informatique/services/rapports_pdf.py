"""Rapports PDF de l'Informatique : état du parc et rapport d'activité d'une période."""
from __future__ import annotations

from datetime import date

from reportlab.platypus import PageBreak
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import pdf
from app.informatique.models import STATUTS_OUVERTS, Intervention
from app.informatique.services import equipements as svc_equipements
from app.informatique.services import stats as svc_stats
from app.informatique.services.exports import LIBELLES_ETAT, LIBELLES_STATUT

SECTEUR = "Secteur Informatique"
LIBELLES_PRIORITE = {"basse": "Basse", "normale": "Normale", "haute": "Haute", "urgente": "Urgente"}


def _alertes(titre: str, alertes: list, largeur: float, vide: str) -> list:  # type: ignore[type-arg]
    return [pdf.titre_section(f"{titre} ({len(alertes)})"), pdf.tableau(
        ["Identifiant", "Équipement", "Service", "Agent", "Date", "Détail"],
        [[a.identifiant, a.designation, a.service or "", a.agent_nom or "", pdf.date_fr(a.date), a.detail]
         for a in alertes],
        [w * largeur for w in (0.13, 0.25, 0.14, 0.16, 0.1, 0.22)], vide=vide)]


def etat_parc(db: Session, seuil_ans: int, *, auteur: str | None = None) -> bytes:
    """Photographie du parc : chiffres clés, répartitions, alertes (garanties, renouvellement), liste complète."""
    tb = svc_stats.tableau_bord(db, seuil_ans)
    equipements, _, _, _ = svc_equipements.lister(db, page=1, page_size=100_000)
    actifs = [e for e in equipements if e.etat != "reforme"]
    valeur = sum(e.valeur_achat or 0 for e in actifs)

    r = pdf.Rapport("État du parc informatique", SECTEUR, paysage=True, auteur=auteur)
    largeur = r.largeur_utile
    r.ajouter(pdf.indicateurs([
        ("Équipements actifs", tb.total),
        ("En service", tb.par_etat.get("en_service", 0)),
        ("En stock", tb.par_etat.get("en_stock", 0)),
        ("En prêt", tb.par_etat.get("en_pret", 0)),
        ("En maintenance", tb.par_etat.get("en_maintenance", 0)),
        ("Réformés", tb.par_etat.get("reforme", 0)),
        ("Valeur du parc", pdf.fcfa(valeur)),
    ], largeur))
    r.ajouter(pdf.indicateurs([
        ("Interventions ouvertes", tb.interventions_ouvertes),
        ("Dont urgentes", tb.interventions_urgentes),
        ("Prêts en retard", tb.prets_en_retard),
        ("Garanties sous 90 j", len(tb.garanties_a_echeance)),
        (f"À renouveler (> {seuil_ans} ans)", len(tb.a_renouveler)),
        ("Licences à échéance", tb.licences_a_echeance),
    ], largeur))

    demi = largeur / 2 - 6
    r.ajouter(pdf.cote_a_cote(
        [pdf.titre_section("Répartition par type"), pdf.tableau(
            ["Type", "Équipements"], [[c.libelle, c.nombre] for c in tb.par_type], [demi * 0.75, demi * 0.25],
            droite=(1,), vide="Aucun équipement.")],
        [pdf.titre_section("Répartition par service"), pdf.tableau(
            ["Service", "Équipements"], [[c.libelle, c.nombre] for c in tb.par_service], [demi * 0.75, demi * 0.25],
            droite=(1,), vide="Aucun équipement.")],
        largeur))

    ouvertes = list(db.scalars(select(Intervention).where(Intervention.statut.in_(STATUTS_OUVERTS))
                               .order_by(Intervention.date_demande)))
    r.ajouter(pdf.titre_section(f"Interventions ouvertes ({len(ouvertes)})"), pdf.tableau(
        ["N°", "Équipement", "Type", "Priorité", "Statut", "Demande", "Technicien", "Description"],
        [[i.numero, i.equipement.identifiant, svc_stats.LIBELLES_TYPE_INTERVENTION.get(i.type, i.type),
          LIBELLES_PRIORITE.get(i.priorite, i.priorite), LIBELLES_STATUT.get(i.statut, i.statut),
          pdf.date_fr(i.date_demande), i.technicien_nom or i.prestataire or "", i.description[:200]]
         for i in ouvertes],
        [w * largeur for w in (0.1, 0.12, 0.1, 0.08, 0.1, 0.1, 0.12, 0.28)],
        vide="Aucune intervention en cours.", alerte=[i.priorite == "urgente" for i in ouvertes]))
    r.ajouter(*_alertes("Garanties qui expirent sous 90 jours", tb.garanties_a_echeance, largeur,
                        "Aucune garantie n'arrive à échéance."))
    r.ajouter(*_alertes(f"Équipements à renouveler (plus de {seuil_ans} ans)", tb.a_renouveler, largeur,
                        "Aucun équipement ne dépasse le seuil."))

    r.ajouter(PageBreak(), pdf.titre_section(f"Liste du parc ({len(equipements)})"), pdf.tableau(
        ["Identifiant", "Type", "Marque / modèle", "N° de série", "État", "Service", "Agent", "Emplacement",
         "Fin garantie", "Valeur"],
        [[e.identifiant, e.type_nom, " ".join(x for x in (e.marque, e.modele) if x), e.numero_serie or "",
          LIBELLES_ETAT.get(e.etat, e.etat), e.service or "", e.agent_nom or "", e.emplacement or "",
          pdf.date_fr(e.fin_garantie), pdf.fcfa(e.valeur_achat)] for e in equipements],
        [w * largeur for w in (0.11, 0.09, 0.14, 0.1, 0.09, 0.1, 0.11, 0.1, 0.07, 0.09)],
        droite=(9,), vide="Aucun équipement enregistré."))
    return r.octets()


def rapport_periode(db: Session, date_debut: date | None, date_fin: date | None, *,
                    auteur: str | None = None) -> bytes:
    """Activité sur une période : interventions, coûts, pannes par équipement, mouvements."""
    rap = svc_stats.rapport(db, date_debut, date_fin)
    if date_debut or date_fin:
        periode = f"Période du {pdf.date_fr(date_debut) or 'début'} au {pdf.date_fr(date_fin) or 'jour'}"
    else:
        periode = "Depuis la mise en service"
    r = pdf.Rapport("Rapport d'activité informatique", SECTEUR, auteur=auteur, sous_titre=periode)
    largeur = r.largeur_utile
    duree = f"{rap.duree_moyenne_heures:.1f} h".replace(".", ",") if rap.duree_moyenne_heures is not None else "-"
    r.ajouter(pdf.indicateurs([
        ("Interventions", rap.nb_interventions), ("Terminées", rap.nb_interventions_terminees),
        ("Durée moyenne", duree), ("Coût total", pdf.fcfa(rap.cout_total)),
    ], largeur))
    r.ajouter(pdf.titre_section("Interventions par type"), pdf.tableau(
        ["Type", "Nombre"], [[c.libelle, c.nombre] for c in rap.pannes_par_type],
        [0.75 * largeur, 0.25 * largeur], droite=(1,), vide="Aucune intervention sur la période."))
    r.ajouter(pdf.titre_section("Équipements les plus en panne"), pdf.tableau(
        ["Équipement", "Pannes"], [[c.libelle, c.nombre] for c in rap.equipements_plus_en_panne],
        [0.75 * largeur, 0.25 * largeur], droite=(1,), vide="Aucune panne sur la période."))
    r.ajouter(pdf.titre_section("Mouvements du parc"), pdf.tableau(
        ["Mouvement", "Nombre"], [[c.libelle, c.nombre] for c in rap.mouvements_par_type],
        [0.75 * largeur, 0.25 * largeur], droite=(1,), vide="Aucun mouvement sur la période."))
    r.ajouter(pdf.indicateurs([("Valeur du parc actif", pdf.fcfa(rap.valeur_parc))], largeur / 2))
    return r.octets()
