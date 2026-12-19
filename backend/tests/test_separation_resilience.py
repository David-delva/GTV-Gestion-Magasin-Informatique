"""Séparation des 3 bases et résistance à un arrêt brutal."""
from __future__ import annotations

import hashlib
import os
import sqlite3
import subprocess
import sys
import textwrap
from pathlib import Path

from tests.conftest import creer_materiel, dans

BACKEND = Path(__file__).resolve().parents[1]


def _empreinte_base(racine: Path, nom: str) -> str:
    h = hashlib.sha256()
    for suffixe in ("", "-wal"):
        fichier = racine / "data" / nom / f"gtv_{nom}.db{suffixe}"
        if fichier.exists():
            h.update(fichier.read_bytes())
    return h.hexdigest()


def test_operations_magasin_ne_touchent_pas_l_informatique(client, admin, emprunteur, racine):
    avant = _empreinte_base(racine, "informatique")
    m = creer_materiel(client, admin, reference="SEP-1")
    r = client.post("/api/magasin/mouvements/sortie", json={
        "materiel_id": m["id"], "emprunteur_id": emprunteur.id, "motif": "Test", "date_retour_prevue": dans(4)},
        headers=admin)
    assert r.status_code == 201
    client.post(f"/api/magasin/mouvements/{r.json()['id']}/retour", json={"etat_retour": "bon"}, headers=admin)
    assert _empreinte_base(racine, "informatique") == avant


def test_operations_informatique_ne_touchent_pas_le_magasin(client, technicien, racine):
    avant = _empreinte_base(racine, "magasin")
    types = {t["prefixe"]: t["id"] for t in client.get("/api/informatique/types", headers=technicien).json()}
    e = client.post("/api/informatique/equipements", json={"type_id": types["PC"]}, headers=technicien).json()
    agent = client.post("/api/informatique/agents", json={"nom_complet": "A"}, headers=technicien).json()
    client.post(f"/api/informatique/equipements/{e['id']}/affecter", json={"agent_id": agent["id"]}, headers=technicien)
    client.post("/api/informatique/interventions", json={"equipement_id": e["id"], "description": "Test"},
                headers=technicien)
    assert _empreinte_base(racine, "magasin") == avant


def test_aucune_table_partagee(client):
    from app.bases.registre import TOUTES

    tables = {base.nom: set(base.metadata.tables) for base in TOUTES}
    assert "comptes" in tables["auth"] and "comptes" not in tables["magasin"] | tables["informatique"]
    assert "materiels" in tables["magasin"] and "materiels" not in tables["informatique"]
    assert "equipements" in tables["informatique"] and "equipements" not in tables["magasin"]
    # Aucune clé étrangère ne sort de sa base
    for base in TOUTES:
        for table in base.metadata.tables.values():
            for fk in table.foreign_keys:
                assert fk.column.table.name in tables[base.nom], (base.nom, table.name, fk.target_fullname)


SCRIPT = textwrap.dedent("""
    import sys, time
    from app.bases.registre import MAGASIN, initialiser_tout
    from app.magasin.models import Materiel

    initialiser_tout()
    with MAGASIN.session() as db:
        db.add(Materiel(reference="VALIDE", designation="Avant la coupure"))
        db.commit()
        for i in range(200):
            db.add(Materiel(reference=f"PARTIEL-{i}", designation="Jamais validé"))
        db.flush()
        print("PRET", flush=True)
        time.sleep(60)
""")


def test_arret_brutal_pendant_une_transaction(client, racine):
    """Un processus tué en pleine transaction ne laisse aucune écriture partielle ni base endommagée."""
    from app.bases.registre import fermer_tout

    fermer_tout()
    env = {**os.environ, "GTVGESTION_DATA_DIR": str(racine), "GTVGESTION_AUTO_SAUVEGARDE": "0",
           "GTVGESTION_PROTEGER_DOSSIER": "0", "PYTHONPATH": str(BACKEND)}
    processus = subprocess.Popen([sys.executable, "-c", SCRIPT], cwd=BACKEND, env=env, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True)
    try:
        ligne = processus.stdout.readline() if processus.stdout else ""
        assert ligne.strip() == "PRET", processus.stderr.read() if processus.stderr else ""
    finally:
        processus.kill()  # TerminateProcess sous Windows : aucun nettoyage
        processus.wait(timeout=30)
    cnx = sqlite3.connect(racine / "data" / "magasin" / "gtv_magasin.db")
    try:
        assert cnx.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        refs = [r[0] for r in cnx.execute("SELECT reference FROM materiels")]
    finally:
        cnx.close()
    assert refs == ["VALIDE"]
