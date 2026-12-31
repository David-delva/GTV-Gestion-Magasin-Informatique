"""Date de sortie saisissable, exports Excel, inventaire par scan, à propos (v1.1)."""
from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone

from openpyxl import load_workbook
from sqlalchemy import update

from app.magasin.models import Inventaire
from tests.conftest import creer_materiel, dans


def _il_y_a(heures: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=heures)).isoformat()


def _sortie(client, headers, mid, uid, **kw):
    corps = {"materiel_id": mid, "emprunteur_id": uid, "motif": "Tournage", "date_retour_prevue": dans(24), **kw}
    return client.post("/api/magasin/mouvements/sortie", json=corps, headers=headers)


# ---------- Date de sortie ----------
def test_sortie_a_posteriori(client, admin, emprunteur):
    m = creer_materiel(client, admin)
    r = _sortie(client, admin, m["id"], emprunteur.id, date_sortie=_il_y_a(5), date_retour_prevue=_il_y_a(1))
    assert r.status_code == 201, r.text
    mv = r.json()
    assert datetime.fromisoformat(mv["date_mouvement"]) < datetime.now(timezone.utc) - timedelta(hours=4)
    assert mv["en_retard"] is True  # retour prévu déjà dépassé
    entree = client.get("/api/magasin/journal", params={"action": "SORTIE"}, headers=admin).json()["items"][0]
    assert entree["details"]["saisie"] == "a posteriori"


def test_sortie_date_invalide(client, admin, emprunteur):
    m = creer_materiel(client, admin)
    r = _sortie(client, admin, m["id"], emprunteur.id, date_sortie=dans(2))
    assert r.status_code == 400 and "futur" in r.json()["detail"]
    r = _sortie(client, admin, m["id"], emprunteur.id, date_sortie=_il_y_a(24 * 91))
    assert r.status_code == 400 and "90 jours" in r.json()["detail"]
    r = _sortie(client, admin, m["id"], emprunteur.id, date_sortie=_il_y_a(5), date_retour_prevue=_il_y_a(6))
    assert r.status_code == 400 and "postérieure" in r.json()["detail"]
    # Sans date de sortie : maintenant, retour prévu dans le passé refusé
    r = _sortie(client, admin, m["id"], emprunteur.id, date_retour_prevue=_il_y_a(1))
    assert r.status_code == 400


def test_sortie_anterieure_au_dernier_retour(client, admin, emprunteur):
    m = creer_materiel(client, admin)
    mv = _sortie(client, admin, m["id"], emprunteur.id).json()
    client.post(f"/api/magasin/mouvements/{mv['id']}/retour", json={"etat_retour": "bon"}, headers=admin)
    r = _sortie(client, admin, m["id"], emprunteur.id, date_sortie=_il_y_a(2))
    assert r.status_code == 400 and "dernier retour" in r.json()["detail"]


def test_telephone_emprunteur(client, admin, db, emprunteur):
    emprunteur.telephone = "+241 77 00 00 00"
    db.commit()
    m = creer_materiel(client, admin)
    assert _sortie(client, admin, m["id"], emprunteur.id).json()["emprunteur_telephone"] == "+241 77 00 00 00"


# ---------- Exports ----------
def _classeur(reponse):
    assert reponse.status_code == 200, reponse.text
    assert reponse.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert "attachment" in reponse.headers["content-disposition"]
    return load_workbook(io.BytesIO(reponse.content))


def test_export_materiels(client, admin, chef):
    creer_materiel(client, admin, reference="EXP-1", valeur_achat=1_500_000)
    creer_materiel(client, admin, reference="EXP-2", etat="hors_service", valeur_achat=500_000)
    wb = _classeur(client.get("/api/magasin/exports/materiels.xlsx", headers=chef))
    ws = wb["Matériel"]
    assert ws["A4"].value == "Référence"
    assert [ws.cell(row=r, column=1).value for r in (5, 6)] == ["EXP-1", "EXP-2"]
    assert ws["E6"].value == "Hors service"
    assert ws["G5"].number_format == '#,##0 "FCFA"'
    assert ws.cell(row=ws.max_row, column=7).value == 2_000_000
    # Filtre identique à la liste
    wb = _classeur(client.get("/api/magasin/exports/materiels.xlsx", params={"etat": "hors_service"}, headers=chef))
    assert wb["Matériel"]["A5"].value == "EXP-2"
    assert wb["Matériel"]["A6"].value is None


