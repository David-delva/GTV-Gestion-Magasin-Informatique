"""Listes PDF (toutes les listes exportables en Excel) et archives ZIP « Tout exporter »."""
from __future__ import annotations

import io
import zipfile

from sqlalchemy import select

from app.informatique.models import Journal as JournalInfo
from app.magasin.models import Journal as JournalMagasin
from tests.conftest import creer_materiel, dans, entete_profil
from tests.test_informatique import API, _agent, _equipement
from tests.test_rapports_pdf import _pdf_valide


def _zip(r) -> zipfile.ZipFile:  # type: ignore[no-untyped-def]
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/zip"
    assert "attachment" in r.headers["content-disposition"] and ".zip" in r.headers["content-disposition"]
    assert r.headers["cache-control"] == "no-store"
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    assert zf.testzip() is None
    return zf


def test_listes_pdf_magasin(client, admin, magasinier, emprunteur):
    m = creer_materiel(client, admin, reference="GTV-CAM-701", designation="Caméra <i>FX3</i> & (kit)",
                       valeur_achat=2_000_000)
    creer_materiel(client, admin, reference="GTV-SON-701", designation="Micro", valeur_achat=100_000)
    r = client.post("/api/magasin/mouvements/sortie", headers=magasinier, json={
        "materiel_id": m["id"], "emprunteur_id": emprunteur.id, "motif": "Plateau", "date_retour_prevue": dans(4)})
    assert r.status_code == 201, r.text

    texte = _pdf_valide(client.get("/api/magasin/exports/materiels.pdf", headers=magasinier))
    assert "Inventaire du matériel" in texte and "GTV-CAM-701" in texte and "GTV-SON-701" in texte
    assert "Caméra <i>FX3</i> & (kit)" in texte  # saisie imprimée telle quelle
    assert "2 100 000 FCFA" in texte  # total

    # Les filtres de la liste s'appliquent aussi au PDF
    texte = _pdf_valide(client.get("/api/magasin/exports/materiels.pdf", headers=magasinier,
                                   params={"etat": "en_pret"}))
    assert "GTV-CAM-701" in texte and "GTV-SON-701" not in texte and "état : en prêt" in texte

    texte = _pdf_valide(client.get("/api/magasin/exports/mouvements.pdf", headers=magasinier,
                                   params={"en_cours": True}))
    assert "Mouvements de matériel" in texte and "Marie Emprunteuse" in texte and "En cours" in texte

    r = client.get("/api/magasin/exports/mouvements.pdf", headers=magasinier,
                   params={"date_debut": "2026-12-31", "date_fin": "2026-01-01"})
    assert r.status_code == 400

    ref = client.post("/api/magasin/inventaires", json={}, headers=magasinier).json()["reference_session"]
    texte = _pdf_valide(client.get(f"/api/magasin/exports/inventaires/{ref}.pdf", headers=magasinier))
    assert f"Inventaire {ref}" in texte and "GTV-SON-701" in texte and "Non pointé" in texte


def test_listes_pdf_informatique(client, technicien):
    e = _equipement(client, technicien, numero_serie="SN-LST-1", valeur_achat=700_000, service="Régie")
    r = client.post(f"{API}/interventions", headers=technicien, json={
        "equipement_id": e["id"], "type": "panne", "priorite": "urgente", "description": "Ventilateur bruyant"})
    assert r.status_code == 201, r.text

    texte = _pdf_valide(client.get(f"{API}/exports/equipements.pdf", headers=technicien))
    assert "Parc informatique" in texte and e["identifiant"] in texte and "SN-LST-1" in texte
    assert "700 000 FCFA" in texte
    texte = _pdf_valide(client.get(f"{API}/exports/equipements.pdf", headers=technicien,
                                   params={"service": "Compta"}))
    assert e["identifiant"] not in texte and "Aucun équipement ne correspond." in texte

    texte = _pdf_valide(client.get(f"{API}/exports/interventions.pdf", headers=technicien))
    assert "Ventilateur bruyant" in texte and "Urgente" in texte
    assert "Affectations et prêts" in _pdf_valide(client.get(f"{API}/exports/affectations.pdf", headers=technicien))
    assert "Logiciels et licences" in _pdf_valide(client.get(f"{API}/exports/logiciels.pdf", headers=technicien))


def test_archive_magasin(client, admin, magasinier, db):
    creer_materiel(client, admin, reference="GTV-ARC-001", designation="Trépied")
    ref = client.post("/api/magasin/inventaires", json={}, headers=magasinier).json()["reference_session"]
    zf = _zip(client.get("/api/magasin/exports/archive.zip", headers=magasinier))
    noms = set(zf.namelist())
    assert {"LISEZMOI.txt", "etat_du_stock.pdf", "rapport_activite.pdf", "rapport_activite.xlsx", "materiel.pdf",
            "materiel.xlsx", "mouvements.pdf", "mouvements.xlsx", f"inventaires/inventaire_{ref}.pdf",
            f"inventaires/inventaire_{ref}.xlsx"} <= noms
    for nom in noms:
        contenu = zf.read(nom)
        if nom.endswith(".pdf"):
            assert contenu.startswith(b"%PDF-")
        elif nom.endswith(".xlsx"):
            assert contenu.startswith(b"PK")
    sommaire = zf.read("LISEZMOI.txt").decode("utf-8-sig")
    assert "export complet du Magasin" in sommaire and "Paul Magasin" in sommaire
    journal = db.scalars(select(JournalMagasin).where(JournalMagasin.action == "EXPORT_ARCHIVE")).all()
    assert len(journal) == 1


