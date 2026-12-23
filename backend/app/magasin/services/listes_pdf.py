"""Listes PDF du Magasin : matériel, mouvements, réservations, inventaire (mêmes données que les exports Excel)."""
from __future__ import annotations

from datetime import date
from xml.sax.saxutils import escape
from typing import Any

from sqlalchemy.orm import Session

from app.bases import utcnow
from app.core import pdf
from app.magasin.services import inventaires as svc_inventaires
from app.magasin.services import materiels as svc_materiels
from app.magasin.services import mouvements as svc_mouvements
from app.magasin.services import reservations as svc_reservations
from app.magasin.services.exports import LIBELLES_ETAT, LIBELLES_ETAT_PHYSIQUE
from app.magasin.services.rapports_pdf import SECTEUR


def _edition(nb: int, libelle: str, precisions: list[str]) -> str:
    texte = f"{nb} {libelle} · édité le {pdf.maintenant_local():%d/%m/%Y à %H:%M}"
    return f"{texte} · {', '.join(precisions)}" if precisions else texte


def materiels(
    db: Session, *, q: str | None = None, categorie_id: int | None = None, etat: str | None = None,
    ids: list[int] | None = None, auteur: str | None = None,
) -> bytes:
    liste = list(db.scalars(svc_materiels.requete_filtree(q=q, categorie_id=categorie_id, etat=etat, ids=ids)).unique())
    precisions = ["sélection"] if ids else []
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


LIBELLES_STATUT_RESERVATION = {
    "confirmee": "Confirmée",
    "honoree": "Honorée",
    "annulee": "Annulée",
    "non_honoree": "Non honorée",
}


def reservations(db: Session, *, auteur: str | None = None, ids: list[int] | None = None, **filtres: Any) -> bytes:
    requete = svc_reservations.requete_filtree(**filtres)
    if ids:
        requete = requete.where(svc_reservations.Reservation.id.in_(ids))
    liste = list(db.scalars(requete).unique())
    maintenant = utcnow()
    precisions = []
    if filtres.get("statut"):
        precisions.append(LIBELLES_STATUT_RESERVATION.get(filtres["statut"], filtres["statut"]).lower())
    if filtres.get("du") or filtres.get("au"):
        precisions.append(f"du {pdf.date_fr(filtres.get('du')) or '…'} au {pdf.date_fr(filtres.get('au')) or '…'}")
    statuts = [svc_reservations.statut_calcule(r, maintenant) for r in liste]
    return pdf.liste(
        "Réservations de matériel", SECTEUR,
        ["N°", "Début", "Fin", "Emprunteur", "Service", "Motif", "Matériel", "Statut", "Créée par"],
        [[r.numero, pdf.date_fr(r.date_debut), pdf.date_fr(r.date_fin), r.emprunteur.nom_complet,
          r.emprunteur.service or "", r.motif,
          ", ".join(ligne.materiel.reference for ligne in r.lignes),
          LIBELLES_STATUT_RESERVATION.get(s, s), r.cree_par or ""] for r, s in zip(liste, statuts)],
        (9, 10, 10, 13, 9, 15, 18, 7, 9),
        auteur=auteur, sous_titre=_edition(len(liste), "réservation(s)", precisions),
        alerte=[s == "non_honoree" for s in statuts],
        vide="Aucune réservation ne correspond.",
    )


def preparation(db: Session, reservation_id: int, *, auteur: str | None = None) -> bytes:
    """Liste de préparation d'une réservation : le magasinier coche chaque matériel puis fait signer."""
    from reportlab.lib.units import mm
    from reportlab.platypus import KeepTogether, Paragraph, Spacer, Table, TableStyle

    r = svc_reservations.get(db, reservation_id)
    statut = svc_reservations.statut_calcule(r)
    rapport = pdf.Rapport(f"Liste de préparation {r.numero}", SECTEUR, auteur=auteur,
                          sous_titre=f"Réservation {LIBELLES_STATUT_RESERVATION.get(statut, statut).lower()} · "
                                     f"créée par {r.cree_par or '—'} le {pdf.date_fr(r.created_at)}")
    largeur = rapport.largeur_utile
    rapport.ajouter(pdf.indicateurs([
        ("Emprunteur", r.emprunteur.nom_complet),
        ("Service", r.emprunteur.service or "—"),
        ("Début", pdf.date_fr(r.date_debut)),
        ("Fin", pdf.date_fr(r.date_fin)),
    ], largeur))
    details = f"<b>Motif :</b> {escape(r.motif)}"
    if r.emprunteur.telephone:
        details += f" · <b>Téléphone :</b> {escape(r.emprunteur.telephone)}"
    rapport.ajouter(Paragraph(details, pdf.TEXTE))
    if r.remarque:
        rapport.ajouter(Paragraph(f"<b>Remarque :</b> {escape(r.remarque)}", pdf.TEXTE))
    rapport.ajouter(pdf.titre_section(f"Matériel à préparer ({len(r.lignes)})"))
    rapport.ajouter(pdf.tableau(
        ["N°", "Référence", "Désignation", "Catégorie", "Emplacement", "État actuel", "Prêt"],
        [[str(n), ligne.materiel.reference, ligne.materiel.designation,
          ligne.materiel.categorie.nom if ligne.materiel.categorie else "", ligne.materiel.emplacement or "",
          LIBELLES_ETAT.get(ligne.materiel.etat, ligne.materiel.etat),
          f"Sorti (bon n° {ligne.mouvement_id})" if ligne.mouvement_id else "[   ]"]
         for n, ligne in enumerate(r.lignes, 1)],
        [largeur * p for p in (0.05, 0.15, 0.27, 0.14, 0.15, 0.12, 0.12)],
        alerte=[ligne.materiel.etat in ("en_reparation", "hors_service") for ligne in r.lignes],
    ))

    style = pdf.TEXTE

    def cadre(qui: str) -> list[Paragraph]:
        return [Paragraph(f"<b>{escape(qui)}</b>", style),
                Paragraph("Nom : ......................................................", style),
                Paragraph("Date : ......... / ......... / ...............", style),
                Paragraph("Signature :", style)]

    cadres = Table([[cadre("Le magasinier"), "", cadre("L'emprunteur")]],
                   colWidths=[largeur / 2 - 3 * mm, 6 * mm, largeur / 2 - 3 * mm], rowHeights=[32 * mm])
    cadres.setStyle(TableStyle([
        ("BOX", (0, 0), (0, 0), 0.6, pdf.GRIS),
        ("BOX", (2, 0), (2, 0), 0.6, pdf.GRIS),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
    ]))
    rapport.ajouter(KeepTogether([
        Spacer(1, 4 * mm),
        Paragraph("Le matériel coché a été préparé, contrôlé et remis à l'emprunteur, qui s'engage à le "
                  f"restituer en bon état au plus tard le {pdf.date_fr(r.date_fin)}.", style),
        Spacer(1, 3 * mm),
        cadres,
    ]))
    return rapport.octets()
