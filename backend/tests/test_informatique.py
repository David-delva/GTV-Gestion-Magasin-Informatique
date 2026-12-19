"""Secteur Informatique : parc, affectations, maintenance, logiciels, inventaire, pièces jointes, rapports."""
from __future__ import annotations

import io
import zipfile
from datetime import date, timedelta

import pytest
from openpyxl import load_workbook

from app.magasin.services.references import ean13_valide
from tests.conftest import dans, entete_profil

API = "/api/informatique"


def _types(client, h) -> dict[str, int]:
    return {t["prefixe"]: t["id"] for t in client.get(f"{API}/types", headers=h).json()}


def _equipement(client, h, prefixe="PC", **kw) -> dict:
    corps = {"type_id": _types(client, h)[prefixe], "marque": "Dell", "modele": "OptiPlex", **kw}
    r = client.post(f"{API}/equipements", json=corps, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def _agent(client, h, nom="Aline Mba", **kw) -> dict:
    r = client.post(f"{API}/agents", json={"nom_complet": nom, "service": "Rédaction", **kw}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def _etat(client, h, eid) -> str:
    return client.get(f"{API}/equipements/{eid}", headers=h).json()["etat"]


# ---------- Référentiel et fiches ----------
def test_types_par_defaut(client, technicien):
    prefixes = _types(client, technicien)
    assert {"PC", "POR", "ECR", "IMP", "SRV", "RES", "PER", "TEL", "ACC"} <= set(prefixes)


def test_identifiants_et_codes_barres(client, technicien):
    e1 = _equipement(client, technicien, numero_serie="SN-1")
    e2 = _equipement(client, technicien, numero_serie="SN-2")
    p1 = _equipement(client, technicien, prefixe="POR")
    assert (e1["identifiant"], e2["identifiant"], p1["identifiant"]) == ("GTV-IT-PC-001", "GTV-IT-PC-002",
                                                                         "GTV-IT-POR-001")
    assert e1["etat"] == "en_stock" and e1["designation"] == "Dell OptiPlex"
    code = e1["code_barre"]
    assert code.startswith("21") and ean13_valide(code)
    for valeur in (code, "gtv-it-pc-001", "sn-1"):
        assert client.get(f"{API}/equipements/par-code/{valeur}", headers=technicien).json()["id"] == e1["id"]
    assert client.get(f"{API}/equipements/par-code/20000000000017", headers=technicien).status_code == 404


def test_unicites(client, technicien):
    _equipement(client, technicien, numero_serie="DOUBLE")
    h = technicien
    r = client.post(f"{API}/equipements", json={"type_id": _types(client, h)["PC"], "numero_serie": "double"}, headers=h)
    assert r.status_code == 400 and "numéro de série" in r.json()["detail"]
    r = client.post(f"{API}/equipements", json={"type_id": _types(client, h)["PC"], "identifiant": "gtv-it-pc-001"},
                    headers=h)
    assert r.status_code == 400
    r = client.post(f"{API}/equipements", json={"type_id": 999}, headers=h)
    assert r.status_code == 400
    futur = (date.today() + timedelta(days=30)).isoformat()
    r = client.post(f"{API}/equipements", json={"type_id": _types(client, h)["PC"], "date_acquisition": futur}, headers=h)
    assert r.status_code == 400


def test_modification_et_recherche(client, technicien):
    e = _equipement(client, technicien, numero_serie="ABC-1")
    r = client.put(f"{API}/equipements/{e['id']}", json={"emplacement": "Bureau 4", "configuration": "16 Go RAM"},
                   headers=technicien)
    assert r.status_code == 200 and r.json()["emplacement"] == "Bureau 4"
    # L'état ne se modifie pas par la fiche
    r = client.put(f"{API}/equipements/{e['id']}", json={"etat": "reforme"}, headers=technicien)
    assert r.json()["etat"] == "en_stock"
    assert client.get(f"{API}/equipements", params={"q": "abc"}, headers=technicien).json()["total"] == 1
    assert client.get(f"{API}/equipements", params={"q": "bureau 4"}, headers=technicien).json()["total"] == 1


def test_nouveau_type_prefixe(client, technicien):
    r = client.post(f"{API}/types", json={"nom": "Vidéoprojecteur"}, headers=technicien)
    assert r.status_code == 201 and r.json()["prefixe"] == "VID"
    assert client.post(f"{API}/types", json={"nom": "Autre", "prefixe": "pc"}, headers=technicien).status_code == 400
    e = _equipement(client, technicien, prefixe="VID")
    assert e["identifiant"] == "GTV-IT-VID-001"


# ---------- Affectations, prêts, retours, réforme ----------
def test_cycle_affectation(client, technicien):
    e = _equipement(client, technicien)
    a = _agent(client, technicien)
    r = client.post(f"{API}/equipements/{e['id']}/affecter", json={"agent_id": a["id"], "emplacement": "Bureau 12"},
                    headers=technicien)
    assert r.status_code == 201, r.text
    assert r.json()["service"] == "Rédaction" and r.json()["en_cours"] is True
    fiche = client.get(f"{API}/equipements/{e['id']}", headers=technicien).json()
    assert fiche["etat"] == "en_service" and fiche["agent_nom"] == "Aline Mba"
    # Double affectation refusée
    r = client.post(f"{API}/equipements/{e['id']}/affecter", json={"service": "Direction"}, headers=technicien)
    assert r.status_code == 400 and "en service" in r.json()["detail"]
    # Transfert : l'historique garde les deux affectations
    b = _agent(client, technicien, nom="Brice Ndong", service="Production")
    r = client.post(f"{API}/equipements/{e['id']}/transferer", json={"agent_id": b["id"]}, headers=technicien)
    assert r.status_code == 201
    historique = client.get(f"{API}/equipements/{e['id']}/affectations", headers=technicien).json()
    assert [x["en_cours"] for x in historique] == [True, False]
    assert client.get(f"{API}/agents/{a['id']}", headers=technicien).json()["nb_equipements"] == 0
    # Agent détenteur : désactivation refusée
    assert client.put(f"{API}/agents/{b['id']}", json={"actif": False}, headers=technicien).status_code == 400
    r = client.post(f"{API}/equipements/{e['id']}/retour", json={}, headers=technicien)
    assert r.status_code == 200 and r.json()["etat"] == "en_stock" and r.json()["agent_id"] is None
    types = [m["type"] for m in client.get(f"{API}/equipements/{e['id']}/mouvements", headers=technicien).json()]
    assert types == ["retour", "transfert", "affectation", "entree"]


def test_affectation_concurrente(client, technicien, db_info):
    """Deux affectations simultanées : l'UPDATE conditionnel n'en laisse passer qu'une."""
    from concurrent.futures import ThreadPoolExecutor

    e = _equipement(client, technicien)
    agents = [_agent(client, technicien, nom=f"Agent {i}")["id"] for i in range(6)]

    def tenter(agent_id: int) -> int:
        return client.post(f"{API}/equipements/{e['id']}/affecter", json={"agent_id": agent_id},
                           headers=technicien).status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        codes = list(pool.map(tenter, agents))
    assert codes.count(201) == 1 and codes.count(400) == 5
    from sqlalchemy import func, select

    from app.informatique.models import Affectation

    assert db_info.scalar(select(func.count()).select_from(Affectation)) == 1


def test_pret_et_retard(client, technicien, db_info):
    e = _equipement(client, technicien, prefixe="POR")
    a = _agent(client, technicien)
    r = client.post(f"{API}/equipements/{e['id']}/preter", json={"agent_id": a["id"], "date_retour_prevue": dans(-1)},
                    headers=technicien)
    assert r.status_code == 400
    r = client.post(f"{API}/equipements/{e['id']}/preter", json={"agent_id": a["id"], "date_retour_prevue": dans(48)},
                    headers=technicien)
    assert r.status_code == 201 and r.json()["type"] == "pret"
    assert _etat(client, technicien, e["id"]) == "en_pret"
    from app.bases import utcnow
    from app.informatique.models import Affectation

    pret = db_info.get(Affectation, r.json()["id"])
    pret.date_retour_prevue = utcnow() - timedelta(hours=2)
    db_info.commit()
    retards = client.get(f"{API}/affectations", params={"en_retard": True}, headers=technicien).json()
    assert retards["total"] == 1 and retards["items"][0]["en_retard"] is True
    assert client.get(f"{API}/stats/tableau-bord", headers=technicien).json()["prets_en_retard"] == 1
    client.post(f"{API}/equipements/{e['id']}/retour", json={}, headers=technicien)
    types = [m["type"] for m in client.get(f"{API}/equipements/{e['id']}/mouvements", headers=technicien).json()]
    assert types[0] == "fin_pret"


def test_reforme(client, technicien, admin_info):
    e = _equipement(client, technicien)
    a = _agent(client, technicien)
    client.post(f"{API}/equipements/{e['id']}/affecter", json={"agent_id": a["id"]}, headers=technicien)
    # Le technicien ne réforme pas ; l'administrateur doit d'abord enregistrer le retour
    assert client.post(f"{API}/equipements/{e['id']}/reformer", json={"motif": "Obsolète"},
                       headers=technicien).status_code == 403
    r = client.post(f"{API}/equipements/{e['id']}/reformer", json={"motif": "Obsolète"}, headers=admin_info)
    assert r.status_code == 400 and "en service" in r.json()["detail"]
    client.post(f"{API}/equipements/{e['id']}/retour", json={"type": "mise_en_reserve"}, headers=technicien)
    r = client.post(f"{API}/equipements/{e['id']}/reformer", json={"motif": "Obsolète"}, headers=admin_info)
    assert r.status_code == 200 and r.json()["etat"] == "reforme"
    # Plus d'affectation ni d'intervention possible ; suppression refusée (historique)
    assert client.post(f"{API}/equipements/{e['id']}/affecter", json={"agent_id": a["id"]},
                       headers=technicien).status_code == 400
    assert client.post(f"{API}/interventions", json={"equipement_id": e["id"], "description": "Test"},
                       headers=technicien).status_code == 400
    assert client.delete(f"{API}/equipements/{e['id']}", headers=admin_info).status_code == 400


def test_suppression_fiche_sans_historique(client, technicien, admin_info):
    e = _equipement(client, technicien)
    assert client.delete(f"{API}/equipements/{e['id']}", headers=technicien).status_code == 403
    assert client.delete(f"{API}/equipements/{e['id']}", headers=admin_info).status_code == 204
    assert client.get(f"{API}/equipements/{e['id']}", headers=technicien).status_code == 404


# ---------- Maintenance ----------
def test_intervention_immobilise_puis_restaure(client, technicien):
    e = _equipement(client, technicien)
    a = _agent(client, technicien)
    client.post(f"{API}/equipements/{e['id']}/affecter", json={"agent_id": a["id"]}, headers=technicien)
    r = client.post(f"{API}/interventions", json={"equipement_id": e["id"], "description": "Écran noir",
                                                   "priorite": "urgente"}, headers=technicien)
    assert r.status_code == 201, r.text
    i = r.json()
    assert i["numero"].startswith("INT-") and i["immobilise"] is True
    assert _etat(client, technicien, e["id"]) == "en_maintenance"
    # En maintenance : ni retour ni transfert
    assert client.post(f"{API}/equipements/{e['id']}/retour", json={}, headers=technicien).status_code == 400
    assert client.get(f"{API}/stats/tableau-bord", headers=technicien).json()["interventions_urgentes"] == 1
    r = client.put(f"{API}/interventions/{i['id']}", json={"statut": "en_cours", "diagnostic": "Alimentation"},
                   headers=technicien)
    assert r.json()["date_debut"] is not None and r.json()["technicien_nom"] == "Tina Technicienne"
    r = client.post(f"{API}/interventions/{i['id']}/cloturer",
                    json={"resultat": "repare", "actions": "Alimentation remplacée", "cout": 45000}, headers=technicien)
    assert r.status_code == 200 and r.json()["statut"] == "terminee" and r.json()["duree_heures"] is not None
    fiche = client.get(f"{API}/equipements/{e['id']}", headers=technicien).json()
    assert fiche["etat"] == "en_service" and fiche["agent_nom"] == "Aline Mba"
    assert client.post(f"{API}/interventions/{i['id']}/cloturer", json={"resultat": "repare"},
                       headers=technicien).status_code == 400


def test_deux_interventions_et_annulation(client, technicien):
    e = _equipement(client, technicien)
    i1 = client.post(f"{API}/interventions", json={"equipement_id": e["id"], "description": "Panne 1"},
                     headers=technicien).json()
    i2 = client.post(f"{API}/interventions", json={"equipement_id": e["id"], "description": "Panne 2"},
                     headers=technicien).json()
    assert i1["immobilise"] is True and i2["immobilise"] is False
    client.post(f"{API}/interventions/{i1['id']}/cloturer", json={"resultat": "repare"}, headers=technicien)
    # La seconde reste ouverte : l'équipement reste en maintenance
    assert _etat(client, technicien, e["id"]) == "en_maintenance"
    r = client.post(f"{API}/interventions/{i2['id']}/annuler", json={"motif": "Doublon"}, headers=technicien)
    assert r.json()["statut"] == "annulee"
    assert _etat(client, technicien, e["id"]) == "en_stock"


def test_intervention_irreparable_reforme(client, technicien):
    e = _equipement(client, technicien, prefixe="IMP")
    a = _agent(client, technicien)
    client.post(f"{API}/equipements/{e['id']}/affecter", json={"agent_id": a["id"]}, headers=technicien)
    i = client.post(f"{API}/interventions", json={"equipement_id": e["id"], "description": "Carte mère HS"},
                    headers=technicien).json()
    client.post(f"{API}/interventions/{i['id']}/cloturer", json={"resultat": "irreparable"}, headers=technicien)
    fiche = client.get(f"{API}/equipements/{e['id']}", headers=technicien).json()
    assert fiche["etat"] == "reforme" and fiche["agent_id"] is None
    assert client.get(f"{API}/affectations", params={"en_cours": True}, headers=technicien).json()["total"] == 0


# ---------- Logiciels ----------
def test_logiciels_licences(client, technicien):
    e1, e2 = _equipement(client, technicien), _equipement(client, technicien)
    expiration = (date.today() + timedelta(days=30)).isoformat()
    r = client.post(f"{API}/logiciels", json={"nom": "Office", "editeur": "Microsoft", "type_licence": "abonnement",
                                               "nb_licences": 1, "date_expiration": expiration}, headers=technicien)
    assert r.status_code == 201, r.text
    lg = r.json()
    assert lg["expire_bientot"] is True and lg["depassement"] is False
    for e in (e1, e2):
        assert client.post(f"{API}/logiciels/{lg['id']}/installations", json={"equipement_id": e["id"]},
                           headers=technicien).status_code == 201
    assert client.post(f"{API}/logiciels/{lg['id']}/installations", json={"equipement_id": e1["id"]},
                       headers=technicien).status_code == 400
    lg = client.get(f"{API}/logiciels/{lg['id']}", headers=technicien).json()
    assert lg["nb_installations"] == 2 and lg["depassement"] is True
    tb = client.get(f"{API}/stats/tableau-bord", headers=technicien).json()
    assert tb["licences_a_echeance"] == 1 and tb["licences_depassees"] == 1
    assert len(client.get(f"{API}/equipements/{e1['id']}/logiciels", headers=technicien).json()) == 1
    assert client.delete(f"{API}/logiciels/{lg['id']}/installations/{e2['id']}", headers=technicien).status_code == 204
    r = client.post(f"{API}/logiciels", json={"nom": "X", "date_acquisition": "2026-01-10",
                                               "date_expiration": "2025-01-01"}, headers=technicien)
    assert r.status_code == 400


# ---------- Inventaire ----------
def test_inventaire(client, technicien):
    present = _equipement(client, technicien, emplacement="Salle A")
    deplace = _equipement(client, technicien, emplacement="Salle A")
    manquant = _equipement(client, technicien, emplacement="Salle B")
    prete = _equipement(client, technicien, prefixe="POR")
    a = _agent(client, technicien)
    client.post(f"{API}/equipements/{prete['id']}/preter", json={"agent_id": a["id"], "date_retour_prevue": dans(24)},
                headers=technicien)
    inv = client.post(f"{API}/inventaires", json={}, headers=technicien).json()
    assert inv["nb_attendus"] == 3
    assert client.post(f"{API}/inventaires", json={}, headers=technicien).status_code == 400
    ref = inv["reference"]
    r = client.post(f"{API}/inventaires/{ref}/scan", json={"code": present["code_barre"]}, headers=technicien).json()
    assert r["doublon"] is False and r["pointage"]["emplacement_different"] is False
    r = client.post(f"{API}/inventaires/{ref}/scan", json={"code": present["code_barre"]}, headers=technicien).json()
    assert r["doublon"] is True and r["pointage"]["nb_scans"] == 2
    r = client.post(f"{API}/inventaires/{ref}/scan", json={"code": deplace["identifiant"],
                                                            "emplacement_constate": "Salle C"}, headers=technicien).json()
    assert r["pointage"]["emplacement_different"] is True
    assert client.post(f"{API}/inventaires/{ref}/scan", json={"code": "INCONNU"}, headers=technicien).status_code == 404
    detail = client.get(f"{API}/inventaires/{ref}", headers=technicien).json()
    assert [m["identifiant"] for m in detail["manquants"]] == [manquant["identifiant"]]
    r = client.post(f"{API}/inventaires/{ref}/cloturer", json={"mettre_a_jour_emplacements": True}, headers=technicien)
    assert r.status_code == 200
    fin = r.json()
    assert (fin["nb_presents"], fin["nb_manquants"], fin["nb_emplacements_differents"], fin["nb_doublons"]) == (2, 1, 1, 1)
    assert client.get(f"{API}/equipements/{deplace['id']}", headers=technicien).json()["emplacement"] == "Salle C"
    assert client.post(f"{API}/inventaires/{ref}/scan", json={"code": manquant["identifiant"]},
                       headers=technicien).status_code == 400


# ---------- Pièces jointes ----------
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def _docx() -> bytes:
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", "<w:document/>")
    return tampon.getvalue()


def test_pieces_jointes(client, technicien, racine):
    e = _equipement(client, technicien)
    url = f"{API}/equipements/{e['id']}/pieces-jointes"
    r = client.post(url, params={"nom": "Facture Dell.pdf"}, content=PDF, headers=technicien)
    assert r.status_code == 201, r.text
    pj = r.json()
    assert pj["type_mime"] == "application/pdf" and pj["nom_original"] == "Facture Dell.pdf"
    assert client.post(url, params={"nom": "contrat.docx"}, content=_docx(), headers=technicien).status_code == 201
    # Exécutable déguisé en PDF : refusé
    assert client.post(url, params={"nom": "virus.pdf"}, content=b"MZ\x90\x00\x03" + b"\x00" * 50,
                       headers=technicien).status_code == 400
    assert client.post(url, content=b"", headers=technicien).status_code == 400
    assert client.post(url, content=b"x" * (10 * 1024 * 1024 + 1), headers=technicien).status_code == 413
    # Nom d'origine piégé : seul le nom affiché est conservé, le fichier stocké est un uuid
    r = client.post(url, params={"nom": "..\\..\\evil.txt"}, content=b"texte", headers=technicien)
    assert r.status_code == 201 and "\\" not in r.json()["nom_original"] and "/" not in r.json()["nom_original"]
    fichiers = list((racine / "files" / "informatique" / "pieces_jointes" / str(e["id"])).iterdir())
    assert len(fichiers) == 3 and all(len(f.stem) == 32 for f in fichiers)
    r = client.get(f"{API}/pieces-jointes/{pj['id']}", headers=technicien)
    assert r.status_code == 200 and r.content == PDF and r.headers["x-content-type-options"] == "nosniff"
    assert len(client.get(url, headers=technicien).json()) == 3
    i = client.post(f"{API}/interventions", json={"equipement_id": e["id"], "description": "Panne"},
                    headers=technicien).json()
    r = client.post(f"{API}/interventions/{i['id']}/pieces-jointes", params={"nom": "rapport.pdf"}, content=PDF,
                    headers=technicien)
    assert r.status_code == 201
    assert client.delete(f"{API}/pieces-jointes/{pj['id']}", headers=technicien).status_code == 204
    assert client.get(f"{API}/pieces-jointes/{pj['id']}", headers=technicien).status_code == 404


def test_pieces_jointes_dans_la_sauvegarde(client, technicien, admin):
    e = _equipement(client, technicien)
    client.post(f"{API}/equipements/{e['id']}/pieces-jointes", params={"nom": "f.pdf"}, content=PDF,
                headers=technicien)
    s = client.post("/api/admin/sauvegardes", headers=admin).json()
    assert s["compteurs"]["equipements"] == 1
    contenu = client.get(f"/api/admin/sauvegardes/{s['nom']}", headers=admin).content
    with zipfile.ZipFile(io.BytesIO(contenu)) as z:
        assert any(n.startswith(f"files/informatique/pieces_jointes/{e['id']}/") for n in z.namelist())


# ---------- Tableau de bord, rapports, exports, journal ----------
def test_tableau_bord_et_rapport(client, technicien, admin):
    vieux = (date.today() - timedelta(days=365 * 6)).isoformat()
    _equipement(client, technicien, date_acquisition=vieux, service="Direction")
    garantie = (date.today() + timedelta(days=20)).isoformat()
    e = _equipement(client, technicien, fin_garantie=garantie)
    client.post(f"{API}/interventions", json={"equipement_id": e["id"], "description": "Lent"}, headers=technicien)
    tb = client.get(f"{API}/stats/tableau-bord", headers=technicien).json()
    assert tb["total"] == 2 and tb["par_etat"]["en_maintenance"] == 1 and tb["interventions_ouvertes"] == 1
    assert len(tb["a_renouveler"]) == 1 and len(tb["garanties_a_echeance"]) == 1
    # Seuil de renouvellement paramétrable (Super Admin)
    client.put("/api/admin/parametres", json={"seuil_renouvellement_ans": 10}, headers=admin)
    assert client.get(f"{API}/stats/tableau-bord", headers=technicien).json()["a_renouveler"] == []
    rap = client.get(f"{API}/stats/rapport", headers=technicien).json()
    assert rap["nb_interventions"] == 1 and rap["pannes_par_type"][0]["cle"] == "panne"
    assert client.get(f"{API}/stats/rapport", params={"date_debut": "2026-02-01", "date_fin": "2026-01-01"},
                      headers=technicien).status_code == 400


def test_exports_excel(client, technicien):
    _equipement(client, technicien, valeur_achat=750000)
    for nom, onglet in (("equipements", "Parc"), ("affectations", "Affectations"),
                        ("interventions", "Interventions"), ("logiciels", "Logiciels")):
        r = client.get(f"{API}/exports/{nom}.xlsx", headers=technicien)
        assert r.status_code == 200, nom
        wb = load_workbook(io.BytesIO(r.content))
        assert onglet in wb.sheetnames
    ws = load_workbook(io.BytesIO(client.get(f"{API}/exports/equipements.xlsx", headers=technicien).content))["Parc"]
    assert ws.cell(row=5, column=1).value == "GTV-IT-PC-001"


def test_journal_informatique(client, technicien, admin_info, db_info):
    e = _equipement(client, technicien)
    client.put(f"{API}/equipements/{e['id']}", json={"emplacement": "Salle serveur"}, headers=technicien)
    assert client.get(f"{API}/journal", headers=technicien).status_code == 403
    page = client.get(f"{API}/journal", params={"action": "EQUIPEMENT_MODIFIE"}, headers=admin_info).json()
    assert page["total"] == 1 and page["items"][0]["utilisateur_nom"] == "Tina Technicienne"
    codes = {a["code"] for a in client.get(f"{API}/journal/actions", headers=admin_info).json()}
    assert {"AFFECTATION", "REFORME", "INTERVENTION_CLOTUREE"} <= codes


# ---------- Droits et séparation des secteurs ----------
@pytest.mark.parametrize("profil, lecture, ecriture", [
    ("consultation_info", 200, 403),
    ("magasinier", 403, 403),
    ("chef", 403, 403),
    ("admin_magasin", 403, 403),
    ("technicien", 200, 201),
    ("admin_informatique", 200, 201),
])
def test_droits_par_role(client, admin, profil, lecture, ecriture):
    h = entete_profil(client, profil)
    assert client.get(f"{API}/equipements", headers=h).status_code == lecture
    types = _types(client, admin)
    r = client.post(f"{API}/equipements", json={"type_id": types["PC"]}, headers=h)
    assert r.status_code == ecriture


def test_technicien_sans_acces_magasin(client, technicien):
    assert client.get("/api/magasin/materiels", headers=technicien).status_code == 403
    assert client.get("/api/admin/comptes", headers=technicien).status_code == 403
