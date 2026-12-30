"""Réservations / planning du Magasin (v2) : conflits, garde de sortie, honorer, annulation, droits, exports."""
from __future__ import annotations

import io
import zipfile
from datetime import timedelta

import pytest
from sqlalchemy import text, update

from app.bases import utcnow
from app.magasin.models import Emprunteur, Journal, Reservation
from tests.conftest import creer_materiel, dans

API = "/api/magasin/reservations"


def _reserver(client, headers, emprunteur_id, materiel_ids, debut=24, fin=48, **kw):
    corps = {"emprunteur_id": emprunteur_id, "motif": "Tournage JT", "date_debut": dans(debut),
             "date_fin": dans(fin), "materiel_ids": materiel_ids, **kw}
    return client.post(API, json=corps, headers=headers)


def _autre_emprunteur(db, nom="Jean Autre"):
    e = Emprunteur(nom_complet=nom, service="Sport")
    db.add(e)
    db.commit()
    db.refresh(e)
    return e


def test_creation_numero_et_journal(client, magasinier, emprunteur, db):
    m = creer_materiel(client, magasinier)
    r = _reserver(client, magasinier, emprunteur.id, [m["id"]])
    assert r.status_code == 201, r.text
    res = r.json()
    annee = utcnow().year
    assert res["numero"].startswith("RES-") and res["numero"].endswith("-0001")
    assert res["statut"] == res["statut_calcule"] == "confirmee"
    assert res["cree_par"] == "Paul Magasin" and res["nb_lignes"] == 1 and res["nb_sorties"] == 0
    r2 = _reserver(client, magasinier, emprunteur.id, [creer_materiel(client, magasinier, reference="R2")["id"]])
    assert r2.json()["numero"].endswith("-0002") and str(annee - 1) not in r2.json()["numero"][:9]
    assert db.query(Journal).filter(Journal.action == "RESERVATION_CREEE").count() == 2


def test_conflit_de_dates_refuse_et_periode_adjacente_acceptee(client, magasinier, emprunteur, db):
    m = creer_materiel(client, magasinier)
    premiere = _reserver(client, magasinier, emprunteur.id, [m["id"]], 24, 48).json()
    autre = _autre_emprunteur(db)
    r = _reserver(client, magasinier, autre.id, [m["id"]], 36, 60)
    assert r.status_code == 400
    assert premiere["numero"] in r.json()["detail"] and "Marie Emprunteuse" in r.json()["detail"]
    # Adjacente : commence exactement quand la première finit
    corps = {"emprunteur_id": autre.id, "motif": "Suite", "date_debut": premiere["date_fin"],
             "date_fin": dans(72), "materiel_ids": [m["id"]]}
    assert client.post(API, json=corps, headers=magasinier).status_code == 201


def test_materiel_en_reparation_refuse_et_pret_en_cours_avertit(client, magasinier, emprunteur, db):
    panne = creer_materiel(client, magasinier, reference="P1", etat="en_reparation")
    r = _reserver(client, magasinier, emprunteur.id, [panne["id"]])
    assert r.status_code == 400 and "en réparation" in r.json()["detail"]

    m = creer_materiel(client, magasinier, reference="P2")
    autre = _autre_emprunteur(db)
    sortie = client.post("/api/magasin/mouvements/sortie", json={
        "materiel_id": m["id"], "emprunteur_id": autre.id, "motif": "Reportage", "date_retour_prevue": dans(30),
    }, headers=magasinier)
    assert sortie.status_code == 201, sortie.text
    r = _reserver(client, magasinier, emprunteur.id, [m["id"]], 24, 48)
    assert r.status_code == 201
    assert any("en prêt chez Jean Autre" in a for a in r.json()["avertissements"])


