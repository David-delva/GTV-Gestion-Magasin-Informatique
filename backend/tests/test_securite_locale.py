"""Protections du serveur local : en-tête Host (DNS rebinding), chemins UNC du frontend, port réservé."""
from __future__ import annotations

import socket
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import _monter_frontend, chemin_statique_sur

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop  # noqa: E402


# ---------------------------------------------------------------- en-tête Host
@pytest.mark.parametrize("hote", ["127.0.0.1", "127.0.0.1:51234", "localhost", "localhost:5173"])
def test_hote_local_accepte(client_brut, hote):
    r = client_brut.get("/api/health", headers={"Host": hote})
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("hote", ["attaquant.example", "attaquant.example:51234", "127.0.0.1.attaquant.example"])
def test_hote_etranger_refuse(client_brut, hote):
    """Une page qui fait pointer son domaine vers 127.0.0.1 (DNS rebinding) envoie son propre nom d'hôte."""
    r = client_brut.get("/api/health", headers={"Host": hote})
    assert r.status_code == 400
    r = client_brut.post("/api/auth/installation", headers={"Host": hote},
                         json={"nom_complet": "X", "email": "x@x.fr", "password": "Motdepasse1"})
    assert r.status_code == 400


# ---------------------------------------------------------------- chemins du frontend
@pytest.mark.parametrize("chemin", ["index.html", "assets/app.js", "logo.png", "sous/dossier/f.svg"])
def test_chemin_statique_valide(chemin):
    assert chemin_statique_sur(chemin)


@pytest.mark.parametrize("chemin", [
    "", "\\\\attaquant\\partage\\x", "//attaquant/partage/x", "/etc/passwd", "C:/Windows/win.ini",
    "C:fichier", "../secret", "assets/../../secret", "a\\b", "f\x00.js",
])
def test_chemin_statique_refuse(chemin):
    assert not chemin_statique_sur(chemin)


def test_spa_ne_resout_jamais_un_chemin_unc(tmp_path, monkeypatch):
    """Le chemin UNC est refusé avant Path.resolve() : Windows n'ouvre aucune connexion SMB."""
    (tmp_path / "index.html").write_text("<html>accueil</html>", encoding="utf-8")
    (tmp_path / "logo.txt").write_text("logo", encoding="utf-8")
    app = FastAPI()
    _monter_frontend(app, tmp_path)

    resolus: list[str] = []
    resolve_origine = Path.resolve

    def espion(self, *args, **kwargs):
        resolus.append(str(self))
        return resolve_origine(self, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", espion)
    with TestClient(app) as c:
        for url in ("/%5C%5Cattaquant%5Cpartage%5Cx", "/%2F%2Fattaquant%2Fpartage%2Fx", "/C:%5CWindows%5Cwin.ini"):
            r = c.get(url)
            assert r.status_code == 200 and "accueil" in r.text
        assert c.get("/logo.txt").text == "logo"
    assert not any("attaquant" in p or "Windows" in p for p in resolus), resolus


# ---------------------------------------------------------------- port réservé
def test_socket_local_reste_reserve():
    """Le port choisi reste tenu par le socket : un autre processus ne peut pas le prendre avant uvicorn."""
    sock = desktop.ouvrir_socket_local()
    try:
        hote, port = sock.getsockname()
        assert hote == "127.0.0.1" and port > 0
        intrus = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if hasattr(socket, "SO_REUSEADDR"):
                intrus.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            with pytest.raises(OSError):
                intrus.bind(("127.0.0.1", port))
        finally:
            intrus.close()
    finally:
        sock.close()
