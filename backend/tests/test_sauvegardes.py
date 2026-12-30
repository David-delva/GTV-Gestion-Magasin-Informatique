"""Sauvegarde complète (3 bases + fichiers), copie externe, restauration vérifiée."""
from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import zipfile
from pathlib import Path

from app.admin.services import sauvegardes as svc
from tests.conftest import ADMIN_EMAIL, ADMIN_MDP, creer_materiel, login
from tests.test_images import PNG

OK = {"confirmation": "RESTAURER"}


def _creer(client, headers) -> dict:
    r = client.post("/api/admin/sauvegardes", headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def _noms(client, headers) -> list[str]:
    return [s["nom"] for s in client.get("/api/admin/sauvegardes", headers=headers).json()["sauvegardes"]]


def test_sauvegarde_contenu(client, admin):
    m = creer_materiel(client, admin, reference="SAUV-1")
    client.post(f"/api/magasin/materiels/{m['id']}/images", content=PNG, headers=admin)
    s = _creer(client, admin)
    assert s["nom"].startswith("gtvgestion_") and s["nom"].endswith("_manuelle.zip")
    assert s["automatique"] is False and s["type"] == "manuelle"
    assert s["compteurs"]["materiels"] == 1 and s["compteurs"]["comptes"] == 1
    assert s["copie_externe"] is None
    r = client.get(f"/api/admin/sauvegardes/{s['nom']}", headers=admin)
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(r.content)) as archive:
        noms = set(archive.namelist())
        manifeste = json.loads(archive.read("manifest.json"))
        for nom, infos in manifeste["fichiers"].items():
            assert hashlib.sha256(archive.read(nom)).hexdigest() == infos["sha256"]
    assert {"data/auth/gtv_auth.db", "data/magasin/gtv_magasin.db", "data/informatique/gtv_informatique.db"} <= noms
    assert any(n.startswith(f"files/magasin/photos/{m['id']}/") for n in noms)
    assert manifeste["application"] == "GTV Gestion"
    assert manifeste["compteurs"]["fichiers"] == 1
    assert set(manifeste["schemas"]) == {"auth", "magasin", "informatique", "rh"}
    assert _noms(client, admin) == [s["nom"]]


def test_admins_de_secteur_creent_sans_restaurer(client, admin, admin_magasin, admin_info):
    for h in (admin_magasin, admin_info):
        nom = _creer(client, h)["nom"]
        assert nom in _noms(client, h)
        url = f"/api/admin/sauvegardes/{nom}"
        # L'archive contient toutes les bases : ni lecture, ni suppression, ni copie, ni restauration
        assert client.get(url, headers=h).status_code == 403
        assert client.delete(url, headers=h).status_code == 403
        assert client.post(f"{url}/copier-externe", headers=h).status_code == 403
        assert client.post(f"{url}/restaurer", json=OK, headers=h).status_code == 403
        assert client.post("/api/admin/sauvegardes/restaurer-fichier?confirmation=RESTAURER", content=b"x",
                           headers=h).status_code == 403
        assert nom in _noms(client, admin)


def test_sauvegardes_refusees_aux_autres_roles(client, magasinier, chef, technicien):
    for h in (magasinier, chef, technicien):
        assert client.get("/api/admin/sauvegardes", headers=h).status_code == 403
        assert client.post("/api/admin/sauvegardes", headers=h).status_code == 403


def test_noms_invalides(client, admin):
    for nom in ("..%2Fgtv_auth.db", "gtv_magasin.db", "gtvstock_20260101_000000_auto.zip",
                "gtvgestion_20260101_000000_inconnu.zip"):
        assert client.get(f"/api/admin/sauvegardes/{nom}", headers=admin).status_code == 404
        assert client.post(f"/api/admin/sauvegardes/{nom}/restaurer", json=OK, headers=admin).status_code == 404


def test_rotation_auto_seulement(client, admin):
    client.put("/api/admin/parametres", json={"sauvegarde_retention": 3}, headers=admin)
    manuelle = _creer(client, admin)
    for _ in range(5):
        svc.creer("auto")
    noms = _noms(client, admin)
    assert len([n for n in noms if "_auto" in n]) == 3
    assert manuelle["nom"] in noms


def test_sauvegarde_auto_si_necessaire(client, admin):
    assert svc.sauvegarde_auto_si_necessaire() is not None
    assert svc.sauvegarde_auto_si_necessaire() is None  # intervalle non écoulé
    etat = client.get("/api/admin/sauvegardes", headers=admin).json()
    assert etat["derniere_auto_ok"] is True
    client.put("/api/admin/parametres", json={"sauvegarde_auto": False}, headers=admin)
    assert svc.sauvegarde_auto_si_necessaire() is None


def test_alerte_sans_destination_externe(client, admin):
    _creer(client, admin)
    alerte = client.get("/api/admin/sauvegardes", headers=admin).json()["alerte"]
    assert "destination externe" in alerte


