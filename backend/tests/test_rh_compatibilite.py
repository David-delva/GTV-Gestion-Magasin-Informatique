"""Passage d'une installation sans secteur RH (2.0.0) : démarrage, anciennes sauvegardes, import."""
from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import zipfile
from pathlib import Path

from tests.conftest import MDP, creer_compte_direct, login
from tests.test_import_gtvstock import creer_gtvstock
from tests.test_rh import PDF, creer_agent, deposer

OK = {"confirmation": "RESTAURER"}


def _auth_en_2_0(chemin: Path) -> None:
    """Remet la base Auth dans son état 2.0.0 : contrainte sans RH, schéma en version 1."""
    cnx = sqlite3.connect(chemin)
    try:
        cnx.executescript(
            "CREATE TABLE ancienne (id INTEGER NOT NULL, compte_id INTEGER NOT NULL, secteur VARCHAR(20) NOT NULL,"
            " role VARCHAR(30) NOT NULL, PRIMARY KEY (id),"
            " CONSTRAINT ux_roles_comptes_secteur UNIQUE (compte_id, secteur),"
            " CONSTRAINT ck_roles_comptes_secteur CHECK (secteur IN ('magasin', 'informatique')),"
            " FOREIGN KEY(compte_id) REFERENCES comptes (id) ON DELETE CASCADE);"
            "INSERT INTO ancienne SELECT * FROM roles_comptes WHERE secteur <> 'rh';"
            "DROP TABLE roles_comptes; ALTER TABLE ancienne RENAME TO roles_comptes;"
            "DELETE FROM schema_version; INSERT INTO schema_version VALUES (1, '2026-01-01');"
        )
        cnx.commit()
    finally:
        cnx.close()


def test_demarrage_apres_mise_a_jour(client, admin, racine):
    from app.bases.registre import AUTH, RH, fermer_tout, fichiers_absents
    from app.main import diagnostic_demarrage

    creer_compte_direct("mag@test.ga", "magasinier")
    fermer_tout()
    _auth_en_2_0(AUTH.chemin)
    for fichier in RH.chemin.parent.glob("gtv_rh.db*"):
        fichier.unlink()

    assert fichiers_absents() == []
    assert diagnostic_demarrage() == []
    cnx = sqlite3.connect(AUTH.chemin)
    try:
        assert cnx.execute("SELECT MAX(version) FROM schema_version").fetchone()[0] == 2
        assert cnx.execute("SELECT secteur, role FROM roles_comptes").fetchall() == [("magasin", "magasinier")]
        cnx.execute("INSERT INTO roles_comptes (compte_id, secteur, role) VALUES (1, 'rh', 'admin_rh')")
    finally:
        cnx.close()
    # Une fois migrée, la disparition de la base RH est bien signalée
    fermer_tout()
    for fichier in RH.chemin.parent.glob("gtv_rh.db*"):
        fichier.unlink()
    assert fichiers_absents() == ["Base RH"]


def _en_archive_2_0(source: bytes, dossier: Path, *, auth_ancienne: bool = True) -> bytes:
    """Refait une sauvegarde sans base RH (et avec une base Auth 2.0.0 par défaut)."""
    sortie = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(source)) as origine, zipfile.ZipFile(sortie, "w") as cible:
        manifeste = json.loads(origine.read("manifest.json"))
        for nom in list(manifeste["fichiers"]):
            if nom.startswith(("data/rh/", "files/rh/")):
                del manifeste["fichiers"][nom]
                continue
            contenu = origine.read(nom)
            if nom == "data/auth/gtv_auth.db" and auth_ancienne:
                copie = dossier / "auth_ancienne.db"
                copie.write_bytes(contenu)
                _auth_en_2_0(copie)
                contenu = copie.read_bytes()
                manifeste["fichiers"][nom] = {"sha256": hashlib.sha256(contenu).hexdigest(), "taille": len(contenu)}
            cible.writestr(nom, contenu)
        cible.writestr("manifest.json", json.dumps(manifeste))
    return sortie.getvalue()