def test_disponibilite(client, magasinier, emprunteur, db):
    libre = creer_materiel(client, magasinier, reference="L1")
    pris = creer_materiel(client, magasinier, reference="L2")
    hs = creer_materiel(client, magasinier, reference="L3", etat="hors_service")
    res = _reserver(client, magasinier, emprunteur.id, [pris["id"]]).json()
    corps = {"materiel_ids": [libre["id"], pris["id"], hs["id"]], "date_debut": dans(30), "date_fin": dans(40)}
    d = {x["reference"]: x["statut"] for x in client.post(f"{API}/disponibilite", json=corps, headers=magasinier).json()}
    assert d == {"L1": "libre", "L2": "conflit", "L3": "indisponible"}
    # La réservation elle-même n'est pas un conflit quand on la modifie
    corps["exclure_reservation_id"] = res["id"]
    d = {x["reference"]: x["statut"] for x in client.post(f"{API}/disponibilite", json=corps, headers=magasinier).json()}
    assert d["L2"] == "libre"


def test_sortie_d_un_materiel_reserve_par_un_autre_refusee(client, magasinier, emprunteur, db):
    m = creer_materiel(client, magasinier)
    res = _reserver(client, magasinier, emprunteur.id, [m["id"]], 24, 48).json()
    autre = _autre_emprunteur(db)
    sortie = {"materiel_id": m["id"], "motif": "Imprévu", "date_retour_prevue": dans(30)}
    r = client.post("/api/magasin/mouvements/sortie", json={**sortie, "emprunteur_id": autre.id}, headers=magasinier)
    assert r.status_code == 400 and res["numero"] in r.json()["detail"]
    # Un prêt court, rendu avant le début de la réservation, reste possible
    court = {**sortie, "emprunteur_id": autre.id, "date_retour_prevue": dans(20)}
    assert client.post("/api/magasin/mouvements/sortie", json=court, headers=magasinier).status_code == 201


def test_honorer_cree_les_sorties(client, magasinier, emprunteur, db):
    m1 = creer_materiel(client, magasinier, reference="H1")
    m2 = creer_materiel(client, magasinier, reference="H2")
    res = _reserver(client, magasinier, emprunteur.id, [m1["id"], m2["id"]], 1, 30).json()
    r = client.post(f"{API}/{res['id']}/honorer", json={}, headers=magasinier)
    assert r.status_code == 200, r.text
    corps = r.json()
    assert len(corps["mouvements"]) == 2 and corps["erreurs"] == []
    assert corps["reservation"]["statut"] == "honoree" and corps["reservation"]["nb_sorties"] == 2
    mv = client.get(f"/api/magasin/mouvements?materiel_id={m1['id']}", headers=magasinier).json()["items"][0]
    assert mv["en_cours"] and res["numero"] in mv["motif"]
    assert mv["date_retour_prevue"][:16] == res["date_fin"][:16]
    assert client.get(f"/api/magasin/materiels/{m1['id']}", headers=magasinier).json()["etat"] == "en_pret"
    # Déjà honorée : refus
    assert client.post(f"{API}/{res['id']}/honorer", json={}, headers=magasinier).status_code == 400


def test_honorer_partiel_si_un_materiel_est_indisponible(client, magasinier, emprunteur, db):
    m1 = creer_materiel(client, magasinier, reference="H1")
    m2 = creer_materiel(client, magasinier, reference="H2")
    res = _reserver(client, magasinier, emprunteur.id, [m1["id"], m2["id"]], 1, 30).json()
    client.put(f"/api/magasin/materiels/{m2['id']}", json={**m2, "etat": "en_reparation"}, headers=magasinier)
    corps = client.post(f"{API}/{res['id']}/honorer", json={}, headers=magasinier).json()
    assert len(corps["mouvements"]) == 1
    assert [e["reference"] for e in corps["erreurs"]] == ["H2"]
    assert corps["reservation"]["statut"] == "confirmee" and corps["reservation"]["nb_sorties"] == 1


def test_honorer_trop_tot_refuse(client, magasinier, emprunteur):
    m = creer_materiel(client, magasinier)
    res = _reserver(client, magasinier, emprunteur.id, [m["id"]], 24 * 5, 24 * 6).json()
    r = client.post(f"{API}/{res['id']}/honorer", json={}, headers=magasinier)
    assert r.status_code == 400 and "Trop tôt" in r.json()["detail"]


