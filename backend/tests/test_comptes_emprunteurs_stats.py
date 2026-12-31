"""Comptes (Super Admin), emprunteurs du Magasin, tableau de bord et rapports."""
from __future__ import annotations

from tests.conftest import MDP, creer_materiel, dans, login


# ---------- Emprunteurs (base Magasin) ----------
def test_magasinier_cree_un_emprunteur(client, magasinier, db):
    r = client.post("/api/magasin/emprunteurs", json={"nom_complet": "Nouvel Emprunteur", "service": "Production"},
                    headers=magasinier)
    assert r.status_code == 201, r.text
    assert r.json()["actif"] is True and "password_hash" not in r.json()
    from app.magasin.models import Journal

    db.expire_all()
    assert db.query(Journal).filter(Journal.action == "EMPRUNTEUR_CREE").count() == 1


def test_emprunteurs_droits(client, admin, magasinier, chef, technicien, emprunteur):
    assert client.get("/api/magasin/emprunteurs", headers=chef).status_code == 200
    assert client.post("/api/magasin/emprunteurs", json={"nom_complet": "X"}, headers=chef).status_code == 403
    assert client.put(f"/api/magasin/emprunteurs/{emprunteur.id}", json={"service": "X"},
                      headers=chef).status_code == 403
    # Un technicien informatique n'a aucun accès au Magasin
    assert client.get("/api/magasin/emprunteurs", headers=technicien).status_code == 403
    r = client.get("/api/magasin/emprunteurs", params={"q": "MARIE"}, headers=magasinier).json()
    assert r["total"] == 1
    assert client.put(f"/api/magasin/emprunteurs/{emprunteur.id}", json={"actif": False},
                      headers=magasinier).status_code == 200
    assert client.get("/api/magasin/emprunteurs", params={"actif": True}, headers=admin).json()["total"] == 0


# ---------- Comptes (base Auth) ----------
def test_super_admin_gere_les_comptes(client, admin):
    r = client.post("/api/admin/comptes", headers=admin, json={
        "nom_complet": "Nouveau Chef", "email": "nchef@test.ga", "password": "Motdepasse1",
        "roles": {"magasin": "chef_magasin"}})
    assert r.status_code == 201, r.text
    assert "password" not in r.json() and "password_hash" not in r.json()
    assert r.json()["roles"] == {"magasin": "chef_magasin", "informatique": None, "rh": None}
    cid = r.json()["id"]
    login(client, "nchef@test.ga", "Motdepasse1")
    assert client.put(f"/api/admin/comptes/{cid}/mot-de-passe", json={"nouveau_mot_de_passe": "Autre@2026"},
                      headers=admin).status_code == 204
    login(client, "nchef@test.ga", "Autre@2026")
    r = client.post("/api/admin/comptes", headers=admin, json={
        "nom_complet": "X", "email": "NCHEF@test.ga", "password": "Motdepasse1", "roles": {"magasin": "consultation"}})
    assert r.status_code == 400


def test_compte_sans_role_refuse(client, admin):
    r = client.post("/api/admin/comptes", headers=admin, json={
        "nom_complet": "X", "email": "x@test.ga", "password": "Motdepasse1"})
    assert r.status_code == 400
    r = client.post("/api/admin/comptes", headers=admin, json={
        "nom_complet": "X", "email": "x@test.ga", "password": "Motdepasse1", "roles": {"magasin": "technicien"}})
    assert r.status_code == 422


def test_compte_deux_secteurs(client, admin):
    r = client.post("/api/admin/comptes", headers=admin, json={
        "nom_complet": "Polyvalent", "email": "poly@test.ga", "password": "Motdepasse1",
        "roles": {"magasin": "consultation", "informatique": "technicien"}})
    assert r.status_code == 201
    h = login(client, "poly@test.ga", "Motdepasse1")
    client.put("/api/auth/mot-de-passe", json={"ancien_mot_de_passe": "Motdepasse1",
                                               "nouveau_mot_de_passe": "Polyvalent2026"}, headers=h)
    perms = client.get("/api/auth/me", headers=h).json()["permissions"]
    assert "magasin.lecture" in perms and "magasin.mouvements" not in perms
    assert "informatique.maintenance" in perms and "admin.comptes" not in perms


def test_comptes_reserves_super_admin(client, magasinier, admin_magasin, creer_compte):
    cid = creer_compte("autre@test.ga", "chef")
    for h in (magasinier, admin_magasin):
        assert client.get("/api/admin/comptes", headers=h).status_code == 403
        assert client.put(f"/api/admin/comptes/{cid}", json={"service": "X"}, headers=h).status_code == 403
        assert client.put(f"/api/admin/comptes/{cid}/mot-de-passe", json={"nouveau_mot_de_passe": "Motdepasse1"},
                          headers=h).status_code == 403


