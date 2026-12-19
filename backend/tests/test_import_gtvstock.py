"""Import de GTV Stock 1.1.0 : assistant de premier lancement, Super Admin, contrôles, refus sans dégât."""
from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import zipfile
from pathlib import Path

import pytest

from tests.conftest import ADMIN_EMAIL, ADMIN_MDP, login
from tests.test_images import PNG

SCHEMA_GTVSTOCK = """
CREATE TABLE categories (id INTEGER PRIMARY KEY, nom VARCHAR(100) NOT NULL UNIQUE, description TEXT,
    prefixe VARCHAR(10));
CREATE UNIQUE INDEX ux_categories_prefixe ON categories (prefixe);
CREATE TABLE materiels (id INTEGER PRIMARY KEY, code_barre VARCHAR(64) UNIQUE, reference VARCHAR(100) NOT NULL,
    designation VARCHAR(200) NOT NULL, categorie_id INTEGER REFERENCES categories(id), etat VARCHAR(20) NOT NULL,
    date_achat DATE, valeur_achat INTEGER, notes TEXT, created_at DATETIME NOT NULL);
CREATE TABLE utilisateurs (id INTEGER PRIMARY KEY, nom_complet VARCHAR(150) NOT NULL, service VARCHAR(100),
    email VARCHAR(150) UNIQUE, telephone VARCHAR(30), role VARCHAR(20) NOT NULL, password_hash VARCHAR(100),
    peut_se_connecter BOOLEAN NOT NULL, actif BOOLEAN NOT NULL, doit_changer_mdp BOOLEAN NOT NULL DEFAULT 0);
CREATE TABLE mouvements (id INTEGER PRIMARY KEY, materiel_id INTEGER NOT NULL REFERENCES materiels(id),
    utilisateur_id INTEGER NOT NULL REFERENCES utilisateurs(id), type_mouvement VARCHAR(10) NOT NULL,
    date_mouvement DATETIME NOT NULL, motif TEXT, etat_sortie VARCHAR(20), etat_retour VARCHAR(20),
    date_retour_prevue DATETIME, date_retour_effective DATETIME, remarque TEXT, valide_par VARCHAR(150));
CREATE TABLE inventaires (id INTEGER PRIMARY KEY, materiel_id INTEGER NOT NULL REFERENCES materiels(id),
    reference_session VARCHAR(100), date_inventaire DATETIME NOT NULL, present BOOLEAN NOT NULL,
    etat_constate VARCHAR(20), observateur VARCHAR(150), remarque TEXT);
CREATE TABLE journal (id INTEGER PRIMARY KEY, date DATETIME NOT NULL, utilisateur_id INTEGER
    REFERENCES utilisateurs(id) ON DELETE SET NULL, utilisateur_nom VARCHAR(150), action VARCHAR(40) NOT NULL,
    entite VARCHAR(30), entite_id VARCHAR(100), details TEXT);
"""