def test_copie_externe_verifiee(client, admin, tmp_path):
    cle = tmp_path / "cle_usb"
    cle.mkdir()
    assert client.post("/api/admin/sauvegardes/tester-destination", json={"destination": str(cle)},
                       headers=admin).status_code == 200
    client.put("/api/admin/parametres", json={"destination_externe": str(cle)}, headers=admin)
    s = _creer(client, admin)
    assert s["copie_externe"] is True
    copie = cle / "GTVGestion-sauvegardes" / s["nom"]
    assert copie.is_file()
    assert svc.empreinte(copie) == svc.empreinte(Path(svc.chemin(s["nom"])))
    etat = client.get("/api/admin/sauvegardes", headers=admin).json()
    assert etat["copie_externe"]["ok"] is True and etat["alerte"] is None


def test_copie_externe_absente_signalee(client, admin, tmp_path, db_auth):
    absente = tmp_path / "cle_debranchee"
    assert client.post("/api/admin/sauvegardes/tester-destination", json={"destination": str(absente)},
                       headers=admin).status_code == 400
    client.put("/api/admin/parametres", json={"destination_externe": str(absente)}, headers=admin)
    s = _creer(client, admin)
    # La sauvegarde locale existe, la copie externe est signalée en échec
    assert s["copie_externe"] is False
    etat = client.get("/api/admin/sauvegardes", headers=admin).json()
    assert etat["copie_externe"]["ok"] is False and "introuvable" in etat["alerte"]
    r = client.post(f"/api/admin/sauvegardes/{s['nom']}/copier-externe", headers=admin)
    assert r.status_code == 400
    from sqlalchemy import select

    from app.auth.models import JournalSecurite

    actions = [j.action for j in db_auth.scalars(select(JournalSecurite))]
    assert "COPIE_EXTERNE_ECHEC" in actions


def test_restauration_aller_retour(client, admin, db_auth):
    m = creer_materiel(client, admin, reference="AVANT")
    client.post(f"/api/magasin/materiels/{m['id']}/images", content=PNG, headers=admin)
    s = _creer(client, admin)

    creer_materiel(client, admin, reference="APRES")
    photo = client.get(f"/api/magasin/materiels/{m['id']}/images", headers=admin).json()[0]["nom"]
    client.delete(f"/api/magasin/materiels/{m['id']}/images/{photo}", headers=admin)
    client.post("/api/admin/comptes", headers=admin, json={
        "nom_complet": "Après", "email": "apres@test.ga", "password": "Motdepasse1", "roles": {"magasin": "consultation"}})

    # Sans confirmation : refusé, rien ne change
    r = client.post(f"/api/admin/sauvegardes/{s['nom']}/restaurer", json={"confirmation": "oui"}, headers=admin)
    assert r.status_code == 400

    r = client.post(f"/api/admin/sauvegardes/{s['nom']}/restaurer", json=OK, headers=admin)
    assert r.status_code == 200, r.text
    resultat = r.json()
    assert "réussie" in resultat["message"] and "_securite" in resultat["sauvegarde_de_securite"]
    assert any("SHA-256" in c for c in resultat["controles"])

    # Toutes les sessions sont fermées
    assert client.get("/api/magasin/materiels", headers=admin).status_code == 401
    headers = login(client, ADMIN_EMAIL, ADMIN_MDP)
    refs = [x["reference"] for x in client.get("/api/magasin/materiels", headers=headers).json()["items"]]
    assert refs == ["AVANT"]
    assert len(client.get(f"/api/magasin/materiels/{m['id']}/images", headers=headers).json()) == 1
    # Les 3 bases reviennent ensemble : le compte créé après la sauvegarde n'existe plus
    assert client.post("/api/auth/login", json={"email": "apres@test.ga", "password": "Motdepasse1"}).status_code == 401
    assert any("_securite" in n for n in _noms(client, headers))
    from sqlalchemy import select

    from app.auth.models import JournalSecurite
    from app.bases.registre import AUTH

    with AUTH.session() as session:
        assert "RESTAURATION" in [j.action for j in session.scalars(select(JournalSecurite))]


def test_restauration_depuis_fichier(client, admin):
    creer_materiel(client, admin, reference="FICHIER")
    s = _creer(client, admin)
    contenu = client.get(f"/api/admin/sauvegardes/{s['nom']}", headers=admin).content
    creer_materiel(client, admin, reference="PERDU")
    r = client.post("/api/admin/sauvegardes/restaurer-fichier", content=contenu, headers=admin)
    assert r.status_code == 400  # confirmation absente
    r = client.post("/api/admin/sauvegardes/restaurer-fichier", params={"confirmation": "RESTAURER"},
                    content=contenu, headers=admin)
    assert r.status_code == 200, r.text
    headers = login(client, ADMIN_EMAIL, ADMIN_MDP)
    refs = [x["reference"] for x in client.get("/api/magasin/materiels", headers=headers).json()["items"]]
    assert refs == ["FICHIER"]


def _restaurer_fichier(client, admin, contenu: bytes):
    return client.post("/api/admin/sauvegardes/restaurer-fichier", params={"confirmation": "RESTAURER"},
                       content=contenu, headers=admin)


