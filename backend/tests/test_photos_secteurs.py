"""Photos des agents (Informatique) et des emprunteurs (Magasin), et mise à jour des bases existantes."""
from __future__ import annotations

import io
import zipfile

import pytest
from PIL import Image
from sqlalchemy import text

from tests.conftest import ADMIN_EMAIL, ADMIN_MDP, MDP, creer_compte_direct, login

# adresse, dossier des fichiers, profil en lecture seule, profil d'un autre secteur
SECTEURS = [
    ("/api/informatique/agents", "informatique/agents", "consultation_info", "magasinier"),
    ("/api/magasin/emprunteurs", "magasin/emprunteurs", "consultation", "technicien"),
]


def image() -> bytes:
    sortie = io.BytesIO()
    Image.new("RGB", (600, 900), (20, 40, 90)).save(sortie, "PNG")
    return sortie.getvalue()


def creer(client, h, url: str, nom: str = "Paul Essai", **champs) -> dict:
    r = client.post(url, json={"nom_complet": nom, **champs}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


@pytest.mark.parametrize(("liste", "dossier", "_lecteur", "_autre"), SECTEURS)
def test_photo(client, admin, racine, liste, dossier, _lecteur, _autre):
    personne = creer(client, admin, liste)
    url = f"{liste}/{personne['id']}/photo"
    assert personne["photo"] is None and client.get(url, headers=admin).status_code == 404
    assert client.put(url, content=b"%PDF-1.4", headers=admin).status_code == 400

    premiere = client.put(url, content=image(), headers=admin).json()["photo"]
    recue = client.get(url, headers=admin)
    assert recue.headers["content-type"] == "image/jpeg"
    seconde = client.put(url, content=image(), headers=admin).json()["photo"]
    repertoire = racine / "files" / dossier / str(personne["id"])
    assert seconde != premiere and [f.name for f in repertoire.iterdir()] == [seconde]
    assert client.get(liste, headers=admin).json()["items"][0]["photo"] == seconde

    # Sauvegarde puis restauration : la photo revient avec la base
    s = client.post("/api/admin/sauvegardes", headers=admin).json()
    with zipfile.ZipFile(io.BytesIO(client.get(f"/api/admin/sauvegardes/{s['nom']}", headers=admin).content)) as z:
        assert f"files/{dossier}/{personne['id']}/{seconde}" in z.namelist()
    assert client.delete(url, headers=admin).status_code == 204
    assert client.delete(url, headers=admin).status_code == 404 and not list(repertoire.iterdir())
    r = client.post(f"/api/admin/sauvegardes/{s['nom']}/restaurer", json={"confirmation": "RESTAURER"}, headers=admin)
    assert r.status_code == 200, r.text
    assert client.get(url, headers=login(client, ADMIN_EMAIL, ADMIN_MDP)).status_code == 200


@pytest.mark.parametrize(("liste", "_dossier", "lecteur", "autre"), SECTEURS)
def test_photo_droits(client, admin, liste, _dossier, lecteur, autre):
    url = f"{liste}/{creer(client, admin, liste)['id']}/photo"
    client.put(url, content=image(), headers=admin)
    for profil in (lecteur, autre):
        creer_compte_direct(f"{profil}@photo.ga", profil)
    lecture = login(client, f"{lecteur}@photo.ga", MDP)
    assert client.get(url, headers=lecture).status_code == 200
    assert client.put(url, content=image(), headers=lecture).status_code == 403
    assert client.delete(url, headers=lecture).status_code == 403
    assert client.get(url, headers=login(client, f"{autre}@photo.ga", MDP)).status_code == 403


def test_filtre_service_des_emprunteurs(client, admin):
    creer(client, admin, "/api/magasin/emprunteurs", "Ana Une", service="Production")
    creer(client, admin, "/api/magasin/emprunteurs", "Bob Deux", service="Régie")
    r = client.get("/api/magasin/emprunteurs", params={"service": "production"}, headers=admin)
    assert [e["nom_complet"] for e in r.json()["items"]] == ["Ana Une"]


@pytest.mark.parametrize(("nom", "table", "ancienne"), [("INFORMATIQUE", "agents", 1), ("MAGASIN", "emprunteurs", 3)])
def test_base_existante_recoit_la_photo(client, nom, table, ancienne):
    from app.bases import registre

    base = getattr(registre, nom)
    with base.engine().begin() as cnx:
        cnx.execute(text(f"ALTER TABLE {table} DROP COLUMN photo"))
        cnx.execute(text("DELETE FROM schema_version"))
        cnx.execute(text("INSERT INTO schema_version VALUES (:v, '2026-01-01')"), {"v": ancienne})
        cnx.execute(text(f"INSERT INTO {table} (nom_complet, actif) VALUES ('Ancien', 1)"))
    base.fermer()
    base.initialiser()
    with base.engine().connect() as cnx:
        assert cnx.execute(text("SELECT MAX(version) FROM schema_version")).scalar() == base.version
        assert cnx.execute(text(f"SELECT nom_complet, photo FROM {table}")).all() == [("Ancien", None)]
