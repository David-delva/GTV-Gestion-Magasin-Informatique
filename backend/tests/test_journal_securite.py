"""Journal d'activité du Magasin et séparation des journaux par base."""
from __future__ import annotations

from sqlalchemy import select

from tests.conftest import creer_materiel, dans


def _actions(db) -> list[str]:
    from app.magasin.models import Journal

    db.expire_all()
    return [j.action for j in db.scalars(select(Journal).order_by(Journal.id))]


def test_journal_trace_les_actions(client, admin, db, emprunteur):
    m = creer_materiel(client, admin, reference=None, designation="Caméra journal")
    client.put(f"/api/magasin/materiels/{m['id']}", json={"designation": "Caméra renommée"}, headers=admin)
    r = client.post(
        "/api/magasin/mouvements/sortie",
        json={"materiel_id": m["id"], "emprunteur_id": emprunteur.id, "motif": "Reportage", "date_retour_prevue": dans(5)},
        headers=admin,
    )
    client.post(f"/api/magasin/mouvements/{r.json()['id']}/retour", json={"etat_retour": "bon"}, headers=admin)
    actions = _actions(db)
    for attendu in ("MATERIEL_CREE", "MATERIEL_MODIFIE", "SORTIE", "RETOUR"):
        assert attendu in actions
    # La connexion est tracée dans la base Auth, pas dans le journal du Magasin
    assert "CONNEXION" not in actions

    page = client.get("/api/magasin/journal", params={"action": "MATERIEL_MODIFIE"}, headers=admin).json()
    assert page["total"] == 1
    entree = page["items"][0]
    assert entree["utilisateur_nom"] == "Administrateur"
    assert entree["libelle"] == "Matériel modifié"
    assert "Caméra journal → Caméra renommée" in entree["details"]["designation"]


def test_journal_reserve_administration_magasin(client, magasinier, chef, admin_magasin, technicien):
    assert client.get("/api/magasin/journal", headers=magasinier).status_code == 403
    assert client.get("/api/magasin/journal", headers=chef).status_code == 403
    assert client.get("/api/magasin/journal", headers=technicien).status_code == 403
    assert client.get("/api/magasin/journal", headers=admin_magasin).status_code == 200


def test_journal_nomme_l_operateur(client, magasinier, db):
    creer_materiel(client, magasinier, reference=None, designation="Trépied")
    from app.magasin.models import Journal

    db.expire_all()
    entree = db.scalars(select(Journal).where(Journal.action == "MATERIEL_CREE")).one()
    assert entree.utilisateur_nom == "Paul Magasin" and entree.utilisateur_id is not None


def test_journal_actions_liste(client, admin):
    codes = {a["code"] for a in client.get("/api/magasin/journal/actions", headers=admin).json()}
    assert {"SORTIE", "EMPRUNTEUR_CREE", "INVENTAIRE_CLOTURE"} <= codes


def test_sortie_refusee_non_journalisee(client, admin, db, emprunteur):
    m = creer_materiel(client, admin, etat="hors_service")
    r = client.post(
        "/api/magasin/mouvements/sortie",
        json={"materiel_id": m["id"], "emprunteur_id": emprunteur.id, "motif": "X", "date_retour_prevue": dans(5)},
        headers=admin,
    )
    assert r.status_code == 400
    assert "SORTIE" not in _actions(db)