def test_annulation_journalisee_libere_le_materiel(client, magasinier, emprunteur, db):
    m = creer_materiel(client, magasinier)
    res = _reserver(client, magasinier, emprunteur.id, [m["id"]]).json()
    r = client.post(f"{API}/{res['id']}/annuler", json={"motif": "Tournage reporté"}, headers=magasinier)
    assert r.status_code == 200
    assert r.json()["statut"] == "annulee" and r.json()["motif_annulation"] == "Tournage reporté"
    assert db.query(Journal).filter(Journal.action == "RESERVATION_ANNULEE").count() == 1
    autre = _autre_emprunteur(db)
    assert _reserver(client, magasinier, autre.id, [m["id"]]).status_code == 201
    assert client.post(f"{API}/{res['id']}/annuler", json={}, headers=magasinier).status_code == 400


def test_modification(client, magasinier, emprunteur, db):
    m1 = creer_materiel(client, magasinier, reference="M1")
    m2 = creer_materiel(client, magasinier, reference="M2")
    res = _reserver(client, magasinier, emprunteur.id, [m1["id"]]).json()
    corps = {"emprunteur_id": emprunteur.id, "motif": "JT modifié", "date_debut": dans(26), "date_fin": dans(50),
             "materiel_ids": [m1["id"], m2["id"]]}
    r = client.put(f"{API}/{res['id']}", json=corps, headers=magasinier)
    assert r.status_code == 200, r.text
    assert [x["reference"] for x in r.json()["lignes"]] == ["M1", "M2"] and r.json()["motif"] == "JT modifié"
    j = db.query(Journal).filter(Journal.action == "RESERVATION_MODIFIEE").one()
    assert "materiels" in j.details


def test_non_honoree_calculee(client, magasinier, emprunteur, db):
    m = creer_materiel(client, magasinier)
    res = _reserver(client, magasinier, emprunteur.id, [m["id"]], 1, 30).json()
    db.execute(update(Reservation).where(Reservation.id == res["id"])
               .values(date_debut=utcnow() - timedelta(hours=30)))
    db.commit()
    detail = client.get(f"{API}/{res['id']}", headers=magasinier).json()
    assert detail["statut"] == "confirmee" and detail["statut_calcule"] == "non_honoree"
    liste = client.get(f"{API}?statut=non_honoree", headers=magasinier).json()
    assert [x["id"] for x in liste["items"]] == [res["id"]]
    assert client.get(f"{API}?statut=confirmee", headers=magasinier).json()["total"] == 0
    assert client.get(f"{API}/compteurs", headers=magasinier).json()["non_honorees"] == 1


def test_planning_et_a_preparer(client, magasinier, emprunteur, monkeypatch):
    m1 = creer_materiel(client, magasinier, reference="PL1")
    creer_materiel(client, magasinier, reference="PL2")
    res = _reserver(client, magasinier, emprunteur.id, [m1["id"]], 1, 30).json()
    du = utcnow().date() - timedelta(days=1)
    au = du + timedelta(days=7)
    p = client.get(f"{API}/planning?du={du}&au={au}", headers=magasinier).json()
    assert p["total_materiels"] == 2
    assert [(b["type"], b["reservation_id"]) for b in p["barres"]] == [("reservation", res["id"])]
    p = client.get(f"{API}/planning?du={du}&au={au}&occupes_seulement=true", headers=magasinier).json()
    assert [m["reference"] for m in p["materiels"]] == ["PL1"]
    assert client.get(f"{API}/planning?du={au}&au={du}", headers=magasinier).status_code == 400
    # « Aujourd'hui » = jour local du début : sinon, après 23 h, le début (dans 1 h) tombe le lendemain.
    from datetime import datetime

    from app.core.commun import fuseau_local
    from app.magasin.services import reservations as service

    jour_debut = datetime.fromisoformat(res["date_debut"].replace("Z", "+00:00")).astimezone(fuseau_local()).date()
    monkeypatch.setattr(service, "aujourd_hui_local", lambda: jour_debut)
    assert [r["id"] for r in client.get(f"{API}/a-preparer", headers=magasinier).json()] == [res["id"]]


