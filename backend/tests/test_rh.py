"""Secteur RH : dossiers, contrats, documents, périmètre du chef, comptes, corbeille, journal."""
from __future__ import annotations

import io
import zipfile
from datetime import timedelta

import pytest
from PIL import Image
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from app.core.commun import aujourd_hui_local
from tests.conftest import MDP, creer_compte_direct, login

PDF = b"%PDF-1.4\n1 0 obj << >> endobj\n%%EOF"


@pytest.fixture()
def rh(client) -> dict[str, str]:
    creer_compte_direct("adm.rh@test.ga", "admin_rh", nom_complet="Rose Admin RH")
    return login(client, "adm.rh@test.ga", MDP)


@pytest.fixture()
def gestionnaire(client) -> dict[str, str]:
    creer_compte_direct("gest.rh@test.ga", "gestionnaire_rh", nom_complet="Guy Gestionnaire")
    return login(client, "gest.rh@test.ga", MDP)


def jour(decalage: int = 0) -> str:
    return (aujourd_hui_local() + timedelta(days=decalage)).isoformat()


def creer_service(client, h, nom: str = "Rédaction", **champs) -> dict:
    r = client.post("/api/rh/services", json={"nom": nom, **champs}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def creer_agent(client, h, nom: str = "Jean Obame", **champs) -> dict:
    r = client.post("/api/rh/agents", json={"nom_complet": nom, "statut": "contractuel", **champs}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def creer_contrat(client, h, agent_id: int, debut: int = -400, fin: int | None = 30) -> dict:
    corps = {"type": "cdd", "date_debut": jour(debut), "date_fin": None if fin is None else jour(fin)}
    r = client.post(f"/api/rh/agents/{agent_id}/contrats", json=corps, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def deposer(client, h, agent_id: int, contenu: bytes = PDF, **params):
    return client.post(f"/api/rh/agents/{agent_id}/documents", content=contenu,
                       params={"nom": "piece.pdf", "categorie": "diplome", **params}, headers=h)


def test_dossier_et_historique(client, rh):
    redaction = creer_service(client, rh)
    regie = creer_service(client, rh, "Régie")
    a = creer_agent(client, rh, matricule="RH-001", service_id=redaction["id"], numero_cnss="123",
                    date_naissance="1990-05-12")
    assert a["service_nom"] == "Rédaction" and a["date_retraite"] == "2050-05-12"
    doublon = client.post("/api/rh/agents", json={"nom_complet": "X", "statut": "pigiste", "matricule": "rh-001"},
                          headers=rh)
    assert doublon.status_code == 400

    r = client.put(f"/api/rh/agents/{a['id']}", json={"service_id": regie["id"], "statut": "fonctionnaire"}, headers=rh)
    assert r.status_code == 200, r.text
    histoire = client.get(f"/api/rh/agents/{a['id']}/historique", headers=rh).json()
    assert {(e["type"], e["avant"], e["apres"]) for e in histoire if e["type"] != "creation"} == {
        ("service", "Rédaction", "Régie"), ("statut", "Contractuel", "Fonctionnaire")}
    journal = client.get("/api/rh/journal?action=AGENT_MODIFIE", headers=rh).json()["items"][0]["details"]
    assert journal["service"] == "Rédaction → Régie"


def test_listes_sans_donnees_sensibles(client, rh):
    creer_agent(client, rh, numero_cnss="CNSS-SECRET", numero_cnamgs="CNAMGS-SECRET", date_naissance="1980-01-01")
    ligne = client.get("/api/rh/agents", headers=rh).json()["items"][0]
    assert not {"numero_cnss", "numero_cnamgs", "date_naissance"} & set(ligne)
    xlsx = client.get("/api/rh/agents/export.xlsx", headers=rh)
    assert xlsx.status_code == 200
    with zipfile.ZipFile(io.BytesIO(xlsx.content)) as classeur:
        contenu = b"".join(classeur.read(n) for n in classeur.namelist())
    assert b"Jean Obame" in contenu and b"SECRET" not in contenu
    assert client.get("/api/rh/agents/export.pdf", headers=rh).content.startswith(b"%PDF")


def test_sortie_des_effectifs_et_chef(client, rh):
    service = creer_service(client, rh)
    chef = creer_agent(client, rh, "Chef", service_id=service["id"])
    assert client.put(f"/api/rh/services/{service['id']}", json={"chef_agent_id": chef["id"]}, headers=rh).status_code == 200
    sortie = {"date_sortie": jour(), "motif": "Démission"}
    assert client.post(f"/api/rh/agents/{chef['id']}/sortie", json=sortie, headers=rh).status_code == 400
    assert client.delete(f"/api/rh/agents/{chef['id']}", headers=rh).status_code == 400
    client.put(f"/api/rh/services/{service['id']}", json={"chef_agent_id": None}, headers=rh)
    r = client.post(f"/api/rh/agents/{chef['id']}/sortie", json=sortie, headers=rh)
    assert r.status_code == 200 and r.json()["actif"] is False
    assert client.post(f"/api/rh/agents/{chef['id']}/reintegration", headers=rh).json()["actif"] is True


def test_echeances_et_renouvellement(client, rh):
    a = creer_agent(client, rh)
    proche = creer_contrat(client, rh, a["id"], fin=20)
    assert proche["etat"] == "echeance" and proche["jours_restants"] == 20

    def ids(echeance: str) -> list[int]:
        return [c["id"] for c in client.get(f"/api/rh/contrats?echeance={echeance}", headers=rh).json()["items"]]

    assert ids("30") == [proche["id"]] and ids("expire") == []
    avant = client.post(f"/api/rh/contrats/{proche['id']}/renouvellement",
                        json={"type": "cdd", "date_debut": jour(-500)}, headers=rh)
    assert avant.status_code == 400
    suite = client.post(f"/api/rh/contrats/{proche['id']}/renouvellement",
                        json={"type": "cdi", "date_debut": jour(21)}, headers=rh)
    assert suite.status_code == 201, suite.text
    assert suite.json()["remplace_id"] == proche["id"]
    assert ids("30") == []
    assert client.post(f"/api/rh/contrats/{proche['id']}/renouvellement",
                       json={"type": "cdi", "date_debut": jour(40)}, headers=rh).status_code == 400
    inverse = client.post(f"/api/rh/agents/{a['id']}/contrats",
                          json={"type": "cdd", "date_debut": jour(), "date_fin": jour(-1)}, headers=rh)
    assert inverse.status_code == 422


def test_documents(client, rh, racine):
    a = creer_agent(client, rh)
    assert deposer(client, rh, a["id"], b"MZ\x00\x00programme").status_code == 400
    r = deposer(client, rh, a["id"], date_expiration=jour(10), titre="Licence")
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["etat"] == "echeance" and d["titre"] == "Licence"
    assert len(list((racine / "files" / "rh" / "documents" / str(a["id"])).iterdir())) == 1
    assert client.get(f"/api/rh/documents/{d['id']}/fichier", headers=rh).content == PDF
    actions = [j["action"] for j in client.get("/api/rh/journal", headers=rh).json()["items"]]
    assert "DOCUMENT_CONSULTE" in actions


def test_tableau_de_bord_et_perimetre_du_chef(client, rh):
    redaction = creer_service(client, rh)
    regie = creer_service(client, rh, "Régie")
    chef = creer_agent(client, rh, "Alice Chef", service_id=redaction["id"], date_naissance="1967-01-01")
    equipier = creer_agent(client, rh, "Bob Équipier", service_id=redaction["id"], telephone="077000000")
    creer_agent(client, rh, "Carl Ailleurs", service_id=regie["id"])
    client.put(f"/api/rh/services/{redaction['id']}", json={"chef_agent_id": chef["id"]}, headers=rh)
    creer_contrat(client, rh, equipier["id"], fin=-3)

    complet = client.get("/api/rh/tableau-bord", headers=rh).json()
    assert complet["perimetre"] == "tout" and complet["effectif"] == 3
    assert complet["nb_contrats_expires"] == 1 and complet["nb_retraites"] == 1

    r = client.post("/api/rh/comptes", headers=rh, json={
        "nom_complet": "Alice Chef", "email": "alice@gtv.ga", "mot_de_passe": "Provisoire@2026",
        "role": "chef_service", "agent_id": chef["id"]})
    assert r.status_code == 201, r.text
    assert r.json()["services"] == ["Rédaction"]
    h = login(client, "alice@gtv.ga", "Provisoire@2026")
    assert client.get("/api/rh/tableau-bord", headers=h).status_code == 403  # mot de passe à changer d'abord
    client.put("/api/auth/mot-de-passe", json={"ancien_mot_de_passe": "Provisoire@2026",
                                               "nouveau_mot_de_passe": "Definitif@2026"}, headers=h)
    vue = client.get("/api/rh/tableau-bord", headers=h).json()
    assert vue["perimetre"] == "service" and vue["services"] == ["Rédaction"]
    assert [m["nom_complet"] for m in vue["equipe"]] == ["Alice Chef", "Bob Équipier"]
    assert vue["contrats"] == [] and vue["documents"] == [] and vue["retraites"] == []
    for url in ("/api/rh/agents", f"/api/rh/agents/{equipier['id']}", "/api/rh/contrats", "/api/rh/documents",
                "/api/rh/comptes", "/api/rh/journal"):
        assert client.get(url, headers=h).status_code == 403, url


def test_comptes_reserves_a_la_rh(client, admin, rh):
    creer_compte_direct("mixte@test.ga", "magasinier", roles={"magasin": "magasinier", "rh": "chef_service"})
    creer_compte_direct("autre.rh@test.ga", "admin_rh")
    creer_compte_direct("mag@test.ga", "magasinier")
    comptes = {c["email"]: c for c in client.get("/api/rh/comptes", headers=rh).json()}
    assert "mag@test.ga" not in comptes  # sans rôle RH : pas listé
    assert not any(c["gerable"] for c in comptes.values())
    for email in ("admin@gtv.ga", "mixte@test.ga", "autre.rh@test.ga", "adm.rh@test.ga"):
        cible = comptes[email]["id"]
        assert client.put(f"/api/rh/comptes/{cible}", json={"actif": False}, headers=rh).status_code == 403, email
        assert client.put(f"/api/rh/comptes/{cible}/mot-de-passe", json={"nouveau_mot_de_passe": "Autre@2026x"},
                          headers=rh).status_code == 403, email
        assert client.put(f"/api/rh/comptes/{cible}/agent", json={"agent_id": None}, headers=rh).status_code == 403, email
    refus = client.post("/api/rh/comptes", headers=rh, json={
        "nom_complet": "X", "email": "x@gtv.ga", "mot_de_passe": "Provisoire@2026", "role": "admin_rh"})
    assert refus.status_code == 422
    faible = client.post("/api/rh/comptes", headers=rh, json={
        "nom_complet": "X", "email": "x@gtv.ga", "mot_de_passe": "abc", "role": "chef_service"})
    assert faible.status_code == 422

    ok = client.post("/api/rh/comptes", headers=rh, json={
        "nom_complet": "Gina", "email": "gina@gtv.ga", "mot_de_passe": "Provisoire@2026", "role": "gestionnaire_rh"})
    assert ok.status_code == 201 and ok.json()["gerable"] is True
    r = client.put(f"/api/rh/comptes/{ok.json()['id']}", json={"role": "chef_service", "actif": False}, headers=rh)
    assert r.status_code == 200 and r.json()["role"] == "chef_service" and r.json()["actif"] is False
    # Le Super Admin, lui, relie n'importe quel compte ayant un rôle RH
    a = creer_agent(client, rh, "Mixte")
    lie = client.put(f"/api/rh/comptes/{comptes['mixte@test.ga']['id']}/agent", json={"agent_id": a["id"]}, headers=admin)
    assert lie.status_code == 200 and lie.json()["agent_nom"] == "Mixte"


def test_corbeille(client, rh, gestionnaire, racine):
    a = creer_agent(client, rh, matricule="M-1")
    contrat = creer_contrat(client, gestionnaire, a["id"])
    deposer(client, gestionnaire, a["id"])
    dossier = racine / "files" / "rh" / "documents" / str(a["id"])
    assert client.delete(f"/api/rh/agents/{a['id']}", headers=gestionnaire).status_code == 204
    assert client.get("/api/rh/agents", headers=rh).json()["total"] == 0
    assert client.get("/api/rh/documents", headers=rh).json()["total"] == 0
    assert client.get(f"/api/rh/agents/{a['id']}", headers=rh).status_code == 404
    assert client.get("/api/rh/corbeille", headers=gestionnaire).status_code == 403
    assert [e["type"] for e in client.get("/api/rh/corbeille", headers=rh).json()] == ["agent"]

    url = f"/api/rh/corbeille/agent/{a['id']}"
    assert client.post(f"{url}/restauration", headers=rh).status_code == 204
    assert client.get(f"/api/rh/agents/{a['id']}", headers=rh).json()["nb_contrats"] == 1

    client.delete(f"/api/rh/contrats/{contrat['id']}", headers=rh)
    client.delete(f"/api/rh/agents/{a['id']}", headers=rh)
    assert client.post(f"/api/rh/corbeille/contrat/{contrat['id']}/restauration", headers=rh).status_code == 400
    assert client.post(f"{url}/suppression", json={"confirmation": "oui"}, headers=rh).status_code == 400
    assert dossier.is_dir()
    assert client.post(f"{url}/suppression", json={"confirmation": "SUPPRIMER"}, headers=rh).status_code == 204
    assert not dossier.exists()
    assert client.get("/api/rh/corbeille", headers=rh).json() == []
    creer_agent(client, rh, "Nouveau", matricule="M-1")  # matricule libéré


def test_journal_non_modifiable(client, rh):
    from app.bases.registre import RH

    creer_agent(client, rh)
    for requete in ("UPDATE journal SET action = 'X'", "DELETE FROM journal"):
        with RH.session() as db, pytest.raises(DatabaseError):
            db.execute(text(requete))
    assert client.get("/api/rh/journal", headers=rh).json()["total"] >= 1


def test_supervision_super_admin(client, admin, rh):
    creer_agent(client, rh)
    r = client.get("/api/admin/journaux?secteur=rh", headers=admin)
    assert r.status_code == 200 and r.json()["items"][0]["secteur"] == "rh"
    archive = client.get("/api/admin/exports/archive.zip", headers=rh)
    assert archive.status_code == 200
    with zipfile.ZipFile(io.BytesIO(archive.content)) as z:
        assert "rh/personnel.xlsx" in z.namelist()
        assert not any(n.startswith(("magasin/", "informatique/")) for n in z.namelist())


def image(format_: str = "PNG", taille: tuple[int, int] = (1600, 2400), mode: str = "RGBA", **options) -> bytes:
    sortie = io.BytesIO()
    Image.new(mode, taille, (0, 0, 0, 0) if mode == "RGBA" else (20, 40, 90)).save(sortie, format_, **options)
    return sortie.getvalue()


def test_photo(client, admin, rh, gestionnaire, racine):
    a = creer_agent(client, rh)
    url = f"/api/rh/agents/{a['id']}/photo"
    dossier = racine / "files" / "rh" / "photos" / str(a["id"])
    assert a["photo"] is None and client.get(url, headers=rh).status_code == 404
    for refus in (b"", PDF, b"\x89PNG\r\n\x1a\n" + b"\x00" * 50):
        assert client.put(url, content=refus, headers=rh).status_code == 400

    exif = Image.Exif()
    exif[0x0112] = 6  # orientation : à tourner d'un quart de tour
    exif[0x010F] = "Appareil secret"
    source = image("JPEG", (2400, 1600), "RGB", exif=exif.tobytes())
    r = client.put(url, content=source, headers=gestionnaire)
    assert r.status_code == 200, r.text
    premiere = r.json()["photo"]
    recue = client.get(url, headers=rh)
    assert recue.headers["content-type"] == "image/jpeg" and b"Appareil secret" not in recue.content
    with Image.open(io.BytesIO(recue.content)) as photo:
        assert photo.format == "JPEG" and photo.size == (800, 1200)

    # La transparence devient blanche ; l'ancienne photo est effacée
    seconde = client.put(url, content=image(), headers=rh).json()["photo"]
    assert seconde != premiere and [f.name for f in dossier.iterdir()] == [seconde]
    with Image.open(io.BytesIO(client.get(url, headers=rh).content)) as photo:
        assert photo.getpixel((0, 0)) == (255, 255, 255)
    assert client.get("/api/rh/agents", headers=rh).json()["items"][0]["photo"] == seconde

    # Sauvegarde puis restauration : la photo revient avec la base
    s = client.post("/api/admin/sauvegardes", headers=admin).json()
    with zipfile.ZipFile(io.BytesIO(client.get(f"/api/admin/sauvegardes/{s['nom']}", headers=admin).content)) as z:
        assert f"files/rh/photos/{a['id']}/{seconde}" in z.namelist()
    assert client.delete(url, headers=rh).status_code == 204
    assert client.get(url, headers=rh).status_code == 404 and not list(dossier.iterdir())
    assert client.delete(url, headers=rh).status_code == 404
    r = client.post(f"/api/admin/sauvegardes/{s['nom']}/restaurer", json={"confirmation": "RESTAURER"}, headers=admin)
    assert r.status_code == 200, r.text
    rh = login(client, "adm.rh@test.ga", MDP)
    assert client.get(url, headers=rh).status_code == 200

    # Suppression définitive de l'agent : le dossier de photos disparaît
    client.delete(f"/api/rh/agents/{a['id']}", headers=rh)
    assert client.get(url, headers=rh).status_code == 404
    client.post(f"/api/rh/corbeille/agent/{a['id']}/suppression", json={"confirmation": "SUPPRIMER"}, headers=rh)
    assert not dossier.exists()


def test_photo_reservee(client, rh):
    a = creer_agent(client, rh)
    creer_compte_direct("mag.photo@test.ga", "magasinier", nom_complet="Sans Droit")
    h = login(client, "mag.photo@test.ga", MDP)
    url = f"/api/rh/agents/{a['id']}/photo"
    assert client.get(url, headers=h).status_code == 403
    assert client.put(url, content=image(), headers=h).status_code == 403
    assert client.delete(url, headers=h).status_code == 403


def test_ancien_word_et_nouvelles_categories(client, admin, rh, racine):
    a = creer_agent(client, rh)
    ole = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 504
    word = ole + "WordDocument".encode("utf-16-le") + b"\x00" * 100
    assert deposer(client, rh, a["id"], ole, nom="classeur.xls").status_code == 400
    for categorie in ("cv", "arrete", "attestation"):
        r = deposer(client, rh, a["id"], word, nom="lettre.doc", categorie=categorie)
        assert r.status_code == 201, r.text
    d = r.json()
    assert d["type_mime"] == "application/msword" and d["nom_original"] == "lettre.doc"
    recu = client.get(f"/api/rh/documents/{d['id']}/fichier", headers=rh)
    assert recu.content == word and recu.headers["content-disposition"].startswith("attachment")
    s = client.post("/api/admin/sauvegardes", headers=admin).json()
    assert s["compteurs"]["fichiers"] == 3


def test_statut_a_preciser(client, rh):
    a = creer_agent(client, rh, statut="a_preciser")
    assert a["statut"] == "a_preciser"
    assert [x["id"] for x in client.get("/api/rh/agents?statut=a_preciser", headers=rh).json()["items"]] == [a["id"]]
    tableau = client.get("/api/rh/tableau-bord", headers=rh).json()
    assert {"libelle": "À préciser", "nombre": 1} in tableau["par_statut"]
    assert client.put(f"/api/rh/agents/{a['id']}", json={"statut": "pigiste"}, headers=rh).json()["statut"] == "pigiste"



def ajouter_dirigeant(client, h, nom: str = "Paul Ancien", **champs) -> dict:
    corps = {"nom": nom, "fonction": "Directeur général", "epoque": "rtg", "periode": "années 1990", **champs}
    r = client.post("/api/rh/direction", json=corps, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def test_historique_direction(client, admin, rh, gestionnaire, racine):
    agent = creer_agent(client, rh, "Alice Actuelle")
    client.put(f"/api/rh/agents/{agent['id']}/photo", content=image(), headers=rh)
    ancien = ajouter_dirigeant(client, gestionnaire, annee_debut=1990)
    actuel = ajouter_dirigeant(client, gestionnaire, "Alice Actuelle", epoque="gabon_television", periode="depuis 2026",
                               annee_debut=2026, en_fonction=True, agent_id=agent["id"])
    sans_date = ajouter_dirigeant(client, gestionnaire, "Sans Date", periode="début", a_confirmer=True)
    assert actuel["agent_nom"] == "Alice Actuelle" and actuel["agent_photo"] and actuel["photo"] is None
    liste = client.get("/api/rh/direction", headers=rh).json()
    assert [d["id"] for d in liste] == [actuel["id"], ancien["id"], sans_date["id"]]

    url = f"/api/rh/direction/{ancien['id']}"
    corps = {"nom": "Paul Ancien", "fonction": "Directeur", "epoque": "rtg", "periode": "1990 – 1994", "note": "  "}
    r = client.put(url, json=corps, headers=rh)
    assert r.status_code == 200 and r.json()["periode"] == "1990 – 1994" and r.json()["note"] is None
    assert client.put(url, json={**corps, "agent_id": 999999}, headers=rh).status_code == 404
    assert client.put(url, json={**corps, "periode": " "}, headers=rh).status_code == 422

    # Portrait : réenregistré en JPEG, sauvegardé puis restauré
    assert client.get(f"{url}/portrait", headers=rh).status_code == 404
    assert client.put(f"{url}/portrait", content=PDF, headers=rh).status_code == 400
    portrait = client.put(f"{url}/portrait", content=image(), headers=gestionnaire).json()["photo"]
    assert client.get(f"{url}/portrait", headers=rh).headers["content-type"] == "image/jpeg"
    dossier = racine / "files" / "rh" / "portraits" / str(ancien["id"])
    s = client.post("/api/admin/sauvegardes", headers=admin).json()
    with zipfile.ZipFile(io.BytesIO(client.get(f"/api/admin/sauvegardes/{s['nom']}", headers=admin).content)) as z:
        assert f"files/rh/portraits/{ancien['id']}/{portrait}" in z.namelist()
    assert client.delete(f"{url}/portrait", headers=rh).status_code == 204
    r = client.post(f"/api/admin/sauvegardes/{s['nom']}/restaurer", json={"confirmation": "RESTAURER"}, headers=admin)
    assert r.status_code == 200, r.text
    rh = login(client, "adm.rh@test.ga", MDP)
    assert client.get(f"{url}/portrait", headers=rh).status_code == 200

    # Corbeille : retirer, restaurer, puis supprimer définitivement
    assert client.delete(url, headers=rh).status_code == 204
    assert ancien["id"] not in [d["id"] for d in client.get("/api/rh/direction", headers=rh).json()]
    corbeille = client.get("/api/rh/corbeille", headers=rh).json()
    assert [(e["type"], e["libelle"]) for e in corbeille] == [("dirigeant", "Paul Ancien")]
    assert client.post(f"/api/rh/corbeille/dirigeant/{ancien['id']}/restauration", headers=rh).status_code == 204
    client.delete(url, headers=rh)
    r = client.post(f"/api/rh/corbeille/dirigeant/{ancien['id']}/suppression",
                    json={"confirmation": "SUPPRIMER"}, headers=rh)
    assert r.status_code == 204, r.text
    assert not dossier.exists()

    # Fiche à la corbeille : le lien est masqué ; fiche supprimée définitivement : le lien est retiré
    client.delete(f"/api/rh/agents/{agent['id']}", headers=rh)
    ligne = client.get("/api/rh/direction", headers=rh).json()[0]
    assert (ligne["agent_id"], ligne["agent_nom"], ligne["agent_photo"]) == (agent["id"], None, None)
    client.post(f"/api/rh/corbeille/agent/{agent['id']}/suppression", json={"confirmation": "SUPPRIMER"}, headers=rh)
    ligne = client.get("/api/rh/direction", headers=rh).json()[0]
    assert ligne["nom"] == "Alice Actuelle" and ligne["agent_id"] is None


def test_historique_reserve(client, rh):
    d = ajouter_dirigeant(client, rh)
    creer_compte_direct("mag.histoire@test.ga", "magasinier", nom_complet="Sans Droit")
    h = login(client, "mag.histoire@test.ga", MDP)
    assert client.get("/api/rh/direction", headers=h).status_code == 403
    assert client.delete(f"/api/rh/direction/{d['id']}", headers=h).status_code == 403


def test_historique_sur_base_existante(client, rh):
    """Une base RH créée avant cet écran reçoit la table au démarrage, sans rien perdre."""
    from app.bases.registre import RH

    creer_agent(client, rh)
    with RH.engine().begin() as cnx:
        cnx.execute(text("DROP TABLE dirigeants"))
    RH.initialiser()
    assert client.get("/api/rh/direction", headers=rh).json() == []
    assert client.get("/api/rh/agents", headers=rh).json()["total"] == 1