def creer_gtvstock(dossier: Path, *, orphelin: bool = False) -> Path:
    """Base GTV Stock 1.1.0 représentative : comptes, emprunteurs, prêts, inventaire, journal, photo."""
    from app.core.security import hash_password

    dossier.mkdir(parents=True, exist_ok=True)
    cnx = sqlite3.connect(dossier / "gtv_stock.db")
    cnx.executescript(SCHEMA_GTVSTOCK)
    cnx.executemany("INSERT INTO categories VALUES (?, ?, ?, ?)", [
        (1, "Caméras & optiques", "Prise de vue", "CAM"), (2, "Son & micros", None, "SON"), (3, "Drones", None, None)])
    cnx.executemany("INSERT INTO materiels VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
        (1, "2000000000015", "GTV-CAM-001", "Caméra Sony FX6", 1, "en_pret", "2024-01-10", 4500000, None,
         "2024-01-10 08:00:00.000000"),
        (2, "2000000000022", "GTV-SON-001", "Micro HF", 2, "disponible", None, 450000, "Rayure",
         "2024-02-01 09:30:00.000000"),
        (3, None, "ANCIEN-7", "Trépied", None, "hors_service", None, None, None, "2023-05-05 10:00:00.000000"),
    ])
    cnx.executemany("INSERT INTO utilisateurs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
        (1, "Administrateur", "Magasin", "admin@gtv.ga", None, "admin", hash_password("Admin@2026"), 1, 1, 1),
        (2, "Paul Magasin", "Magasin", "paul@gtv.ga", "+241 01", "magasinier", hash_password("PaulPerso2025"), 1, 1, 0),
        (3, "Chef Service", "Production", "chef@gtv.ga", None, "chef", hash_password("Chef@2026"), 1, 1, 0),
        (4, "Marie Reporter", "Rédaction", None, "+241 02", "employe", None, 0, 1, 0),
    ])
    cnx.executemany("INSERT INTO mouvements VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
        (1, 1, 4, "SORTIE", "2026-11-01 08:00:00.000000", "Reportage", "bon", None, "2026-11-02 18:00:00.000000",
         None, None, "Paul Magasin"),
        (2, 2, 4, "SORTIE", "2026-10-01 08:00:00.000000", "Plateau", "neuf", "bon", "2026-10-02 18:00:00.000000",
         "2026-10-02 17:00:00.000000", None, "Paul Magasin"),
    ] + ([(3, 2, 99, "SORTIE", "2026-09-01 08:00:00.000000", None, None, None, None, None, None, None)]
         if orphelin else []))
    cnx.execute("INSERT INTO inventaires VALUES (1, 2, 'INV-20261001-0900', '2026-10-01 09:00:00.000000', 1, 'bon', "
                "'Paul Magasin', NULL)")
    cnx.executemany("INSERT INTO journal (date, utilisateur_id, utilisateur_nom, action, entite, entite_id, details) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)", [
        ("2026-10-01 07:59:00.000000", 2, "Paul Magasin", "CONNEXION", "utilisateur", "2", None),
        ("2026-10-01 08:00:00.000000", 2, "Paul Magasin", "SORTIE", "mouvement", "2",
         json.dumps({"materiel": "GTV-SON-001"})),
        ("2026-10-01 08:05:00.000000", 1, "Administrateur", "UTILISATEUR_CREE", "utilisateur", "4", None),
    ])
    cnx.commit()
    cnx.close()
    photo = dossier / "images" / "1" / ("a" * 32 + ".png")
    photo.parent.mkdir(parents=True)
    photo.write_bytes(PNG)
    return dossier


def _empreintes(dossier: Path) -> dict[str, str]:
    return {f.relative_to(dossier).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(dossier.rglob("*")) if f.is_file()}


@pytest.fixture()
def gtvstock(racine: Path) -> Path:
    return creer_gtvstock(racine.parent / "GTVStock")


def test_import_par_l_assistant(gtvstock, client_brut, racine):
    avant = _empreintes(gtvstock)
    etat = client_brut.get("/api/auth/etat-installation").json()
    assert etat["gtvstock_detecte"] == str(gtvstock) and etat["installe"] is False
    assert client_brut.post("/api/auth/installation/import-gtvstock", json={"confirmation": False}).status_code == 400
    r = client_brut.post("/api/auth/installation/import-gtvstock", json={"confirmation": True})
    assert r.status_code == 200, r.text
    rapport = r.json()
    assert rapport["ok"] is True and rapport["ecarts"] == []
    assert rapport["compteurs_importes"]["materiels"] == 3 and rapport["compteurs_importes"]["emprunteurs"] == 4
    assert rapport["compteurs_importes"]["prets_en_cours"] == 1 and rapport["compteurs_importes"]["photos"] == 1
    assert rapport["compteurs_importes"]["valeur_achat"] == 4950000
    assert sorted(rapport["comptes_desactives"]) == ["admin@gtv.ga", "chef@gtv.ga"]
    assert len(rapport["comptes_importes"]) == 3
    assert (racine / "logs" / rapport["fichier_rapport"]).is_file()
    # La source n'a pas bougé
    assert _empreintes(gtvstock) == avant
    # Comptes : mot de passe connu → désactivé ; mot de passe personnel → conservé (même hachage bcrypt)
    assert client_brut.post("/api/auth/login", json={"email": "admin@gtv.ga", "password": "Admin@2026"}).status_code == 401
    h = login(client_brut, "paul@gtv.ga", "PaulPerso2025")
    moi = client_brut.get("/api/auth/me", headers=h).json()
    assert moi["roles"]["magasin"] == "magasinier" and "magasin.mouvements" in moi["permissions"]
    # Données reprises avec les mêmes identifiants
    m = client_brut.get("/api/magasin/materiels/1", headers=h).json()
    assert m["reference"] == "GTV-CAM-001" and m["etat"] == "en_pret"
    en_cours = client_brut.get("/api/magasin/mouvements/en-cours", headers=h).json()
    assert len(en_cours) == 1 and en_cours[0]["emprunteur_nom"] == "Marie Reporter"
    assert len(client_brut.get("/api/magasin/materiels/1/images", headers=h).json()) == 1
    cats = {c["nom"]: c["prefixe"] for c in client_brut.get("/api/magasin/categories", headers=h).json()}
    assert cats["Drones"] == "DRO" and len(cats) == 3
    # L'assistant crée ensuite le Super Admin : l'ancien compte admin importé le devient
    r = client_brut.post("/api/auth/installation", json={"nom_complet": "Administrateur", "email": ADMIN_EMAIL,
                                                         "password": "NouveauAdmin2026"})
    assert r.status_code == 201
    admin = login(client_brut, ADMIN_EMAIL, "NouveauAdmin2026")
    assert client_brut.get("/api/auth/me", headers=admin).json()["super_admin"] is True
    # Journal réparti : connexion → sécurité, sortie → Magasin
    j = client_brut.get("/api/admin/journaux", params={"page_size": 200}, headers=admin).json()["items"]
    secteurs = {(x["secteur"], x["action"]) for x in j}
    assert ("securite", "CONNEXION") in secteurs and ("magasin", "SORTIE") in secteurs
    assert ("magasin", "EMPRUNTEUR_CREE") in secteurs and ("magasin", "IMPORT_GTVSTOCK") in secteurs
    assert ("securite", "IMPORT_GTVSTOCK") in secteurs
    # Assistant fermé une fois installé
    assert client_brut.post("/api/auth/installation/import-gtvstock", json={"confirmation": True}).status_code == 409