def test_tri_et_recherche(client, magasinier, emprunteur, db):
    m1 = creer_materiel(client, magasinier, reference="T1")
    m2 = creer_materiel(client, magasinier, reference="T2")
    a = _reserver(client, magasinier, emprunteur.id, [m1["id"]], 10, 20).json()
    b = _reserver(client, magasinier, _autre_emprunteur(db).id, [m2["id"]], 5, 50).json()
    ids = [x["id"] for x in client.get(f"{API}?tri=date_debut", headers=magasinier).json()["items"]]
    assert ids == [b["id"], a["id"]]
    ids = [x["id"] for x in client.get(f"{API}?tri=-date_fin", headers=magasinier).json()["items"]]
    assert ids == [b["id"], a["id"]]
    ids = [x["id"] for x in client.get(f"{API}?tri=emprunteur", headers=magasinier).json()["items"]]
    assert ids == [b["id"], a["id"]]  # Jean avant Marie
    r = client.get(f"{API}?tri=inconnu", headers=magasinier)
    assert r.status_code == 400 and "inconnu" in r.json()["detail"]
    assert client.get(f"{API}?q=T2", headers=magasinier).json()["total"] == 1


def test_droits(client, chef, magasinier, emprunteur):
    m = creer_materiel(client, magasinier)
    assert _reserver(client, chef, emprunteur.id, [m["id"]]).status_code == 403
    res = _reserver(client, magasinier, emprunteur.id, [m["id"]]).json()
    assert client.get(API, headers=chef).status_code == 200
    assert client.post(f"{API}/{res['id']}/annuler", json={}, headers=chef).status_code == 403
    assert client.post(f"{API}/{res['id']}/honorer", json={}, headers=chef).status_code == 403


def test_exports_et_archive(client, magasinier, emprunteur):
    m = creer_materiel(client, magasinier)
    res = _reserver(client, magasinier, emprunteur.id, [m["id"]]).json()
    r = client.get(f"{API}/{res['id']}/preparation.pdf", headers=magasinier)
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert client.get("/api/magasin/exports/reservations.pdf", headers=magasinier).content.startswith(b"%PDF")
    r = client.get(f"/api/magasin/exports/reservations.xlsx?ids={res['id']}", headers=magasinier)
    assert r.status_code == 200 and r.content[:2] == b"PK"
    assert client.get("/api/magasin/exports/reservations.xlsx?ids=a,b", headers=magasinier).status_code == 400
    zf = zipfile.ZipFile(io.BytesIO(client.get("/api/magasin/exports/archive.zip", headers=magasinier).content))
    assert {"reservations.pdf", "reservations.xlsx"} <= set(zf.namelist())


@pytest.mark.parametrize("depart", [1, 2])
def test_migration_depuis_v1_et_v2(racine, depart):
    """Une base Magasin v1 (sans réservations) ou v2 (sans état figé des inventaires) est mise à jour sans perte."""
    from app.bases.registre import MAGASIN, fermer_tout

    MAGASIN.initialiser()
    with MAGASIN.engine().begin() as cnx:
        if depart == 1:
            cnx.execute(text("DROP TABLE reservation_lignes"))
            cnx.execute(text("DROP TABLE reservations"))
        cnx.execute(text("ALTER TABLE inventaires DROP COLUMN etat_attendu"))
        cnx.execute(text("DELETE FROM schema_version"))
        cnx.execute(text("INSERT INTO schema_version VALUES (:v, '2026-01-01')"), {"v": depart})
        cnx.execute(text("INSERT INTO emprunteurs (nom_complet, actif) VALUES ('Ancien', 1)"))
        cnx.execute(text("INSERT INTO materiels (id, reference, designation, etat, created_at) "
                         "VALUES (1, 'A-1', 'Caméra', 'disponible', '2026-01-01')"))
        cnx.execute(text("INSERT INTO inventaires (materiel_id, reference_session, date_inventaire, present) "
                         "VALUES (1, 'INV-1', '2026-01-01', 1)"))
    fermer_tout()
    MAGASIN.initialiser()
    with MAGASIN.engine().connect() as cnx:
        assert cnx.execute(text("SELECT MAX(version) FROM schema_version")).scalar() == MAGASIN.version == 4
        assert cnx.execute(text("SELECT reference_session, etat_attendu FROM inventaires")).all() == [("INV-1", None)]
        assert cnx.execute(text("SELECT COUNT(*) FROM reservations")).scalar() == 0
        assert cnx.execute(text("SELECT COUNT(*) FROM emprunteurs WHERE nom_complet = 'Ancien'")).scalar() == 1
