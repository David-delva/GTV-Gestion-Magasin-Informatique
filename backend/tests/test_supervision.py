"""Super Admin : tableau de bord général, journaux consolidés, horloge du poste."""
from __future__ import annotations

from datetime import timedelta

from tests.conftest import ADMIN_EMAIL, creer_materiel, dans


def test_tableau_bord_general(client, admin, magasinier, technicien, emprunteur):
    m = creer_materiel(client, magasinier, reference="TB-1")
    client.post("/api/magasin/mouvements/sortie", json={
        "materiel_id": m["id"], "emprunteur_id": emprunteur.id, "motif": "X", "date_retour_prevue": dans(3)},
        headers=magasinier)
    types = {t["prefixe"]: t["id"] for t in client.get("/api/informatique/types", headers=technicien).json()}
    e = client.post("/api/informatique/equipements", json={"type_id": types["PC"]}, headers=technicien).json()
    client.post("/api/informatique/interventions", json={"equipement_id": e["id"], "description": "Panne",
                                                         "priorite": "urgente"}, headers=technicien)
    client.post("/api/auth/login", json={"email": "mag@test.ga", "password": "faux"})
    tb = client.get("/api/admin/tableau-bord", headers=admin).json()
    assert tb["magasin"]["total"] == 1 and tb["magasin"]["en_pret"] == 1
    assert tb["informatique"]["en_maintenance"] == 1 and tb["informatique"]["interventions_urgentes"] == 1
    assert tb["securite"]["comptes_actifs"] == 3 and tb["securite"]["echecs_24h"] == 1
    assert tb["securite"]["sessions_ouvertes"] >= 3
    secteurs = {a["secteur"] for a in tb["alertes"]}
    assert {"sauvegarde", "informatique"} <= secteurs  # pas de destination externe, intervention urgente


def test_tableau_bord_reserve(client, magasinier, technicien):
    assert client.get("/api/admin/tableau-bord", headers=magasinier).status_code == 403
    assert client.get("/api/admin/tableau-bord", headers=technicien).status_code == 403


def test_journaux_consolides(client, admin, magasinier, technicien):
    creer_materiel(client, magasinier, reference="J-1")
    types = {t["prefixe"]: t["id"] for t in client.get("/api/informatique/types", headers=technicien).json()}
    client.post("/api/informatique/equipements", json={"type_id": types["PC"]}, headers=technicien)
    tous = client.get("/api/admin/journaux", params={"page_size": 200}, headers=admin).json()
    secteurs = {j["secteur"] for j in tous["items"]}
    assert secteurs == {"securite", "magasin", "informatique"}
    dates = [j["date"] for j in tous["items"]]
    assert dates == sorted(dates, reverse=True)
    assert tous["total"] == len(tous["items"])
    mag = client.get("/api/admin/journaux", params={"secteur": "magasin"}, headers=admin).json()
    assert {j["action"] for j in mag["items"]} == {"MATERIEL_CREE"}
    connexions = client.get("/api/admin/journaux", params={"action": "CONNEXION"}, headers=admin).json()
    assert connexions["total"] == 3 and all(j["secteur"] == "securite" for j in connexions["items"])
    # Pagination sur la vue fusionnée
    p1 = client.get("/api/admin/journaux", params={"page_size": 2}, headers=admin).json()
    p2 = client.get("/api/admin/journaux", params={"page_size": 2, "page": 2}, headers=admin).json()
    assert [j["date"] for j in p1["items"] + p2["items"]] == dates[:4]
    codes = {(a["secteur"], a["code"]) for a in client.get("/api/admin/journaux/actions", headers=admin).json()}
    assert ("securite", "CONNEXION") in codes and ("informatique", "AFFECTATION") in codes
    assert client.get("/api/admin/journaux", headers=magasinier).status_code == 403


def test_horloge_incoherente(client, admin, db_auth):
    from app.auth.services import horloge, parametres
    from app.bases import utcnow

    parametres.ecrire(db_auth, "derniere_heure_vue", (utcnow() + timedelta(days=2)).isoformat())
    db_auth.commit()
    alerte = horloge.verifier(db_auth)
    assert alerte is not None and alerte["sens"] == "recul"
    tb = client.get("/api/admin/tableau-bord", headers=admin).json()
    assert tb["securite"]["horloge_alerte"]["sens"] == "recul"
    journal = client.get("/api/admin/journaux", params={"action": "HORLOGE_INCOHERENTE"}, headers=admin).json()
    assert journal["total"] == 1
    assert client.post("/api/admin/horloge/acquitter", headers=admin).status_code == 204
    assert client.get("/api/admin/tableau-bord", headers=admin).json()["securite"]["horloge_alerte"] is None
    assert ADMIN_EMAIL
