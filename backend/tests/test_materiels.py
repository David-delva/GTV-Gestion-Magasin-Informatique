from tests.conftest import creer_materiel, dans


def test_creation_et_detail(client, magasinier):
    m = creer_materiel(client, magasinier, code_barre="ABC123", valeur_achat=4500000)
    assert m["etat"] == "disponible"
    r = client.get(f"/api/magasin/materiels/{m['id']}", headers=magasinier)
    assert r.status_code == 200
    assert r.json()["mouvement_en_cours"] is None
    assert r.json()["derniers_mouvements"] == []


def test_unicite_code_barre(client, admin):
    creer_materiel(client, admin, code_barre="CB-001")
    r = client.post(
        "/api/magasin/materiels", json={"reference": "R2", "designation": "X", "code_barre": "cb-001"}, headers=admin
    )
    assert r.status_code == 400
    assert "code-barre" in r.json()["detail"]
    # Code-barre vide = non renseigné : plusieurs autorisés
    creer_materiel(client, admin, reference="R3", code_barre="")
    creer_materiel(client, admin, reference="R4", code_barre="   ")


def test_recherche_par_code_insensible_casse(client, admin):
    m = creer_materiel(client, admin, code_barre="GtV-XYZ")
    r = client.get("/api/magasin/materiels/by-code/gtv-xyz", headers=admin)
    assert r.status_code == 200 and r.json()["id"] == m["id"]
    assert client.get("/api/magasin/materiels/by-code/inconnu", headers=admin).status_code == 404


def test_pagination_et_filtre_q(client, admin):
    for i in range(25):
        creer_materiel(client, admin, reference=f"GTV-{i:03d}", designation="Micro Shure" if i % 5 == 0 else "Câble")
    r = client.get("/api/magasin/materiels", params={"page": 2, "page_size": 10}, headers=admin).json()
    assert r["total"] == 25 and r["page"] == 2 and r["page_size"] == 10 and len(r["items"]) == 10
    r = client.get("/api/magasin/materiels", params={"page": 3, "page_size": 10}, headers=admin).json()
    assert len(r["items"]) == 5
    r = client.get("/api/magasin/materiels", params={"q": "shure"}, headers=admin).json()
    assert r["total"] == 5
    r = client.get("/api/magasin/materiels", headers=admin).json()
    assert r["page_size"] == 20 and len(r["items"]) == 20


def test_filtres_categorie_et_etat(client, admin):
    cat = client.get("/api/magasin/categories", headers=admin).json()[0]
    creer_materiel(client, admin, reference="A", categorie_id=cat["id"])
    creer_materiel(client, admin, reference="B", etat="hors_service")
    assert client.get("/api/magasin/materiels", params={"categorie_id": cat["id"]}, headers=admin).json()["total"] == 1
    assert client.get("/api/magasin/materiels", params={"etat": "hors_service"}, headers=admin).json()["total"] == 1


def test_modification(client, magasinier):
    m = creer_materiel(client, magasinier)
    r = client.put(f"/api/magasin/materiels/{m['id']}", json={"designation": "Nouveau nom", "etat": "en_reparation"},
                   headers=magasinier)
    assert r.status_code == 200
    assert r.json()["designation"] == "Nouveau nom" and r.json()["etat"] == "en_reparation"
    assert r.json()["reference"] == "REF-1"


def test_suppression_admin_seulement(client, admin, magasinier):
    m = creer_materiel(client, admin)
    assert client.delete(f"/api/magasin/materiels/{m['id']}", headers=magasinier).status_code == 403
    assert client.delete(f"/api/magasin/materiels/{m['id']}", headers=admin).status_code == 204
    assert client.get(f"/api/magasin/materiels/{m['id']}", headers=admin).status_code == 404


def test_suppression_refusee_si_historique(client, admin, emprunteur):
    m = creer_materiel(client, admin)
    s = client.post("/api/magasin/mouvements/sortie", headers=admin, json={
        "materiel_id": m["id"], "emprunteur_id": emprunteur.id, "motif": "Test", "date_retour_prevue": dans(4)})
    assert s.status_code == 201
    r = client.delete(f"/api/magasin/materiels/{m['id']}", headers=admin)
    assert r.status_code == 400 and "en prêt" in r.json()["detail"]
    client.post(f"/api/magasin/mouvements/{s.json()['id']}/retour", json={"etat_retour": "bon"}, headers=admin)
    r = client.delete(f"/api/magasin/materiels/{m['id']}", headers=admin)
    assert r.status_code == 400 and "hors service" in r.json()["detail"]


def test_suppression_refusee_si_reserve(client, admin, emprunteur):
    m = creer_materiel(client, admin)
    res = client.post("/api/magasin/reservations", headers=admin, json={
        "emprunteur_id": emprunteur.id, "motif": "Tournage", "date_debut": dans(24), "date_fin": dans(48),
        "materiel_ids": [m["id"]]}).json()
    r = client.delete(f"/api/magasin/materiels/{m['id']}", headers=admin)
    assert r.status_code == 400
    assert res["numero"] in r.json()["detail"] and "hors service" in r.json()["detail"]
    # Une réservation annulée garde la liste de son matériel
    r = client.post(f"/api/magasin/reservations/{res['id']}/annuler", json={"motif": "Reporté"}, headers=admin)
    assert r.status_code == 200
    assert client.delete(f"/api/magasin/materiels/{m['id']}", headers=admin).status_code == 400
    assert client.get(f"/api/magasin/materiels/{m['id']}", headers=admin).status_code == 200


def test_chef_lecture_seule_materiel(client, chef):
    assert client.get("/api/magasin/materiels", headers=chef).status_code == 200
    r = client.post("/api/magasin/materiels", json={"reference": "X", "designation": "Y"}, headers=chef)
    assert r.status_code == 403


def test_categories_crud(client, admin, magasinier):
    r = client.post("/api/magasin/categories", json={"nom": "Drones"}, headers=magasinier)
    assert r.status_code == 201
    cid = r.json()["id"]
    assert client.post("/api/magasin/categories", json={"nom": "drones"}, headers=admin).status_code == 400
    assert client.put(f"/api/magasin/categories/{cid}", json={"nom": "Drones & aérien"}, headers=magasinier).status_code == 200
    assert client.delete(f"/api/magasin/categories/{cid}", headers=magasinier).status_code == 403
    creer_materiel(client, admin, categorie_id=cid)
    assert client.delete(f"/api/magasin/categories/{cid}", headers=admin).status_code == 400