def test_export_mouvements_et_rapport(client, admin, emprunteur):
    m = creer_materiel(client, admin, reference="EXP-M")
    _sortie(client, admin, m["id"], emprunteur.id)
    ws = _classeur(client.get("/api/magasin/exports/mouvements.xlsx", params={"en_cours": True}, headers=admin))["Mouvements"]
    assert ws["C5"].value == "EXP-M"
    assert ws["M5"].value == "En cours"
    assert isinstance(ws["B5"].value, datetime)
    wb = _classeur(client.get("/api/magasin/exports/rapport.xlsx", headers=admin))
    assert wb.sheetnames == ["Synthèse", "Matériels", "Emprunteurs", "Catégories", "Détail"]
    assert wb["Synthèse"]["B5"].value == 1
    assert wb["Matériels"]["A5"].value == "EXP-M"


def test_export_non_authentifie(client):
    assert client.get("/api/magasin/exports/materiels.xlsx").status_code == 401


# ---------- Inventaire ----------
def test_inventaire_complet(client, admin, magasinier, chef, emprunteur):
    present = creer_materiel(client, admin, reference="INV-A", code_barre="1111")
    abime = creer_materiel(client, admin, reference="INV-B", code_barre="2222")
    manquant = creer_materiel(client, admin, reference="INV-C", code_barre="3333")
    prete = creer_materiel(client, admin, reference="INV-D", code_barre="4444")
    _sortie(client, admin, prete["id"], emprunteur.id)

    assert client.post("/api/magasin/inventaires", json={}, headers=chef).status_code == 403
    r = client.post("/api/magasin/inventaires", json={"remarque": "Inventaire annuel"}, headers=magasinier)
    assert r.status_code == 201, r.text
    ref = r.json()["reference_session"]
    assert ref.startswith("INV-")
    assert r.json()["nb_attendus"] == 4
    # Une seule session ouverte à la fois
    assert client.post("/api/magasin/inventaires", json={}, headers=admin).status_code == 400

    r = client.post(f"/api/magasin/inventaires/{ref}/scan", json={"code_barre": "1111"}, headers=magasinier)
    assert r.status_code == 200 and r.json()["deja_scanne"] is False
    r = client.post(f"/api/magasin/inventaires/{ref}/scan", json={"code_barre": "1111"}, headers=magasinier)
    assert r.json()["deja_scanne"] is True
    r = client.post(
        f"/api/magasin/inventaires/{ref}/scan", json={"code_barre": "inv-b", "etat_constate": "panne"}, headers=magasinier
    )
    assert r.json()["ligne"]["ecart"] is True  # saisi par la référence, en panne alors que « disponible »
    r = client.post(f"/api/magasin/inventaires/{ref}/scan", json={"code_barre": "9999"}, headers=magasinier)
    assert r.status_code == 404

    d = client.get(f"/api/magasin/inventaires/{ref}", headers=chef).json()
    assert (d["nb_presents"], d["nb_en_pret"], d["nb_manquants"], d["cloture"]) == (2, 1, 1, False)

    d = client.post(f"/api/magasin/inventaires/{ref}/cloturer", headers=magasinier).json()
    assert d["cloture"] is True
    assert (d["nb_attendus"], d["nb_presents"], d["nb_en_pret"], d["nb_manquants"], d["nb_ecarts"]) == (4, 2, 1, 1, 1)
    lignes = {l["reference"]: l for l in d["lignes"]}
    assert lignes["INV-C"]["present"] is False and lignes["INV-C"]["etat_attendu"] == "disponible"
    assert lignes["INV-D"]["etat_attendu"] == "en_pret"
    assert lignes["INV-A"]["present"] is True

    r = client.post(f"/api/magasin/inventaires/{ref}/scan", json={"code_barre": "3333"}, headers=magasinier)
    assert r.status_code == 400
    assert client.post(f"/api/magasin/inventaires/{ref}/cloturer", headers=magasinier).status_code == 400

    liste = client.get("/api/magasin/inventaires", headers=chef).json()
    assert liste[0]["reference_session"] == ref and liste[0]["nb_manquants"] == 1

    wb = _classeur(client.get(f"/api/magasin/exports/inventaires/{ref}.xlsx", headers=chef))
    statuts = {wb["Détail"].cell(row=r, column=1).value: wb["Détail"].cell(row=r, column=6).value for r in range(5, 9)}
    assert statuts == {"INV-A": "Présent", "INV-B": "Présent", "INV-C": "Manquant", "INV-D": "En prêt"}
    _ = (present, abime, manquant)


def test_inventaire_annuler_pointage(client, admin):
    m = creer_materiel(client, admin, code_barre="5555")
    ref = client.post("/api/magasin/inventaires", json={}, headers=admin).json()["reference_session"]
    client.post(f"/api/magasin/inventaires/{ref}/scan", json={"code_barre": "5555"}, headers=admin)
    r = client.delete(f"/api/magasin/inventaires/{ref}/pointages/{m['id']}", headers=admin)
    assert r.status_code == 200 and r.json()["nb_presents"] == 0


def test_inventaire_introuvable(client, admin):
    assert client.get("/api/magasin/inventaires/INV-INCONNU", headers=admin).status_code == 404