def test_archive_informatique(client, technicien, db_info):
    _equipement(client, technicien)
    zf = _zip(client.get(f"{API}/exports/archive.zip", headers=technicien))
    assert {"LISEZMOI.txt", "etat_du_parc.pdf", "rapport_activite.pdf", "parc_informatique.pdf",
            "parc_informatique.xlsx", "affectations.pdf", "affectations.xlsx", "interventions.pdf",
            "interventions.xlsx", "logiciels.pdf", "logiciels.xlsx", "fiches_affectation_agents.pdf"} <= set(zf.namelist())
    assert db_info.scalars(select(JournalInfo).where(JournalInfo.action == "EXPORT_ARCHIVE")).first() is not None


def test_archive_generale_selon_les_droits(client, admin):
    # Super Admin : les deux secteurs
    noms = _zip(client.get("/api/admin/exports/archive.zip", headers=admin)).namelist()
    assert any(n.startswith("magasin/") for n in noms) and any(n.startswith("informatique/") for n in noms)
    # Magasinier : seulement le Magasin
    noms = _zip(client.get("/api/admin/exports/archive.zip", headers=entete_profil(client, "magasinier"))).namelist()
    assert any(n.startswith("magasin/") for n in noms) and not any(n.startswith("informatique/") for n in noms)
    # Technicien : seulement l'Informatique
    noms = _zip(client.get("/api/admin/exports/archive.zip", headers=entete_profil(client, "technicien"))).namelist()
    assert not any(n.startswith("magasin/") for n in noms) and any(n.startswith("informatique/") for n in noms)


def test_exports_masse_droits(client):
    tech = entete_profil(client, "technicien")
    mag = entete_profil(client, "magasinier")
    assert client.get("/api/magasin/exports/archive.zip", headers=tech).status_code == 403
    assert client.get("/api/magasin/exports/materiels.pdf", headers=tech).status_code == 403
    assert client.get(f"{API}/exports/archive.zip", headers=mag).status_code == 403
    assert client.get(f"{API}/exports/equipements.pdf", headers=mag).status_code == 403
    assert client.get("/api/admin/exports/archive.zip").status_code == 401


def test_fiche_individuelle_affectation(client, technicien, magasinier):
    a = _agent(client, technicien, nom="Aline <b>Mba</b>", matricule="MLE-42", fonction="Journaliste")
    b = _agent(client, technicien, nom="Brice Ndong", service="Production")
    _agent(client, technicien, nom="Carine Sans Materiel")
    pc = _equipement(client, technicien, numero_serie="SN-FICHE-1")
    ecran = _equipement(client, technicien, numero_serie="SN-FICHE-2")
    for e in (pc, ecran):
        r = client.post(f"{API}/equipements/{e['id']}/affecter", json={"agent_id": a["id"]}, headers=technicien)
        assert r.status_code == 201, r.text
    # L'écran passe à Brice : il apparaît dans le matériel restitué d'Aline
    assert client.post(f"{API}/equipements/{ecran['id']}/transferer", json={"agent_id": b["id"]},
                       headers=technicien).status_code == 201

    r = client.get(f"{API}/agents/{a['id']}/fiche.pdf", headers=technicien)
    assert "fiche_affectation_Aline_b_Mba_b_" in r.headers["content-disposition"]
    texte = _pdf_valide(r)
    assert "Aline <b>Mba</b>" in texte and "MLE-42" in texte and "Journaliste" in texte  # saisie telle quelle
    assert "Matériel détenu (1)" in texte and "SN-FICHE-1" in texte
    assert "Matériel restitué (1)" in texte and ecran["identifiant"] in texte
    assert "Engagement" in texte and "Le service informatique" in texte

    # Fiches groupées : seulement les agents qui détiennent du matériel, un par page
    texte = _pdf_valide(client.get(f"{API}/agents/fiches.pdf", headers=technicien))
    assert "Aline <b>Mba</b>" in texte and "Brice Ndong" in texte and "Carine Sans Materiel" not in texte
    texte = _pdf_valide(client.get(f"{API}/agents/fiches.pdf", headers=technicien, params={"tous": True}))
    assert "Carine Sans Materiel" in texte
    texte = _pdf_valide(client.get(f"{API}/agents/fiches.pdf", headers=technicien, params={"service": "Production"}))
    assert "Brice Ndong" in texte and "Aline" not in texte

    assert client.get(f"{API}/agents/999999/fiche.pdf", headers=technicien).status_code == 404
    assert client.get(f"{API}/agents/{a['id']}/fiche.pdf", headers=magasinier).status_code == 403
    assert client.get(f"{API}/agents/fiches.pdf").status_code == 401