def test_restauration_fichier_invalide(client, admin, racine):
    creer_materiel(client, admin, reference="INTACT")
    r = _restaurer_fichier(client, admin, b"pas un zip")
    assert r.status_code == 400 and "GTV Gestion" in r.json()["detail"]

    # Ancienne sauvegarde GTV Stock : orientée vers l'import
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as archive:
        archive.writestr("manifest.json", json.dumps({"application": "GTV Stock"}))
        archive.writestr("gtv_stock.db", b"x")
    r = _restaurer_fichier(client, admin, tampon.getvalue())
    assert r.status_code == 400 and "Importer depuis GTV Stock" in r.json()["detail"]

    # Archive dont un fichier a été altéré : empreinte refusée
    s = _creer(client, admin)
    original = client.get(f"/api/admin/sauvegardes/{s['nom']}", headers=admin).content
    altere = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(original)) as src, zipfile.ZipFile(altere, "w") as dst:
        for nom in src.namelist():
            donnees = src.read(nom)
            if nom == "data/magasin/gtv_magasin.db":
                donnees = donnees[:-10] + b"0123456789"
            dst.writestr(nom, donnees)
    r = _restaurer_fichier(client, admin, altere.getvalue())
    assert r.status_code == 400 and "empreinte" in r.json()["detail"]

    # Chemin malveillant dans l'archive
    piege = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(original)) as src, zipfile.ZipFile(piege, "w") as dst:
        manifeste = json.loads(src.read("manifest.json"))
        manifeste["fichiers"]["../../evil.txt"] = {"sha256": hashlib.sha256(b"x").hexdigest(), "taille": 1}
        for nom in src.namelist():
            if nom != "manifest.json":
                dst.writestr(nom, src.read(nom))
        dst.writestr("../../evil.txt", b"x")
        dst.writestr("manifest.json", json.dumps(manifeste))
    r = _restaurer_fichier(client, admin, piege.getvalue())
    assert r.status_code == 400
    assert not (racine.parent / "evil.txt").exists()

    # Rien n'a changé, aucun résidu
    assert client.get("/api/magasin/materiels", headers=admin).json()["items"][0]["reference"] == "INTACT"
    assert not list((racine / "backups").glob(".import_*"))
    assert not list(racine.glob(".preparation_*"))


def test_restauration_base_corrompue_retour_arriere(client, admin, racine):
    """Archive aux empreintes cohérentes mais base SQLite illisible : refusée, données d'origine intactes."""
    creer_materiel(client, admin, reference="ORIGINE")
    s = _creer(client, admin)
    original = client.get(f"/api/admin/sauvegardes/{s['nom']}", headers=admin).content
    corrompue = b"SQLite format 3\x00" + b"\xff" * 8192
    piege = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(original)) as src, zipfile.ZipFile(piege, "w") as dst:
        manifeste = json.loads(src.read("manifest.json"))
        manifeste["fichiers"]["data/magasin/gtv_magasin.db"] = {
            "sha256": hashlib.sha256(corrompue).hexdigest(), "taille": len(corrompue)}
        for nom in src.namelist():
            if nom == "data/magasin/gtv_magasin.db":
                dst.writestr(nom, corrompue)
            elif nom != "manifest.json":
                dst.writestr(nom, src.read(nom))
        dst.writestr("manifest.json", json.dumps(manifeste))
    r = _restaurer_fichier(client, admin, piege.getvalue())
    assert r.status_code == 400, r.text
    assert client.get("/api/magasin/materiels", headers=admin).json()["items"][0]["reference"] == "ORIGINE"
    cnx = sqlite3.connect(racine / "data" / "magasin" / "gtv_magasin.db")
    assert cnx.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    cnx.close()


def test_supprimer_sauvegarde(client, admin):
    s = _creer(client, admin)
    assert client.delete(f"/api/admin/sauvegardes/{s['nom']}", headers=admin).status_code == 204
    assert _noms(client, admin) == []


def test_remplacement_interrompu_repris_au_demarrage(client, admin, racine):
    """Simule un arrêt brutal pendant le remplacement : au démarrage, l'état d'origine revient."""
    from fastapi.testclient import TestClient

    from app.bases.registre import fermer_tout
    from app.main import create_app

    creer_materiel(client, admin, reference="ORIGINE")
    fermer_tout()
    ancien = racine / ".avant_bascule_20260101_000000"
    ancien.mkdir()
    (racine / "data").rename(ancien / "data")
    (racine / "files").rename(ancien / "files")
    (racine / "data").mkdir()  # remplacement à moitié fait : nouvelles données incomplètes
    with TestClient(create_app(), base_url="http://127.0.0.1") as neuf:
        h = login(neuf, ADMIN_EMAIL, ADMIN_MDP)
        refs = [x["reference"] for x in neuf.get("/api/magasin/materiels", headers=h).json()["items"]]
    assert refs == ["ORIGINE"]
    assert not list(racine.glob(".avant_bascule_*")) and not list(racine.glob(".echec_*"))
