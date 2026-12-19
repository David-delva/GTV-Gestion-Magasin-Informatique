"""Rapports PDF : Magasin (état du stock, période) et Informatique (état du parc, période)."""
from __future__ import annotations

import base64
import re
import zlib

from tests.conftest import creer_materiel, dans, entete_profil
from tests.test_informatique import API, _equipement


def _texte_pdf(contenu: bytes) -> str:
    """Texte brut des flux de pages (décompressés) : suffisant pour vérifier ce qui est imprimé."""
    morceaux = []
    for flux in re.findall(rb"(?<!end)stream\r?\n(.*?)\r?\n?endstream", contenu, re.S):
        try:
            if flux.rstrip().endswith(b"~>"):  # /ASCII85Decode puis /FlateDecode (réglage par défaut de reportlab)
                flux = base64.a85decode(flux.rstrip()[:-2].replace(b"\n", b"").replace(b"\r", b""))
            morceaux.append(zlib.decompress(flux))
        except (ValueError, zlib.error):
            continue  # image ou flux binaire
    brut = b"\n".join(morceaux).replace(b") Tj (", b"")  # fragments d'une même ligne
    # Chaînes PDF : échappements octaux (accents en WinAnsi) et parenthèses
    brut = re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m.group(1), 8)]), brut)
    brut = brut.replace(rb"\(", b"(").replace(rb"\)", b")").replace(rb"\\", b"\\")
    return brut.decode("cp1252", errors="replace")


def _pdf_valide(r) -> str:  # type: ignore[no-untyped-def]
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert "attachment" in r.headers["content-disposition"] and ".pdf" in r.headers["content-disposition"]
    assert r.headers["cache-control"] == "no-store"
    assert r.content.startswith(b"%PDF-") and r.content.rstrip().endswith(b"%%EOF")
    return _texte_pdf(r.content)


def test_etat_stock_magasin(client, admin, magasinier, emprunteur):
    m1 = creer_materiel(client, admin, reference="GTV-CAM-900", designation="Caméra <b>Sony</b> & (FX6)",
                        valeur_achat=4_500_000)
    creer_materiel(client, admin, reference="GTV-SON-900", designation="Micro HF", valeur_achat=450_000)
    r = client.post("/api/magasin/mouvements/sortie", headers=magasinier, json={
        "materiel_id": m1["id"], "emprunteur_id": emprunteur.id, "motif": "Reportage", "date_retour_prevue": dans(6)})
    assert r.status_code == 201, r.text
    texte = _pdf_valide(client.get("/api/magasin/exports/etat-stock.pdf", headers=magasinier))
    assert "État du stock" in texte and "Gabon Télévision" in texte
    assert "GTV-CAM-900" in texte and "GTV-SON-900" in texte
    # Le contenu saisi est imprimé tel quel, sans être interprété comme balisage
    assert "Caméra <b>Sony</b> & (FX6)" in texte
    assert "Marie Emprunteuse" in texte
    assert "4 950 000 FCFA" in texte
    assert "Paul Magasin" in texte  # auteur dans le pied de page


def test_rapport_periode_magasin(client, admin):
    texte = _pdf_valide(client.get("/api/magasin/exports/rapport.pdf", headers=admin,
                                   params={"date_debut": "2026-01-01", "date_fin": "2026-12-31"}))
    assert "Rapport d'activité" in texte and "01/01/2026" in texte and "31/12/2026" in texte
    assert "Aucune sortie sur la période." in texte
    r = client.get("/api/magasin/exports/rapport.pdf", headers=admin,
                   params={"date_debut": "2026-12-31", "date_fin": "2026-01-01"})
    assert r.status_code == 400


def test_etat_parc_informatique(client, technicien):
    e = _equipement(client, technicien, numero_serie="SN-PDF-1", valeur_achat=650_000, service="Régie")
    r = client.post(f"{API}/interventions", headers=technicien, json={
        "equipement_id": e["id"], "type": "panne", "priorite": "urgente", "description": "Écran noir (alimentation)",
        "immobilise": True})
    assert r.status_code == 201, r.text
    texte = _pdf_valide(client.get(f"{API}/exports/etat-parc.pdf", headers=technicien))
    assert "État du parc informatique" in texte
    assert e["identifiant"] in texte and "SN-PDF-1" in texte and "Régie" in texte
    assert "Écran noir (alimentation)" in texte and "Urgente" in texte
    assert "650 000 FCFA" in texte


def test_rapport_periode_informatique(client, technicien):
    texte = _pdf_valide(client.get(f"{API}/exports/rapport.pdf", headers=technicien))
    assert "Rapport d'activité informatique" in texte and "Depuis la mise en service" in texte


def test_pdf_droits_par_secteur(client):
    tech = entete_profil(client, "technicien")
    mag = entete_profil(client, "magasinier")
    assert client.get("/api/magasin/exports/etat-stock.pdf", headers=tech).status_code == 403
    assert client.get(f"{API}/exports/etat-parc.pdf", headers=mag).status_code == 403
    assert client.get("/api/magasin/exports/etat-stock.pdf").status_code == 401