def _sauvegarder(client, admin) -> bytes:
    nom = client.post("/api/admin/sauvegardes", headers=admin).json()["nom"]
    return client.get(f"/api/admin/sauvegardes/{nom}", headers=admin).content


def _restaurer(client, admin, contenu: bytes):
    from app.config import dossier_sauvegardes

    nom = "gtvgestion_20260101_000000_manuelle.zip"
    (dossier_sauvegardes() / nom).write_bytes(contenu)
    return client.post(f"/api/admin/sauvegardes/{nom}/restaurer", json=OK, headers=admin)


def test_sauvegarde_et_restauration_avec_la_rh(client, admin, racine):
    a = creer_agent(client, admin, "Avant sauvegarde")
    deposer(client, admin, a["id"])
    archive = _sauvegarder(client, admin)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        noms = z.namelist()
    assert "data/rh/gtv_rh.db" in noms and any(n.startswith(f"files/rh/documents/{a['id']}/") for n in noms)
    creer_agent(client, admin, "Après sauvegarde")
    r = _restaurer(client, admin, archive)
    assert r.status_code == 200, r.text
    h = login(client, "admin@gtv.ga", "Admin@2026")
    assert [x["nom_complet"] for x in client.get("/api/rh/agents", headers=h).json()["items"]] == ["Avant sauvegarde"]
    d = client.get("/api/rh/documents", headers=h).json()["items"][0]
    assert client.get(f"/api/rh/documents/{d['id']}/fichier", headers=h).content == PDF


def test_restauration_ancienne_sauvegarde_garde_la_rh(client, admin, racine, tmp_path):
    archive = _en_archive_2_0(_sauvegarder(client, admin), tmp_path)
    r = client.post("/api/rh/comptes", headers=admin, json={
        "nom_complet": "Gina", "email": "gina@gtv.ga", "mot_de_passe": MDP, "role": "gestionnaire_rh"})
    a = creer_agent(client, admin, "Saisi après")
    deposer(client, admin, a["id"])
    client.put(f"/api/rh/comptes/{r.json()['id']}/agent", json={"agent_id": a["id"]}, headers=admin)

    r = _restaurer(client, admin, archive)
    assert r.status_code == 200, r.text
    assert any("données RH actuelles sont conservées" in c for c in r.json()["controles"])
    h = login(client, "admin@gtv.ga", "Admin@2026")
    assert [x["nom_complet"] for x in client.get("/api/rh/agents", headers=h).json()["items"]] == ["Saisi après"]
    d = client.get("/api/rh/documents", headers=h).json()["items"][0]
    assert client.get(f"/api/rh/documents/{d['id']}/fichier", headers=h).content == PDF
    assert all(c["agent_id"] is None for c in client.get("/api/rh/comptes", headers=h).json())


def test_sauvegarde_recente_sans_base_rh_refusee(client, admin, tmp_path):
    archive = _en_archive_2_0(_sauvegarder(client, admin), tmp_path, auth_ancienne=False)
    r = _restaurer(client, admin, archive)
    assert r.status_code == 400 and "rh absente" in r.json()["detail"]


def test_import_gtvstock_garde_la_rh(client, admin, racine, tmp_path):
    a = creer_agent(client, admin, "Présent avant import")
    deposer(client, admin, a["id"])
    source = creer_gtvstock(tmp_path / "ancienne")
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        z.writestr("manifest.json", json.dumps({"application": "GTV Stock", "version": "1.1.0"}))
        for f in source.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(source).as_posix())
    r = client.post("/api/admin/import-gtvstock/fichier", content=tampon.getvalue(), headers=admin)
    assert r.status_code == 200, r.text
    h = login(client, "admin@gtv.ga", "Admin@2026")
    assert [x["nom_complet"] for x in client.get("/api/rh/agents", headers=h).json()["items"]] == ["Présent avant import"]
    d = client.get("/api/rh/documents", headers=h).json()["items"][0]
    assert client.get(f"/api/rh/documents/{d['id']}/fichier", headers=h).content == PDF
