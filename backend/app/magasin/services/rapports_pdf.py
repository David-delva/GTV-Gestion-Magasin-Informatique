"""Rapports PDF du Magasin : état du stock et rapport d'activité d'une période."""
from __future__ import annotations

from collections import defaultdict
from datetime import date

from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Spacer
from sqlalchemy.orm import Session

from app.bases import utcnow
from app.core import pdf
from app.magasin.services import materiels as svc_materiels
from app.magasin.services import mouvements as svc_mouvements
from app.magasin.services import stats as svc_stats
from app.magasin.services.exports import LIBELLES_ETAT, LIBELLES_ETAT_PHYSIQUE

SECTEUR = "Secteur Magasin"


def etat_stock(db: Session, *, auteur: str | None = None) -> bytes:
    """Photographie du stock : chiffres clés, répartition par catégorie, prêts en cours, liste complète."""
    materiels = list(db.scalars(svc_materiels.requete_filtree()).unique())
    maintenant = utcnow()
    en_cours = list(db.scalars(svc_mouvements.requete_filtree(en_cours=True)).unique())
    retards = [m for m in en_cours if svc_mouvements.est_en_retard(m, maintenant)]
    par_etat = {etat: 0 for etat in LIBELLES_ETAT}
    for m in materiels:
        par_etat[m.etat] = par_etat.get(m.etat, 0) + 1
    valeur = sum(m.valeur_achat or 0 for m in materiels)

    r = pdf.Rapport("État du stock", SECTEUR, paysage=True, auteur=auteur)
    largeur = r.largeur_utile
    r.ajouter(pdf.indicateurs([
        ("Matériels", len(materiels)),
        ("Disponibles", par_etat.get("disponible", 0)),
        ("En prêt", par_etat.get("en_pret", 0)),
        ("En réparation", par_etat.get("en_reparation", 0)),
        ("Hors service", par_etat.get("hors_service", 0)),
        ("Prêts en retard", len(retards)),
        ("Valeur d'achat", pdf.fcfa(valeur)),
    ], largeur))

    # Répartition par catégorie
    cat: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for m in materiels:
        nom = m.categorie.nom if m.categorie else svc_stats.SANS_CATEGORIE
        cat[nom]["total"] += 1
        cat[nom][m.etat] += 1
        cat[nom]["valeur"] += m.valeur_achat or 0
    lignes_cat = [[nom, c["total"], c["disponible"], c["en_pret"], c["en_reparation"], c["hors_service"],
                   pdf.fcfa(c["valeur"])] for nom, c in sorted(cat.items())]
    r.ajouter(pdf.titre_section("Répartition par catégorie"), pdf.tableau(
        ["Catégorie", "Total", "Disponibles", "En prêt", "En réparation", "Hors service", "Valeur d'achat"],
        lignes_cat, [w * largeur for w in (0.31, 0.09, 0.11, 0.1, 0.11, 0.11, 0.17)],
        droite=(1, 2, 3, 4, 5, 6),
        total=["Total", len(materiels), par_etat.get("disponible", 0), par_etat.get("en_pret", 0),
               par_etat.get("en_reparation", 0), par_etat.get("hors_service", 0), pdf.fcfa(valeur)],
    ))

    # Prêts en cours, retards en rouge
    r.ajouter(pdf.titre_section(f"Prêts en cours ({len(en_cours)}, dont {len(retards)} en retard)"), pdf.tableau(
        ["N° bon", "Référence", "Désignation", "Emprunteur", "Service", "Sortie", "Retour prévu", "État sortie"],
        [[m.id, m.materiel.reference, m.materiel.designation, m.emprunteur.nom_complet, m.emprunteur.service or "",
          pdf.date_fr(m.date_mouvement), pdf.date_fr(m.date_retour_prevue),
          LIBELLES_ETAT_PHYSIQUE.get(m.etat_sortie or "", m.etat_sortie or "")] for m in en_cours],
        [w * largeur for w in (0.07, 0.12, 0.2, 0.17, 0.12, 0.11, 0.11, 0.1)],
        droite=(0,), vide="Aucun matériel en prêt.",
        alerte=[svc_mouvements.est_en_retard(m, maintenant) for m in en_cours],
    ))

    r.ajouter(PageBreak(), pdf.titre_section(f"Liste du matériel ({len(materiels)})"), pdf.tableau(
        ["Référence", "Désignation", "Catégorie", "Marque / modèle", "N° de série", "Emplacement", "État",
         "Valeur d'achat"],
        [[m.reference, m.designation, m.categorie.nom if m.categorie else "",
          " ".join(x for x in (m.marque, m.modele) if x), m.numero_serie or "", m.emplacement or "",
          LIBELLES_ETAT.get(m.etat, m.etat), pdf.fcfa(m.valeur_achat)] for m in materiels],
        [w * largeur for w in (0.11, 0.21, 0.13, 0.14, 0.11, 0.11, 0.09, 0.1)],
        droite=(7,), vide="Aucun matériel enregistré.",
    ))
    return r.octets()


def rapport_periode(db: Session, date_debut: date | None, date_fin: date | None, *,
                    auteur: str | None = None) -> bytes:
    """Activité sur une période : sorties, retours, retards, matériels et emprunteurs les plus sollicités."""
    rap = svc_stats.rapports(db, date_debut, date_fin)
    r = pdf.Rapport("Rapport d'activité", SECTEUR, auteur=auteur,
                    sous_titre=f"Période du {pdf.date_fr(rap.date_debut)} au {pdf.date_fr(rap.date_fin)}")
    largeur = r.largeur_utile
    duree = f"{rap.duree_moyenne_heures:.1f} h".replace(".", ",") if rap.duree_moyenne_heures is not None else "-"
    r.ajouter(pdf.indicateurs([
        ("Sorties", rap.nb_sorties), ("Retours", rap.nb_retours), ("Retards", rap.nb_retards),
        ("Durée moyenne", duree),
    ], largeur))
    r.ajouter(pdf.titre_section("Sorties par catégorie"), pdf.tableau(
        ["Catégorie", "Sorties"], [[c.categorie, c.nb_sorties] for c in rap.par_categorie],
        [0.75 * largeur, 0.25 * largeur], droite=(1,), vide="Aucune sortie sur la période."))
    r.ajouter(pdf.titre_section("Matériels les plus sortis"), pdf.tableau(
        ["Référence", "Désignation", "Sorties"],
        [[t.reference, t.designation, t.nb_sorties] for t in rap.top_materiels],
        [0.25 * largeur, 0.55 * largeur, 0.2 * largeur], droite=(2,), vide="Aucune sortie sur la période."))
    r.ajouter(pdf.titre_section("Emprunteurs les plus actifs"), pdf.tableau(
        ["Emprunteur", "Service", "Sorties"],
        [[t.nom_complet, t.service or "", t.nb_sorties] for t in rap.top_emprunteurs],
        [0.45 * largeur, 0.35 * largeur, 0.2 * largeur], droite=(2,), vide="Aucune sortie sur la période."))
    r.ajouter(Spacer(1, 4 * mm))
    return r.octets()
