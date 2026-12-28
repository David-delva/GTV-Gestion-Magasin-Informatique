"""v2 : tri des listes, actions en masse, export d'une sélection, recherche globale (Ctrl+K)."""
from __future__ import annotations

from app.magasin.models import Journal
from tests.conftest import creer_materiel, entete_profil

API_INFO = "/api/informatique"


def _equipement(client, headers, **kw):
    types = client.get(f"{API_INFO}/types", headers=headers).json()
    corps = {"type_id": types[0]["id"], "marque": "Dell", "modele": "Latitude", **kw}
    r = client.post(f"{API_INFO}/equipements", json=corps, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


# ---------- Tri ----------
def test_tri_materiels(client, magasinier):
    for ref, des in (("B-1", "Zoom"), ("A-1", "Micro"), ("C-1", "Caméra")):
        creer_materiel(client, magasinier, reference=ref, designation=des)
    url = "/api/magasin/materiels"
    refs = lambda tri: [m["reference"] for m in client.get(f"{url}?tri={tri}", headers=magasinier).json()["items"]]  # noqa: E731
    assert refs("reference") == ["A-1", "B-1", "C-1"]
    assert refs("-reference") == ["C-1", "B-1", "A-1"]
    assert refs("designation") == ["C-1", "A-1", "B-1"]
    r = client.get(f"{url}?tri=password", headers=magasinier)
    assert r.status_code == 400 and "colonnes possibles" in r.json()["detail"]


def test_tri_sur_toutes_les_listes(client, admin):
    cas = {
        "/api/magasin/mouvements": "-date_mouvement", "/api/magasin/emprunteurs": "service",
        f"{API_INFO}/equipements": "-agent", f"{API_INFO}/affectations": "equipement",
        f"{API_INFO}/interventions": "priorite", f"{API_INFO}/logiciels": "date_expiration",
        f"{API_INFO}/agents": "matricule", "/api/admin/comptes": "-derniere_connexion",
        "/api/magasin/reservations": "emprunteur",
    }
    for url, tri in cas.items():
        assert client.get(f"{url}?tri={tri}", headers=admin).status_code == 200, url
        assert client.get(f"{url}?tri=inconnu", headers=admin).status_code == 400, url


# ---------- Actions en masse ----------
def test_actions_masse_materiel(client, magasinier, db):
    ids = [creer_materiel(client, magasinier, reference=f"M{i}")["id"] for i in range(3)]
    url = "/api/magasin/materiels/actions-masse"
    r = client.post(url, json={"ids": ids, "action": "emplacement", "valeur": "Régie 2"}, headers=magasinier)
    assert r.status_code == 200 and r.json() == {"modifies": 3, "inchanges": 0}
    assert db.query(Journal).filter(Journal.action == "MATERIEL_MASSE").count() == 3
    r = client.post(url, json={"ids": ids, "action": "emplacement", "valeur": "Régie 2"}, headers=magasinier)
    assert r.json() == {"modifies": 0, "inchanges": 3}
    r = client.post(url, json={"ids": ids[:2], "action": "etat", "valeur": "hors_service"}, headers=magasinier)
    assert r.json()["modifies"] == 2
    assert client.get(f"/api/magasin/materiels/{ids[0]}", headers=magasinier).json()["etat"] == "hors_service"
    assert client.post(url, json={"ids": ids, "action": "etat", "valeur": "en_pret"}, headers=magasinier).status_code == 400
    cat = client.post("/api/magasin/categories", json={"nom": "Audio"}, headers=magasinier).json()
    r = client.post(url, json={"ids": ids, "action": "categorie", "valeur": cat["id"]}, headers=magasinier)
    assert r.json()["modifies"] == 3
    assert client.post(url, json={"ids": [*ids, 999999], "action": "categorie", "valeur": None},
                       headers=magasinier).status_code == 404


def test_actions_masse_tout_ou_rien_si_materiel_en_pret(client, magasinier, emprunteur):
    a = creer_materiel(client, magasinier, reference="A")
    b = creer_materiel(client, magasinier, reference="B")
    client.post("/api/magasin/mouvements/sortie", json={
        "materiel_id": b["id"], "emprunteur_id": emprunteur.id, "motif": "JT",
        "date_retour_prevue": "2099-01-01T10:00:00+00:00"}, headers=magasinier)
    r = client.post("/api/magasin/materiels/actions-masse",
                    json={"ids": [a["id"], b["id"]], "action": "etat", "valeur": "en_reparation"}, headers=magasinier)
    assert r.status_code == 400 and "B" in r.json()["detail"]
    assert client.get(f"/api/magasin/materiels/{a['id']}", headers=magasinier).json()["etat"] == "disponible"


def test_actions_masse_droits(client, chef, magasinier):
    m = creer_materiel(client, magasinier)
    r = client.post("/api/magasin/materiels/actions-masse",
                    json={"ids": [m["id"]], "action": "emplacement", "valeur": "X"}, headers=chef)
    assert r.status_code == 403


def test_actions_masse_equipements(client, technicien):
    ids = [_equipement(client, technicien, numero_serie=f"SN{i}")["id"] for i in range(2)]
    url = f"{API_INFO}/equipements/actions-masse"
    r = client.post(url, json={"ids": ids, "action": "service", "valeur": "Rédaction"}, headers=technicien)
    assert r.status_code == 200 and r.json()["modifies"] == 2
    assert client.get(f"{API_INFO}/equipements/{ids[0]}", headers=technicien).json()["service"] == "Rédaction"
    assert client.post(url, json={"ids": ids, "action": "etat", "valeur": "reforme"},
                       headers=technicien).status_code == 422


# ---------- Export d'une sélection ----------
def test_export_selection(client, magasinier):
    import io

    from openpyxl import load_workbook

    ids = [creer_materiel(client, magasinier, reference=f"S{i}")["id"] for i in range(3)]
    r = client.get(f"/api/magasin/exports/materiels.xlsx?ids={ids[0]},{ids[2]}", headers=magasinier)
    ws = load_workbook(io.BytesIO(r.content)).active
    refs = [c.value for c in ws["A"] if c.value in ("S0", "S1", "S2")]
    assert refs == ["S0", "S2"]
    assert client.get(f"/api/magasin/exports/materiels.pdf?ids={ids[1]}", headers=magasinier).status_code == 200


# ---------- Recherche globale ----------
def test_recherche_groupes_selon_les_droits(client, admin, magasinier, technicien):
    creer_materiel(client, magasinier, reference="CAM-042", designation="Caméra Sony")
    _equipement(client, technicien, marque="Sony", modele="Vaio")
    tous = client.get("/api/recherche?q=sony", headers=admin).json()
    assert {g["type"] for g in tous["groupes"]} >= {"materiel", "equipement"}
    mag = client.get("/api/recherche?q=sony", headers=magasinier).json()
    assert {g["type"] for g in mag["groupes"]} == {"materiel"}
    tech = client.get("/api/recherche?q=sony", headers=technicien).json()
    assert {g["type"] for g in tech["groupes"]} == {"equipement"}
    chef_info = entete_profil(client, "consultation_info")
    assert {g["type"] for g in client.get("/api/recherche?q=sony", headers=chef_info).json()["groupes"]} == {
        "equipement"}
    assert client.get("/api/recherche?q=sony").status_code == 401


def test_recherche_code_exact_et_bon(client, magasinier, emprunteur):
    m = creer_materiel(client, magasinier, reference="CAM-1", code_barre="2000000000015")
    r = client.get("/api/recherche?q=2000000000015", headers=magasinier).json()
    assert r["exact"] == {"type": "materiel", "id": m["id"], "titre": "CAM-1", "sous_titre": "Caméra test",
                          "badge": None}
    bon = client.post("/api/magasin/mouvements/sortie", json={
        "materiel_id": m["id"], "emprunteur_id": emprunteur.id, "motif": "JT",
        "date_retour_prevue": "2099-01-01T10:00:00+00:00"}, headers=magasinier).json()
    r = client.get(f"/api/recherche?q={bon['id']}", headers=magasinier).json()
    assert any(g["type"] == "mouvement" and g["items"][0]["id"] == bon["id"] for g in r["groupes"])
    # Numéro tel qu'imprimé sur le bon, et ses formes courantes
    n = bon["id"]
    for forme in (f"S-{n:06d}", f"s-{n:06d}", f"S{n:06d}", f"S-{n}", f"{n:06d}", f"#{n}", f"BON-{n}",
                  f"Bon n° {n}", f"bon S-{n:06d}"):
        r = client.get("/api/recherche", params={"q": forme}, headers=magasinier).json()
        bons = [i for g in r["groupes"] if g["type"] == "mouvement" for i in g["items"]]
        assert [i["id"] for i in bons] == [n], forme
        assert bons[0]["titre"] == f"Bon n° S-{n:06d} · CAM-1"
    for autre in ("9" * 40, "²²", "S-", "SM58"):
        r = client.get("/api/recherche", params={"q": autre}, headers=magasinier)
        assert r.status_code == 200 and all(g["type"] != "mouvement" for g in r.json()["groupes"]), autre
    assert client.get("/api/recherche?q=a", headers=magasinier).json()["groupes"] == []
    comptes = client.get("/api/recherche?q=Paul", headers=magasinier).json()
    assert all(g["type"] != "compte" for g in comptes["groupes"])