def test_liste_comptes(client, admin, magasinier, chef):
    r = client.get("/api/admin/comptes", headers=admin).json()
    assert r["total"] == 3
    assert client.get("/api/admin/comptes", params={"q": "paul"}, headers=admin).json()["total"] == 1


def test_super_admin_ne_peut_pas_se_desactiver(client, admin):
    me = client.get("/api/auth/me", headers=admin).json()
    assert client.put(f"/api/admin/comptes/{me['id']}", json={"actif": False}, headers=admin).status_code == 400
    assert client.put(f"/api/admin/comptes/{me['id']}", json={"super_admin": False}, headers=admin).status_code == 400


def test_matrice_des_roles(client, admin, magasinier):
    assert client.get("/api/admin/roles", headers=magasinier).status_code == 403
    m = client.get("/api/admin/roles", headers=admin).json()
    roles_mag = {r["code"]: r["permissions"] for r in m["secteurs"]["magasin"]}
    assert set(roles_mag) == {"admin_magasin", "magasinier", "chef_magasin", "consultation"}
    assert "magasin.administration" not in roles_mag["magasinier"]
    assert roles_mag["consultation"] == ["magasin.lecture"]


def test_parametres(client, admin, magasinier):
    assert client.get("/api/admin/parametres", headers=magasinier).status_code == 403
    p = client.get("/api/admin/parametres", headers=admin).json()
    assert p["inactivite_minutes"] == 30 and p["verrou_echecs"] == 5
    assert client.put("/api/admin/parametres", json={"inactivite_minutes": 2}, headers=admin).status_code == 422
    r = client.put("/api/admin/parametres", json={"verrou_echecs": 3}, headers=admin)
    assert r.status_code == 200 and r.json()["verrou_echecs"] == 3
    for _ in range(2):
        assert client.post("/api/auth/login", json={"email": "mag@test.ga", "password": "x"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "mag@test.ga", "password": "x"}).status_code == 429


# ---------- Tableau de bord et rapports du Magasin ----------
def test_dashboard_et_rapports(client, admin, chef, emprunteur):
    m1 = creer_materiel(client, admin, reference="A")
    creer_materiel(client, admin, reference="B")
    mv = client.post("/api/magasin/mouvements/sortie", headers=admin, json={
        "materiel_id": m1["id"], "emprunteur_id": emprunteur.id, "motif": "X",
        "date_retour_prevue": dans(3)}).json()
    d = client.get("/api/magasin/stats/dashboard", headers=chef).json()
    assert d["total"] == 2 and d["par_etat"]["en_pret"] == 1 and d["par_etat"]["disponible"] == 1
    assert d["sorties_jour"] == 1 and d["retours_jour"] == 0
    assert len(d["derniers_mouvements"]) == 1
    client.post(f"/api/magasin/mouvements/{mv['id']}/retour", json={"etat_retour": "bon"}, headers=admin)
    d = client.get("/api/magasin/stats/dashboard", headers=admin).json()
    assert d["retours_jour"] == 1

    r = client.get("/api/magasin/stats/rapports", headers=chef).json()
    assert r["nb_sorties"] == 1 and r["nb_retours"] == 1
    assert r["top_materiels"][0]["reference"] == "A"
    assert r["top_emprunteurs"][0]["nom_complet"] == "Marie Emprunteuse"
    assert r["duree_moyenne_heures"] is not None
    assert r["par_categorie"][0]["categorie"] == "Sans catégorie"
    r = client.get("/api/magasin/stats/rapports", params={"date_debut": "2020-01-01", "date_fin": "2020-01-31"},
                   headers=admin).json()
    assert r["nb_sorties"] == 0
    assert client.get("/api/magasin/stats/rapports", params={"date_debut": "2020-02-01", "date_fin": "2020-01-01"},
                      headers=admin).status_code == 400


def test_seed_demo(client, admin, magasinier):
    assert client.post("/api/dev/seed-demo", headers=magasinier).status_code == 403
    r = client.post("/api/dev/seed-demo", headers=admin)
    assert r.status_code == 200
    client.post("/api/dev/seed-demo", headers=admin)  # idempotent
    assert client.get("/api/magasin/materiels", headers=admin).json()["total"] == 15
    assert len(client.get("/api/magasin/mouvements/retards", headers=admin).json()) == 1
    assert len(client.get("/api/magasin/mouvements/en-cours", headers=admin).json()) == 2
    # La démonstration ne crée aucun compte connectable
    assert client.post("/api/auth/login", json={"email": "magasin@gtv.ga", "password": "Magasin@2026"}).status_code == 401
    assert MDP
