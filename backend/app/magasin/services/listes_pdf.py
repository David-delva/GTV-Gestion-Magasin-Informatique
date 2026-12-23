"""Listes PDF du Magasin : matériel, mouvements, inventaire (mêmes données que les exports Excel)."""
from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.bases import utcnow
from app.core import pdf
from app.magasin.services import inventaires as svc_inventaires
from app.magasin.services import materiels as svc_materiels
from app.magasin.services import mouvements as svc_mouvements
from app.magasin.services.exports import LIBELLES_ETAT, LIBELLES_ETAT_PHYSIQUE
from app.magasin.services.rapports_pdf import SECTEUR


def _edition(nb: int, libelle: str, precisions: list[str]) -> str:
    texte = f"{nb} {libelle} · édité le {pdf.maintenant_local():%d/%m/%Y à %H:%M}"
    return f"{texte} · {', '.join(precisions)}" if precisions else texte


def materiels(
    db: Session, *, q: str | None = None, categorie_id: int | None = None, etat: str | None = None,
    auteur: str | None = None,
) -> bytes:
    liste = list(db.scalars(svc_materiels.requete_filtree(q=q, categorie_id=categorie_id, etat=etat)).unique())
    precisions = []
    if q:
        precisions.append(f"recherche « {q} »")
    if etat:
        precisions.append(f"état : {LIBELLES_ETAT.get(etat, etat).lower()}")
    if categorie_id is not None and liste and liste[0].categorie:
        precisions.append(f"catégorie : {liste[0].categorie.nom}")
    valeur = sum(m.valeur_achat or 0 for m in liste)
    return pdf.liste(
        "Inventaire du matériel", SECTEUR,
        ["Référence", "Désignation", "Catégorie", "Marque / modèle", "N° de série", "Emplacement", "État",
         "Achat", "Valeur d'achat"],
        [[m.reference, m.designation, m.categorie.nom if m.categorie else "",
          " ".join(x for x in (m.marque, m.modele) if x), m.numero_serie or "", m.emplacement or "",
          LIBELLES_ETAT.get(m.etat, m.etat), pdf.date_fr(m.date_achat), pdf.fcfa(m.valeur_achat)] for m in liste],
        (11, 19, 11, 12, 10, 9, 8, 8, 12),
        auteur=auteur, sous_titre=_edition(len(liste), "matériel(s)", precisions),
        droite=(8,), total=["Total", "", "", "", "", "", "", "", pdf.fcfa(valeur)] if valeur else None,
        vide="Aucun matériel ne correspond.",
    )


def _statut(m: Any, maintenant: Any) -> str:
    if svc_mouvements.est_en_retard(m, maintenant):
        return "En retard"
    return "En cours" if svc_mouvements.est_en_cours(m) else "Rendu"


def mouvements(db: Session, *, auteur: str | None = None, **filtres: Any) -> bytes:
    liste = list(db.scalars(svc_mouvements.requete_filtree(**filtres)).unique())
    maintenant = utcnow()
    precisions = []
    if filtres.get("en_retard"):
        precisions.append("en retard")
    elif filtres.get("en_cours"):
        precisions.append("en cours")
    debut: date | None = filtres.get("date_debut")
    fin: date | None = filtres.get("date_fin")
    if debut or fin:
        precisions.append(f"du {pdf.date_fr(debut) or '…'} au {pdf.date_fr(fin) or '…'}")
    return pdf.liste(
        "Mouvements de matériel", SECTEUR,
        ["N° bon", "Sortie", "Référence", "Désignation", "Emprunteur", "Service", "Motif", "Retour prévu",
         "Retour effectif", "Statut"],
        [[m.id, pdf.date_fr(m.date_mouvement), m.materiel.reference, m.materiel.designation,
          m.emprunteur.nom_complet, m.emprunteur.service or "", m.motif or "", pdf.date_fr(m.date_retour_prevue),
          pdf.date_fr(m.date_retour_effective), _statut(m, maintenant)] for m in liste],
        (6, 10, 10, 17, 14, 10, 14, 10, 10, 7),
        auteur=auteur, sous_titre=_edition(len(liste), "mouvement(s)", precisions), droite=(0,),
        alerte=[svc_mouvements.est_en_retard(m, maintenant) for m in liste],
        vide="Aucun mouvement ne correspond.",
    )


def inventaire(db: Session, ref: str, *, auteur: str | None = None) -> bytes:
    d = svc_inventaires.detail(db, ref)

    def statut(ligne: Any) -> str:
        if ligne.present:
            return "Présent"
        if ligne.etat_attendu == "en_pret":
            return "En prêt"
        return "Manquant" if d.cloture else "Non pointé"

    periode = f"Début {pdf.date_fr(d.debut)} · " + (f"clôturé le {pdf.date_fr(d.fin)}" if d.fin else "en cours")
    if d.observateur:
        periode += f" · responsable : {d.observateur}"
    return pdf.liste(
        f"Inventaire {d.reference_session}", SECTEUR,
        ["Référence", "Désignation", "Catégorie", "État enregistré", "Statut", "État constaté", "Pointé le",
         "Écart", "Remarque"],
        [[l.reference, l.designation, l.categorie_nom or "", LIBELLES_ETAT.get(l.etat_attendu, l.etat_attendu),
          statut(l), LIBELLES_ETAT_PHYSIQUE.get(l.etat_constate or "", l.etat_constate or ""),
          pdf.date_fr(l.date) if l.present else "", "Oui" if l.ecart else "", l.remarque or ""] for l in d.lignes],
        (11, 20, 12, 10, 8, 9, 10, 5, 15),
        auteur=auteur, sous_titre=periode,
        chiffres=[("Attendus", d.nb_attendus), ("Présents", d.nb_presents), ("En prêt", d.nb_en_pret),
                  ("Manquants" if d.cloture else "À pointer", d.nb_manquants), ("Écarts d'état", d.nb_ecarts)],
        alerte=[(not l.present and l.etat_attendu != "en_pret" and d.cloture) or bool(l.ecart) for l in d.lignes],
        vide="Aucun matériel dans cet inventaire.",
    )