def test_import_zip_par_le_super_admin(client, admin, racine, tmp_path):
    source = creer_gtvstock(tmp_path / "ancienne")
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        z.writestr("manifest.json", json.dumps({"application": "GTV Stock", "version": "1.1.0"}))
        z.write(source / "gtv_stock.db", "gtv_stock.db")
        z.write(source / "images" / "1" / ("a" * 32 + ".png"), f"images/1/{'a' * 32}.png")
    r = client.post("/api/admin/import-gtvstock/fichier", content=tampon.getvalue(), headers=admin)
    assert r.status_code == 200, r.text
    rapport = r.json()
    # admin@gtv.ga existe déjà (Super Admin) : conservé tel quel
    assert any("admin@gtv.ga" in a for a in rapport["avertissements"])
    assert len(rapport["comptes_importes"]) == 2
    headers = login(client, ADMIN_EMAIL, ADMIN_MDP)  # sessions fermées par l'import
    assert client.get("/api/magasin/materiels", headers=headers).json()["total"] == 3
    # Une seconde fois : la base Magasin n'est plus vide
    r = client.post("/api/admin/import-gtvstock/fichier", content=tampon.getvalue(), headers=headers)
    assert r.status_code == 409


def test_import_reserve_super_admin(client, admin_magasin, magasinier):
    for h in (admin_magasin, magasinier):
        assert client.post("/api/admin/import-gtvstock", json={"confirmation": True}, headers=h).status_code == 403


def test_import_avec_ecart_refuse_sans_rien_modifier(client_brut, racine):
    creer_gtvstock(racine.parent / "GTVStock", orphelin=True)
    r = client_brut.post("/api/auth/installation/import-gtvstock", json={"confirmation": True})
    assert r.status_code == 400
    assert "rapport" in r.json()["detail"]
    rapports = list((racine / "logs").glob("migration_*.json"))
    assert len(rapports) == 1
    contenu = json.loads(rapports[0].read_text(encoding="utf-8"))
    assert contenu["ok"] is False and contenu["ecarts"]
    etat = client_brut.get("/api/auth/etat-installation").json()
    assert etat["magasin_vide"] is True
    assert not list(racine.glob(".preparation_*"))


def test_import_source_endommagee(client_brut, racine):
    dossier = racine.parent / "GTVStock"
    dossier.mkdir()
    (dossier / "gtv_stock.db").write_bytes(b"SQLite format 3\x00" + b"\x00" * 200)
    r = client_brut.post("/api/auth/installation/import-gtvstock", json={"confirmation": True})
    assert r.status_code == 400
    assert client_brut.get("/api/auth/etat-installation").json()["magasin_vide"] is True


def test_import_sans_gtvstock(client_brut):
    r = client_brut.post("/api/auth/installation/import-gtvstock", json={"confirmation": True})
    assert r.status_code == 404


def test_zip_qui_n_est_pas_gtvstock(client_brut):
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        z.writestr("manifest.json", json.dumps({"application": "GTV Gestion"}))
    r = client_brut.post("/api/auth/installation/import-gtvstock-fichier", content=tampon.getvalue())
    assert r.status_code == 400 and "GTV Stock" in r.json()["detail"]