def test_suppression_materiel_inventorie(client, admin):
    m = creer_materiel(client, admin, code_barre="6666")
    ref = client.post("/api/magasin/inventaires", json={}, headers=admin).json()["reference_session"]
    client.post(f"/api/magasin/inventaires/{ref}/scan", json={"code_barre": "6666"}, headers=admin)
    assert client.delete(f"/api/magasin/materiels/{m['id']}", headers=admin).status_code == 204


COMPTEURS = ("nb_attendus", "nb_presents", "nb_en_pret", "nb_manquants", "nb_ecarts")


def test_inventaire_cloture_ne_change_plus(client, admin, emprunteur):
    """Réparation, retour, prêt ou suppression après la clôture : le résultat reste celui de la clôture."""
    ids = {r: creer_materiel(client, admin, reference=r, code_barre=f"CB-{r}")["id"]
           for r in ("BON", "ABIME", "MANQUE", "RENDU", "PRETE", "EFFACE")}
    # RENDU : encore noté en prêt mais présent au Magasin ; PRETE : en prêt et absent
    prets = {r: _sortie(client, admin, ids[r], emprunteur.id).json()["id"] for r in ("RENDU", "PRETE")}
    ref = client.post("/api/magasin/inventaires", json={}, headers=admin).json()["reference_session"]
    url = f"/api/magasin/inventaires/{ref}"
    for code, etat in (("BON", "bon"), ("ABIME", "panne"), ("RENDU", "bon")):
        r = client.post(f"{url}/scan", json={"code_barre": code, "etat_constate": etat}, headers=admin)
        assert r.status_code == 200, r.text
    fige = client.post(f"{url}/cloturer", headers=admin).json()
    assert [fige[c] for c in COMPTEURS] == [6, 3, 1, 2, 2]

    # Tout ce que l'inventaire fait découvrir est corrigé ensuite
    r = client.put(f"/api/magasin/materiels/{ids['ABIME']}", json={"etat": "en_reparation"}, headers=admin)
    assert r.status_code == 200
    for mv in prets.values():
        assert client.post(f"/api/magasin/mouvements/{mv}/retour", json={"etat_retour": "bon"},
                           headers=admin).status_code == 200
    assert _sortie(client, admin, ids["MANQUE"], emprunteur.id).status_code == 201
    assert client.delete(f"/api/magasin/materiels/{ids['EFFACE']}", headers=admin).status_code == 204

    apres = client.get(url, headers=admin).json()
    assert [apres[c] for c in COMPTEURS] == [6, 3, 1, 2, 2]
    assert apres["lignes"] == [ligne for ligne in fige["lignes"] if ligne["reference"] != "EFFACE"]
    liste = client.get("/api/magasin/inventaires", headers=admin).json()
    assert [liste[0][c] for c in COMPTEURS] == [6, 3, 1, 2, 2]
    wb = _classeur(client.get(f"/api/magasin/exports/inventaires/{ref}.xlsx", headers=admin))
    statuts = {wb["Détail"].cell(row=r, column=1).value: wb["Détail"].cell(row=r, column=6).value for r in range(5, 10)}
    assert statuts == {"ABIME": "Présent", "BON": "Présent", "MANQUE": "Manquant", "PRETE": "En prêt",
                       "RENDU": "Présent"}


def test_inventaire_cloture_avant_la_base_v3(client, admin, emprunteur, db):
    """Clôture ancienne, sans état figé : compteurs du journal, et un manquant prêté depuis reste un manquant."""
    m = creer_materiel(client, admin, reference="ANCIEN", code_barre="7777")
    ref = client.post("/api/magasin/inventaires", json={}, headers=admin).json()["reference_session"]
    client.post(f"/api/magasin/inventaires/{ref}/cloturer", headers=admin)
    db.execute(update(Inventaire).values(etat_attendu=None))
    db.commit()
    assert _sortie(client, admin, m["id"], emprunteur.id).status_code == 201
    d = client.get(f"/api/magasin/inventaires/{ref}", headers=admin).json()
    assert (d["nb_manquants"], d["nb_en_pret"]) == (1, 0)
    assert d["lignes"][0]["present"] is False and d["lignes"][0]["etat_attendu"] == "disponible"


# ---------- À propos ----------
def test_a_propos(client, chef, admin):
    from app import __version__

    r = client.get("/api/a-propos", headers=chef)
    assert r.status_code == 200
    data = r.json()
    assert data["version"] == __version__
    assert set(data["bases"]) == {"auth", "magasin", "informatique", "rh"}
    assert all(taille > 0 for taille in data["bases"].values())
    assert all(v >= 1 for v in data["versions_schemas"].values())
    assert data["mode"] == "developpement"
    assert client.get("/api/a-propos/journal-technique", headers=chef).status_code == 403
