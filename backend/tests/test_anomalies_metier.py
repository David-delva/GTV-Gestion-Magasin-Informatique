"""Non-régression des anomalies métier corrigées (Magasin et Informatique)."""
from __future__ import annotations

from tests.conftest import creer_materiel, dans
from tests.test_informatique import API, _agent, _equipement


def _sortie(client, headers, materiel_id, emprunteur_id, **kw):
    corps = {"materiel_id": materiel_id, "emprunteur_id": emprunteur_id, "motif": "Reportage",
             "date_retour_prevue": dans(6), **kw}
    return client.post("/api/magasin/mouvements/sortie", json=corps, headers=headers)


# ---------- Magasin ----------
def test_retour_conserve_la_remarque_de_sortie(client, magasinier, emprunteur):
    m = creer_materiel(client, magasinier)
    mv = _sortie(client, magasinier, m["id"], emprunteur.id, remarque="Rayure sur l'écran").json()
    r = client.post(f"/api/magasin/mouvements/{mv['id']}/retour",
                    json={"etat_retour": "endommage", "remarque": "Câble manquant"}, headers=magasinier)
    assert r.status_code == 200, r.text
    assert r.json()["remarque"] == "Rayure sur l'écran\nRetour : Câble manquant"


def test_retour_sans_remarque_garde_celle_de_sortie(client, magasinier, emprunteur):
    m = creer_materiel(client, magasinier)
    mv = _sortie(client, magasinier, m["id"], emprunteur.id, remarque="Housse fournie").json()
    r = client.post(f"/api/magasin/mouvements/{mv['id']}/retour", json={"etat_retour": "bon"}, headers=magasinier)
    assert r.json()["remarque"] == "Housse fournie"


def test_emprunteur_avec_pret_en_cours_non_desactivable(client, magasinier, emprunteur):
    m = creer_materiel(client, magasinier)
    mv = _sortie(client, magasinier, m["id"], emprunteur.id).json()
    r = client.put(f"/api/magasin/emprunteurs/{emprunteur.id}", json={"actif": False}, headers=magasinier)
    assert r.status_code == 400
    assert "prêt(s) en cours" in r.json()["detail"]
    client.post(f"/api/magasin/mouvements/{mv['id']}/retour", json={"etat_retour": "bon"}, headers=magasinier)
    r = client.put(f"/api/magasin/emprunteurs/{emprunteur.id}", json={"actif": False}, headers=magasinier)
    assert r.status_code == 200


# ---------- Informatique ----------
def test_retour_en_stock_efface_le_service(client, technicien):
    e = _equipement(client, technicien)
    a = _agent(client, technicien)
    client.post(f"{API}/equipements/{e['id']}/affecter", json={"agent_id": a["id"]}, headers=technicien)
    assert client.get(f"{API}/equipements/{e['id']}", headers=technicien).json()["service"] == "Rédaction"
    client.post(f"{API}/equipements/{e['id']}/retour", json={}, headers=technicien)
    assert client.get(f"{API}/equipements/{e['id']}", headers=technicien).json()["service"] is None
    tb = client.get(f"{API}/stats/tableau-bord", headers=technicien).json()
    assert all(c["libelle"] != "Rédaction" for c in tb["par_service"])


def test_equipement_reforme_libere_sa_licence(client, technicien, admin_info):
    e = _equipement(client, technicien)
    lg = client.post(f"{API}/logiciels", json={"nom": "Office", "nb_licences": 1}, headers=technicien).json()
    client.post(f"{API}/logiciels/{lg['id']}/installations", json={"equipement_id": e["id"]}, headers=technicien)
    assert client.get(f"{API}/logiciels/{lg['id']}", headers=technicien).json()["nb_installations"] == 1
    r = client.post(f"{API}/equipements/{e['id']}/reformer", json={"motif": "Obsolète"}, headers=admin_info)
    assert r.status_code in (200, 204), r.text
    assert client.get(f"{API}/logiciels/{lg['id']}", headers=technicien).json()["nb_installations"] == 0


def test_fin_garantie_avant_acquisition_refusee(client, technicien):
    types = {t["prefixe"]: t["id"] for t in client.get(f"{API}/types", headers=technicien).json()}
    corps = {"type_id": types["PC"], "date_acquisition": "2025-06-01", "fin_garantie": "2025-01-01"}
    r = client.post(f"{API}/equipements", json=corps, headers=technicien)
    assert r.status_code == 400
    e = _equipement(client, technicien, date_acquisition="2025-06-01")
    r = client.put(f"{API}/equipements/{e['id']}", json={"fin_garantie": "2025-01-01"}, headers=technicien)
    assert r.status_code == 400


# ---------- Audit complet ----------
def test_tableau_bord_general_compte_les_prets_informatiques(client, admin, technicien):
    e = _equipement(client, technicien)
    a = _agent(client, technicien)
    r = client.post(f"{API}/equipements/{e['id']}/preter",
                    json={"agent_id": a["id"], "date_retour_prevue": dans(24)}, headers=technicien)
    assert r.status_code in (200, 201), r.text
    info = client.get("/api/admin/tableau-bord", headers=admin).json()["informatique"]
    assert info["en_pret"] == 1
    assert info["en_service"] + info["en_stock"] + info["en_pret"] + info["en_maintenance"] == info["total"]


def test_type_desactive_refuse_a_la_creation(client, technicien):
    t = client.post(f"{API}/types", json={"nom": "Fax", "actif": False}, headers=technicien).json()
    r = client.post(f"{API}/equipements", json={"type_id": t["id"]}, headers=technicien)
    assert r.status_code == 400
    assert "désactivé" in r.json()["detail"]


def test_transfert_sans_changement_refuse(client, technicien):
    e = _equipement(client, technicien)
    a = _agent(client, technicien)
    client.post(f"{API}/equipements/{e['id']}/affecter", json={"agent_id": a["id"]}, headers=technicien)
    r = client.post(f"{API}/equipements/{e['id']}/transferer", json={"agent_id": a["id"]}, headers=technicien)
    assert r.status_code == 400
    assert "inutile" in r.json()["detail"]


def test_inventaire_ouvert_manquants_en_direct(client, technicien):
    e1, e2 = _equipement(client, technicien), _equipement(client, technicien)
    a = _agent(client, technicien)
    ref = client.post(f"{API}/inventaires", json={}, headers=technicien).json()["reference"]
    # Prêté après le début : il n'est plus attendu, et son scan ne réduit pas les manquants
    client.post(f"{API}/equipements/{e2['id']}/preter",
                json={"agent_id": a["id"], "date_retour_prevue": dans(24)}, headers=technicien)
    r = client.post(f"{API}/inventaires/{ref}/scan", json={"code": e2["code_barre"]}, headers=technicien).json()
    assert "en prêt" in r["message"]
    detail = client.get(f"{API}/inventaires/{ref}", headers=technicien).json()
    assert detail["nb_manquants"] == len(detail["manquants"])
    assert any(m["equipement_id"] == e1["id"] for m in detail["manquants"])
