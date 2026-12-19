from datetime import timedelta

from sqlalchemy import update

from app.bases import utcnow
from app.magasin.models import Mouvement
from tests.conftest import creer_materiel, dans


def _sortie(client, headers, materiel_id, emprunteur_id, **kw):
    corps = {"materiel_id": materiel_id, "emprunteur_id": emprunteur_id, "motif": "Reportage",
             "date_retour_prevue": dans(6), **kw}
    return client.post("/api/magasin/mouvements/sortie", json=corps, headers=headers)


def test_chef_sortie_interdite(client, chef, admin, emprunteur):
    m = creer_materiel(client, admin)
    assert _sortie(client, chef, m["id"], emprunteur.id).status_code == 403


def test_cycle_complet(client, magasinier, emprunteur):
    m = creer_materiel(client, magasinier)
    r = _sortie(client, magasinier, m["id"], emprunteur.id, etat_sortie="neuf")
    assert r.status_code == 201, r.text
    mv = r.json()
    assert mv["valide_par"] == "Paul Magasin"
    assert mv["en_cours"] is True and mv["en_retard"] is False
    assert client.get(f"/api/magasin/materiels/{m['id']}", headers=magasinier).json()["etat"] == "en_pret"

    # 2e sortie refusée (garde R1)
    r2 = _sortie(client, magasinier, m["id"], emprunteur.id)
    assert r2.status_code == 400
    assert "déjà en prêt" in r2.json()["detail"]

    detail = client.get(f"/api/magasin/materiels/{m['id']}", headers=magasinier).json()
    assert detail["mouvement_en_cours"]["id"] == mv["id"]

    r3 = client.post(f"/api/magasin/mouvements/{mv['id']}/retour", json={"etat_retour": "bon", "remarque": "OK"},
                     headers=magasinier)
    assert r3.status_code == 200
    assert r3.json()["date_retour_effective"] is not None and r3.json()["en_cours"] is False
    assert client.get(f"/api/magasin/materiels/{m['id']}", headers=magasinier).json()["etat"] == "disponible"

    # Retour sur prêt clôturé refusé (R4)
    r4 = client.post(f"/api/magasin/mouvements/{mv['id']}/retour", json={"etat_retour": "bon"}, headers=magasinier)
    assert r4.status_code == 400


def test_retour_endommage_puis_panne(client, admin, emprunteur):
    for i, etat in enumerate(("endommage", "panne")):
        m = creer_materiel(client, admin, reference=f"R{i}")
        mv = _sortie(client, admin, m["id"], emprunteur.id).json()
        r = client.post(f"/api/magasin/mouvements/{mv['id']}/retour", json={"etat_retour": etat}, headers=admin)
        assert r.status_code == 200
        assert client.get(f"/api/magasin/materiels/{m['id']}", headers=admin).json()["etat"] == "en_reparation"


def test_sortie_refusee_si_non_disponible(client, admin, emprunteur):
    m = creer_materiel(client, admin, etat="en_reparation")
    r = _sortie(client, admin, m["id"], emprunteur.id)
    assert r.status_code == 400 and "réparation" in r.json()["detail"]


def test_champs_obligatoires_sortie(client, admin, emprunteur):
    m = creer_materiel(client, admin)
    r = client.post("/api/magasin/mouvements/sortie", headers=admin,
                    json={"materiel_id": m["id"], "emprunteur_id": emprunteur.id, "date_retour_prevue": dans(2)})
    assert r.status_code == 422
    r = client.post("/api/magasin/mouvements/sortie", headers=admin,
                    json={"materiel_id": m["id"], "emprunteur_id": emprunteur.id, "motif": "X"})
    assert r.status_code == 422
    r = _sortie(client, admin, m["id"], emprunteur.id, etat_sortie="cassé")
    assert r.status_code == 422
    r = _sortie(client, admin, m["id"], emprunteur.id, date_retour_prevue=dans(-1))
    assert r.status_code == 400
    assert client.get(f"/api/magasin/materiels/{m['id']}", headers=admin).json()["etat"] == "disponible"


def test_detection_retard(client, admin, emprunteur, db):
    m1 = creer_materiel(client, admin, reference="R1")
    m2 = creer_materiel(client, admin, reference="R2")
    mv1 = _sortie(client, admin, m1["id"], emprunteur.id).json()
    _sortie(client, admin, m2["id"], emprunteur.id)
    # Simule une date de retour prévue dépassée (hier)
    db.execute(update(Mouvement).where(Mouvement.id == mv1["id"])
               .values(date_retour_prevue=utcnow() - timedelta(days=1)))
    db.commit()

    retards = client.get("/api/magasin/mouvements/retards", headers=admin).json()
    assert [r["id"] for r in retards] == [mv1["id"]]
    assert retards[0]["en_retard"] is True
    assert len(client.get("/api/magasin/mouvements/en-cours", headers=admin).json()) == 2
    filtre = client.get("/api/magasin/mouvements", params={"en_retard": True}, headers=admin).json()
    assert filtre["total"] == 1
    dash = client.get("/api/magasin/stats/dashboard", headers=admin).json()
    assert dash["nb_retards"] == 1

    # Un retour clôt le retard
    client.post(f"/api/magasin/mouvements/{mv1['id']}/retour", json={"etat_retour": "bon"}, headers=admin)
    assert client.get("/api/magasin/mouvements/retards", headers=admin).json() == []


def test_liste_filtres(client, admin, emprunteur):
    m = creer_materiel(client, admin)
    mv = _sortie(client, admin, m["id"], emprunteur.id).json()
    assert client.get("/api/magasin/mouvements", params={"en_cours": True}, headers=admin).json()["total"] == 1
    assert client.get("/api/magasin/mouvements", params={"materiel_id": m["id"]}, headers=admin).json()["total"] == 1
    assert client.get("/api/magasin/mouvements", params={"emprunteur_id": 9999}, headers=admin).json()["total"] == 0
    client.post(f"/api/magasin/mouvements/{mv['id']}/retour", json={"etat_retour": "bon"}, headers=admin)
    assert client.get("/api/magasin/mouvements", params={"en_cours": True}, headers=admin).json()["total"] == 0
    assert client.get(f"/api/magasin/mouvements/{mv['id']}", headers=admin).status_code == 200


def test_emprunteur_desactive(client, admin, emprunteur):
    client.put(f"/api/magasin/emprunteurs/{emprunteur.id}", json={"actif": False}, headers=admin)
    m = creer_materiel(client, admin)
    assert _sortie(client, admin, m["id"], emprunteur.id).status_code == 400
