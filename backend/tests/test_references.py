from app.magasin.services.references import chiffre_controle_ean13, ean13_valide
from tests.conftest import creer_materiel


def _categorie(client, headers, nom="Caméras & optiques"):
    return next(c for c in client.get("/api/magasin/categories", headers=headers).json() if c["nom"] == nom)


def test_prefixes_par_defaut(client, admin):
    prefixes = {c["nom"]: c["prefixe"] for c in client.get("/api/magasin/categories", headers=admin).json()}
    assert prefixes["Caméras & optiques"] == "CAM"
    assert prefixes["Éclairage"] == "ECL"
    assert len(set(prefixes.values())) == 9


def test_serie_de_references_par_categorie(client, magasinier):
    cam = _categorie(client, magasinier)
    son = _categorie(client, magasinier, "Son & micros")
    prochaine = client.get("/api/magasin/materiels/prochaine-reference", params={"categorie_id": cam["id"]},
                           headers=magasinier).json()
    assert prochaine == {"reference": "GTV-CAM-001", "prefixe": "CAM"}
    r1 = client.post("/api/magasin/materiels", json={"designation": "Caméra A", "categorie_id": cam["id"]}, headers=magasinier)
    r2 = client.post("/api/magasin/materiels", json={"designation": "Caméra B", "categorie_id": cam["id"], "reference": ""},
                     headers=magasinier)
    r3 = client.post("/api/magasin/materiels", json={"designation": "Micro", "categorie_id": son["id"]}, headers=magasinier)
    r4 = client.post("/api/magasin/materiels", json={"designation": "Sans catégorie"}, headers=magasinier)
    assert [r.status_code for r in (r1, r2, r3, r4)] == [201] * 4
    assert r1.json()["reference"] == "GTV-CAM-001"
    assert r2.json()["reference"] == "GTV-CAM-002"
    assert r3.json()["reference"] == "GTV-SON-001"
    assert r4.json()["reference"] == "GTV-GEN-001"


def test_serie_continue_apres_saisie_manuelle(client, admin):
    cam = _categorie(client, admin)
    creer_materiel(client, admin, reference="GTV-CAM-041", categorie_id=cam["id"])
    r = client.post("/api/magasin/materiels", json={"designation": "Suivante", "categorie_id": cam["id"]}, headers=admin)
    assert r.json()["reference"] == "GTV-CAM-042"


def test_reference_unique(client, admin):
    creer_materiel(client, admin, reference="GTV-X-1")
    r = client.post("/api/magasin/materiels", json={"reference": "gtv-x-1", "designation": "Doublon"}, headers=admin)
    assert r.status_code == 400 and "déjà utilisée" in r.json()["detail"]
    m = creer_materiel(client, admin, reference="GTV-X-2")
    r = client.put(f"/api/magasin/materiels/{m['id']}", json={"reference": "GTV-X-1"}, headers=admin)
    assert r.status_code == 400


def test_designation_obligatoire(client, admin):
    r = client.post("/api/magasin/materiels", json={"designation": "   "}, headers=admin)
    assert r.status_code == 422 and "désignation" in r.json()["detail"]


def test_code_barre_ean13_automatique(client, admin):
    m = creer_materiel(client, admin, reference=None)
    code = m["code_barre"]
    assert code.startswith("20") and ean13_valide(code)
    assert code == f"20{m['id']:010d}" + chiffre_controle_ean13(f"20{m['id']:010d}")
    # Scan de l'étiquette : retrouve le matériel
    assert client.get(f"/api/magasin/materiels/by-code/{code}", headers=admin).json()["id"] == m["id"]
    # Code saisi manuellement : conservé
    m2 = creer_materiel(client, admin, reference="MAN-1", code_barre="ABC-999")
    assert m2["code_barre"] == "ABC-999"


def test_generer_code_barre_pour_ancien_materiel(client, admin, chef, db):
    from app.magasin.models import Materiel

    ancien = Materiel(reference="ANCIEN-1", designation="Sans code")
    db.add(ancien)
    db.commit()
    assert client.post(f"/api/magasin/materiels/{ancien.id}/code-barre", headers=chef).status_code == 403
    r = client.post(f"/api/magasin/materiels/{ancien.id}/code-barre", headers=admin)
    assert r.status_code == 200 and ean13_valide(r.json()["code_barre"])
    assert client.post(f"/api/magasin/materiels/{ancien.id}/code-barre", headers=admin).status_code == 400


def test_chiffre_controle_ean13():
    assert chiffre_controle_ean13("400638133393") == "1"  # exemple de référence GS1
    assert ean13_valide("4006381333931")
    assert not ean13_valide("4006381333932")


def test_prefixe_categorie_nouvelle_et_modification(client, admin):
    r = client.post("/api/magasin/categories", json={"nom": "Drones aériens"}, headers=admin)
    assert r.status_code == 201 and r.json()["prefixe"] == "DRO"
    r2 = client.post("/api/magasin/categories", json={"nom": "Drones terrestres"}, headers=admin)
    assert r2.json()["prefixe"] == "DRO2"
    assert client.post("/api/magasin/categories", json={"nom": "X", "prefixe": "cam"}, headers=admin).status_code == 400
    assert client.post("/api/magasin/categories", json={"nom": "Y", "prefixe": "trop-long!"}, headers=admin).status_code == 400
    cid = r.json()["id"]
    assert client.put(f"/api/magasin/categories/{cid}", json={"nom": "Drones aériens", "prefixe": "drn"},
                      headers=admin).json()["prefixe"] == "DRN"
    m = client.post("/api/magasin/materiels", json={"designation": "DJI", "categorie_id": cid}, headers=admin).json()
    assert m["reference"] == "GTV-DRN-001"
