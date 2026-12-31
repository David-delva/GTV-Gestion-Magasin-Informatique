"""Authentification centrale : assistant d'installation, connexion, sessions, verrouillage, récupération."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from tests.conftest import ADMIN_EMAIL, ADMIN_MDP, MDP, login


def _actions(db_auth) -> list[str]:
    from app.auth.models import JournalSecurite

    db_auth.expire_all()
    return [j.action for j in db_auth.scalars(select(JournalSecurite).order_by(JournalSecurite.id))]


# ---------- Installation ----------
def test_health(client_brut):
    assert client_brut.get("/api/health").json() == {"status": "ok"}


def test_installation_vierge_sans_compte_fixe(client_brut):
    etat = client_brut.get("/api/auth/etat-installation").json()
    assert etat["installe"] is False and etat["magasin_vide"] is True and etat["gtvstock_detecte"] is None
    # Aucun compte universel : l'ancien admin par défaut n'existe pas
    r = client_brut.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_MDP})
    assert r.status_code == 401


def test_installation_cree_le_super_admin(client_brut, db_auth):
    r = client_brut.post(
        "/api/auth/installation",
        json={"nom_complet": "Chef de service", "email": "Chef.Service@gtv.ga", "password": "Robuste2026"},
    )
    assert r.status_code == 201, r.text
    code = r.json()["code_recuperation"]
    assert len(code) == 19 and code.count("-") == 3
    assert client_brut.get("/api/auth/etat-installation").json()["installe"] is True
    moi = client_brut.post("/api/auth/login", json={"email": "chef.service@gtv.ga", "password": "Robuste2026"}).json()
    assert moi["user"]["super_admin"] is True
    assert "admin.sauvegardes" in moi["user"]["permissions"]
    assert "magasin.mouvements" in moi["user"]["permissions"]
    assert "INSTALLATION" in _actions(db_auth)


def test_installation_refusee_une_fois_faite(client):
    r = client.post("/api/auth/installation", json={"nom_complet": "Pirate", "email": "x@x.ga", "password": "Pirate2026x"})
    assert r.status_code == 409


def test_installation_politique_mdp(client_brut):
    r = client_brut.post("/api/auth/installation", json={"nom_complet": "A", "email": "a@gtv.ga", "password": "court"})
    assert r.status_code == 422
    assert client_brut.get("/api/auth/etat-installation").json()["installe"] is False


# ---------- Connexion ----------
def test_login_ok_et_me(client, admin):
    r = client.get("/api/auth/me", headers=admin)
    assert r.status_code == 200
    corps = r.json()
    assert corps["email"] == ADMIN_EMAIL
    assert corps["super_admin"] is True
    assert corps["inactivite_minutes"] == 30
    assert "password_hash" not in corps


def test_login_reponse_sans_hash(client):
    r = client.post("/api/auth/login", json={"email": "ADMIN@gtv.ga", "password": ADMIN_MDP})
    assert r.status_code == 200
    assert r.json()["token_type"] == "bearer"
    assert "password_hash" not in r.json()["user"]


def test_login_mauvais_mot_de_passe(client):
    r = client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": "faux"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Identifiants invalides ou compte non autorisé."


def test_login_compte_inactif(client, creer_compte):
    creer_compte("inactif@test.ga", "magasinier", actif=False)
    r = client.post("/api/auth/login", json={"email": "inactif@test.ga", "password": MDP})
    assert r.status_code == 401


def test_login_compte_sans_role(client, creer_compte):
    creer_compte("sansrole@test.ga", "aucun")
    r = client.post("/api/auth/login", json={"email": "sansrole@test.ga", "password": MDP})
    assert r.status_code == 401


def test_login_email_inconnu(client):
    r = client.post("/api/auth/login", json={"email": "personne@test.ga", "password": "x"})
    assert r.status_code == 401


def test_sans_jeton_401(client):
    r = client.get("/api/magasin/materiels")
    assert r.status_code == 401
    assert isinstance(r.json()["detail"], str)


def test_jeton_invalide_401(client):
    r = client.get("/api/magasin/materiels", headers={"Authorization": "Bearer abc.def.ghi"})
    assert r.status_code == 401


def test_jeton_stocke_sous_forme_d_empreinte(client, admin, db_auth):
    from app.auth.models import SessionCompte

    jeton = admin["Authorization"].split()[1]
    hashes = [s.jeton_hash for s in db_auth.scalars(select(SessionCompte))]
    assert jeton not in hashes and all(len(h) == 64 for h in hashes)


def test_logout_revoque_la_session(client, admin, db_auth):
    assert client.post("/api/auth/logout", headers=admin).status_code == 204
    assert client.get("/api/auth/me", headers=admin).status_code == 401
    assert "DECONNEXION" in _actions(db_auth)


def test_compte_desactive_apres_login(client, creer_compte, admin):
    cid = creer_compte("temp@test.ga", "magasinier")
    h = login(client, "temp@test.ga", MDP)
    assert client.put(f"/api/admin/comptes/{cid}", json={"actif": False}, headers=admin).status_code == 200
    assert client.get("/api/auth/me", headers=h).status_code == 401


def test_changement_de_droits_revoque_les_sessions(client, creer_compte, admin):
    cid = creer_compte("droits@test.ga", "magasinier")
    h = login(client, "droits@test.ga", MDP)
    r = client.put(f"/api/admin/comptes/{cid}", json={"roles": {"magasin": "chef_magasin"}}, headers=admin)
    assert r.status_code == 200, r.text
    assert client.get("/api/auth/me", headers=h).status_code == 401
    h = login(client, "droits@test.ga", MDP)
    assert client.get("/api/auth/me", headers=h).json()["roles"]["magasin"] == "chef_magasin"


def test_session_expiree_apres_inactivite(client, admin, db_auth):
    from app.auth.models import SessionCompte
    from app.bases import utcnow

    for s in db_auth.scalars(select(SessionCompte)):
        s.derniere_activite = utcnow() - timedelta(minutes=31)
    db_auth.commit()
    r = client.get("/api/auth/me", headers=admin)
    assert r.status_code == 401
    assert "inactivité" in r.json()["detail"]
    assert "SESSION_EXPIREE" in _actions(db_auth)


def test_inactivite_parametrable(client, admin, db_auth):
    from app.auth.models import SessionCompte
    from app.bases import utcnow

    assert client.put("/api/admin/parametres", json={"inactivite_minutes": 60}, headers=admin).status_code == 200
    for s in db_auth.scalars(select(SessionCompte)):
        s.derniere_activite = utcnow() - timedelta(minutes=45)
    db_auth.commit()
    assert client.get("/api/auth/me", headers=admin).status_code == 200


def test_session_duree_maximale(client, admin, db_auth):
    from app.auth.models import SessionCompte
    from app.bases import utcnow

    for s in db_auth.scalars(select(SessionCompte)):
        s.expire_le = utcnow() - timedelta(seconds=1)
    db_auth.commit()
    assert client.get("/api/auth/me", headers=admin).status_code == 401


def test_seed_minimal(client, admin):
    cats = client.get("/api/magasin/categories", headers=admin).json()
    assert len(cats) == 9
    assert "Caméras & optiques" in {c["nom"] for c in cats}


def test_erreur_validation_en_francais(client):
    r = client.post("/api/auth/login", json={"email": "a@b.c"})
    assert r.status_code == 422
    assert "obligatoire" in r.json()["detail"]


def test_api_inconnue_404_json(client):
    for methode in ("get", "post", "delete"):
        r = getattr(client, methode)("/api/nexiste-pas")
        assert r.status_code == 404
        assert r.json()["detail"] == "Ressource introuvable."


def test_arborescence_creee(client, racine):
    for sous in ("data/auth/gtv_auth.db", "data/magasin/gtv_magasin.db", "data/informatique/gtv_informatique.db"):
        assert (racine / sous).is_file(), sous
    for sous in ("files/magasin/photos", "files/informatique/pieces_jointes", "backups", "logs", "config"):
        assert (racine / sous).is_dir(), sous


# ---------- Verrouillage persistant ----------
def test_blocage_apres_cinq_echecs(client, db_auth):
    for _ in range(4):
        r = client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": "mauvais"})
        assert r.status_code == 401
    r = client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": "mauvais"})
    assert r.status_code == 429
    assert "Réessayez dans 5 minutes" in r.json()["detail"]
    r = client.post("/api/auth/login", json={"email": "ADMIN@gtv.ga", "password": ADMIN_MDP})
    assert r.status_code == 429
    actions = _actions(db_auth)
    assert actions.count("CONNEXION_ECHEC") == 5
    assert "COMPTE_BLOQUE" in actions


def test_blocage_persiste_apres_redemarrage(client, racine):
    from app.bases.registre import fermer_tout
    from app.main import create_app
    from fastapi.testclient import TestClient

    for _ in range(5):
        client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": "mauvais"})
    fermer_tout()
    with TestClient(create_app(), base_url="http://127.0.0.1") as neuf:
        r = neuf.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_MDP})
        assert r.status_code == 429


def test_blocage_expire(client, db_auth):
    from app.auth.models import VerrouConnexion
    from app.auth.services.comptes import cle_verrou_login
    from app.bases import utcnow

    for _ in range(5):
        client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": "mauvais"})
    verrou = db_auth.get(VerrouConnexion, cle_verrou_login(ADMIN_EMAIL))
    assert verrou is not None and verrou.bloque_jusqu is not None
    verrou.bloque_jusqu = utcnow() - timedelta(seconds=1)
    db_auth.commit()
    login(client, ADMIN_EMAIL, ADMIN_MDP)


def test_succes_remet_le_compteur_a_zero(client):
    for _ in range(4):
        client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": "mauvais"})
    login(client, ADMIN_EMAIL, ADMIN_MDP)
    for _ in range(4):
        assert client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": "x"}).status_code == 401


# ---------- Mots de passe ----------
def test_compte_cree_doit_changer_son_mdp(client, admin):
    r = client.post(
        "/api/admin/comptes",
        json={"nom_complet": "Chef Nouveau", "email": "chefn@test.ga", "password": "Provisoire2026",
              "roles": {"magasin": "chef_magasin"}},
        headers=admin,
    )
    assert r.status_code == 201, r.text
    assert r.json()["doit_changer_mdp"] is True
    h = login(client, "chefn@test.ga", "Provisoire2026")
    # Tant que le mot de passe n'est pas changé : 403 sur les routes métier, /me reste accessible
    r = client.get("/api/magasin/materiels", headers=h)
    assert r.status_code == 403 and "changer votre mot de passe" in r.json()["detail"]
    assert client.get("/api/auth/me", headers=h).status_code == 200
    r = client.put("/api/auth/mot-de-passe", json={"ancien_mot_de_passe": "Provisoire2026",
                                                   "nouveau_mot_de_passe": "ChefDefinitif2026"}, headers=h)
    assert r.status_code == 200, r.text
    assert client.get("/api/magasin/materiels", headers=h).status_code == 200


def test_changer_son_mot_de_passe(client, admin, db_auth):
    r = client.put(
        "/api/auth/mot-de-passe",
        json={"ancien_mot_de_passe": ADMIN_MDP, "nouveau_mot_de_passe": "NouveauMdp2026"},
        headers=admin,
    )
    assert r.status_code == 200, r.text
    assert r.json()["doit_changer_mdp"] is False
    assert client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_MDP}).status_code == 401
    login(client, ADMIN_EMAIL, "NouveauMdp2026")
    # La session courante reste valide
    assert client.get("/api/auth/me", headers=admin).status_code == 200
    assert "MDP_CHANGE" in _actions(db_auth)


def test_changer_mot_de_passe_controles(client, admin, chef):
    def changer(headers, ancien, nouveau):
        return client.put(
            "/api/auth/mot-de-passe", json={"ancien_mot_de_passe": ancien, "nouveau_mot_de_passe": nouveau}, headers=headers
        )

    r = changer(admin, "faux", "NouveauMdp2026")
    assert r.status_code == 400 and r.json()["detail"] == "Mot de passe actuel incorrect."
    r = changer(admin, ADMIN_MDP, "court1")
    assert r.status_code == 422 and "8 caractères" in r.json()["detail"]
    r = changer(admin, ADMIN_MDP, "sanschiffre")
    assert r.status_code == 422 and "une lettre et un chiffre" in r.json()["detail"]
    r = changer(admin, ADMIN_MDP, ADMIN_MDP)
    assert r.status_code == 400 and "différent" in r.json()["detail"]
    assert changer(chef, MDP, "ChefNouveau2026").status_code == 200


def test_mot_de_passe_provisoire_force_le_changement(client, admin, creer_compte, db_auth):
    cid = creer_compte("mag2@test.ga", "magasinier")
    h = login(client, "mag2@test.ga", MDP)
    r = client.put(f"/api/admin/comptes/{cid}/mot-de-passe", json={"nouveau_mot_de_passe": "Provisoire2026"},
                   headers=admin)
    assert r.status_code == 204, r.text
    assert client.get("/api/auth/me", headers=h).status_code == 401
    r = client.post("/api/auth/login", json={"email": "mag2@test.ga", "password": "Provisoire2026"})
    assert r.json()["user"]["doit_changer_mdp"] is True
    assert "MDP_REINITIALISE" in _actions(db_auth)


# ---------- Récupération administrateur ----------
def test_recuperation_avec_le_code(client, code_recuperation, admin, db_auth):
    r = client.post("/api/auth/recuperation", json={
        "email": ADMIN_EMAIL, "code": code_recuperation.lower().replace("-", " "),
        "nouveau_mot_de_passe": "Retrouve2026",
    })
    assert r.status_code == 200, r.text
    nouveau = r.json()["code_recuperation"]
    assert nouveau != code_recuperation
    assert client.get("/api/auth/me", headers=admin).status_code == 401
    login(client, ADMIN_EMAIL, "Retrouve2026")
    # L'ancien code est consommé
    r = client.post("/api/auth/recuperation", json={
        "email": ADMIN_EMAIL, "code": code_recuperation, "nouveau_mot_de_passe": "Encore2026x"})
    assert r.status_code == 401
    assert "RECUPERATION_ADMIN" in _actions(db_auth)


def test_recuperation_refusee_hors_super_admin(client, creer_compte):
    creer_compte("mag@test.ga", "magasinier")
    r = client.post("/api/auth/recuperation", json={
        "email": "mag@test.ga", "code": "AAAA-BBBB-CCCC-DDDD", "nouveau_mot_de_passe": "Pirate2026x"})
    assert r.status_code == 401


def test_recuperation_soumise_au_verrouillage(client, code_recuperation):
    for _ in range(4):
        r = client.post("/api/auth/recuperation", json={
            "email": ADMIN_EMAIL, "code": "AAAA-BBBB-CCCC-DDDD", "nouveau_mot_de_passe": "Pirate2026x"})
        assert r.status_code == 401
    r = client.post("/api/auth/recuperation", json={
        "email": ADMIN_EMAIL, "code": "AAAA-BBBB-CCCC-DDDD", "nouveau_mot_de_passe": "Pirate2026x"})
    assert r.status_code == 429
    # Même le bon code est refusé pendant le blocage
    r = client.post("/api/auth/recuperation", json={
        "email": ADMIN_EMAIL, "code": code_recuperation, "nouveau_mot_de_passe": "Pirate2026x"})
    assert r.status_code == 429


def test_regenerer_code_reserve_super_admin(client, admin, magasinier, code_recuperation):
    assert client.post("/api/auth/code-recuperation", headers=magasinier).status_code == 403
    r = client.post("/api/auth/code-recuperation", headers=admin)
    assert r.status_code == 200
    r = client.post("/api/auth/recuperation", json={
        "email": ADMIN_EMAIL, "code": code_recuperation, "nouveau_mot_de_passe": "Pirate2026x"})
    assert r.status_code == 401
