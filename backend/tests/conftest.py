"""Fixtures : 3 bases dans un dossier temporaire par test, client HTTP, comptes par rôle.

Garde-fou hors ligne : toute connexion réseau vers une adresse autre que la boucle locale fait
échouer le test. L'application ne doit dépendre d'aucun service externe.
"""
from __future__ import annotations

import socket
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import reset_config_caches

ADMIN_EMAIL = "admin@gtv.ga"
ADMIN_MDP = "Admin@2026"
MDP = "Secret@2026"

# Profils de test : rôles hérités de GTV Stock, rôles Informatique et RH.
PROFILS: dict[str, dict[str, Any]] = {
    "admin": {"super_admin": True, "roles": {}},
    "admin_magasin": {"roles": {"magasin": "admin_magasin"}},
    "magasinier": {"roles": {"magasin": "magasinier"}},
    "chef": {"roles": {"magasin": "chef_magasin"}},
    "consultation": {"roles": {"magasin": "consultation"}},
    "admin_informatique": {"roles": {"informatique": "admin_informatique"}},
    "technicien": {"roles": {"informatique": "technicien"}},
    "consultation_info": {"roles": {"informatique": "consultation"}},
    "admin_rh": {"roles": {"rh": "admin_rh"}},
    "gestionnaire_rh": {"roles": {"rh": "gestionnaire_rh"}},
    "chef_service": {"roles": {"rh": "chef_service"}},
    "aucun": {"roles": {}},
}

_connect_origine = socket.socket.connect
_LOCAL = ("127.0.0.1", "::1", "localhost")


def _connect_local_seulement(self: socket.socket, adresse: Any) -> Any:
    hote = adresse[0] if isinstance(adresse, tuple) else adresse
    if self.family in (socket.AF_INET, socket.AF_INET6) and hote not in _LOCAL:
        raise AssertionError(f"Connexion réseau interdite pendant les tests (hors ligne) : {adresse!r}")
    return _connect_origine(self, adresse)


@pytest.fixture(autouse=True)
def hors_ligne(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket.socket, "connect", _connect_local_seulement)


@pytest.fixture()
def racine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Racine de données isolée (data, files, backups, logs, config)."""
    from app.bases.registre import fermer_tout

    dossier = tmp_path / "racine"
    monkeypatch.setenv("GTVGESTION_DATA_DIR", str(dossier))
    monkeypatch.setenv("GTVGESTION_BCRYPT_ROUNDS", "4")
    monkeypatch.setenv("GTVGESTION_AUTO_SAUVEGARDE", "0")
    monkeypatch.setenv("GTVGESTION_PROTEGER_DOSSIER", "0")
    monkeypatch.setenv("GTVGESTION_GTVSTOCK_DIR", str(tmp_path / "GTVStock"))
    reset_config_caches()
    fermer_tout()
    yield dossier
    fermer_tout()
    reset_config_caches()


@pytest.fixture()
def client_brut(racine: Path) -> Iterator[TestClient]:
    """Client sur une installation vierge : aucun Super Admin."""
    from app.main import create_app

    with TestClient(create_app(), base_url="http://127.0.0.1") as c:
        yield c


@pytest.fixture()
def code_recuperation(client_brut: TestClient) -> str:
    r = client_brut.post(
        "/api/auth/installation",
        json={"nom_complet": "Administrateur", "email": ADMIN_EMAIL, "password": ADMIN_MDP},
    )
    assert r.status_code == 201, r.text
    return str(r.json()["code_recuperation"])


@pytest.fixture()
def client(client_brut: TestClient, code_recuperation: str) -> TestClient:
    """Client sur une installation faite par l'assistant (Super Admin admin@gtv.ga)."""
    return client_brut


@pytest.fixture()
def db(client_brut: TestClient) -> Iterator[Session]:
    """Session sur la base Magasin."""
    from app.bases.registre import MAGASIN

    with MAGASIN.session() as session:
        yield session


@pytest.fixture()
def db_auth(client_brut: TestClient) -> Iterator[Session]:
    from app.bases.registre import AUTH

    with AUTH.session() as session:
        yield session


@pytest.fixture()
def db_info(client_brut: TestClient) -> Iterator[Session]:
    from app.bases.registre import INFORMATIQUE

    with INFORMATIQUE.session() as session:
        yield session


def creer_compte_direct(email: str, profil: str, mdp: str = MDP, **kw: Any) -> int:
    """Crée un compte en base Auth, sans changement de mot de passe imposé. Renvoie son id."""
    from app.auth.models import Compte, RoleCompte
    from app.bases.registre import AUTH
    from app.core.security import hash_password

    p = PROFILS[profil]
    roles: dict[str, str] = kw.pop("roles", p["roles"])
    with AUTH.session() as session:
        c = Compte(
            email=email,
            nom_complet=str(kw.pop("nom_complet", f"Compte {profil}")),
            service="Test",
            password_hash=hash_password(mdp),
            super_admin=bool(p.get("super_admin", False)),
            actif=bool(kw.pop("actif", True)),
            doit_changer_mdp=bool(kw.pop("doit_changer_mdp", False)),
        )
        for secteur, role in roles.items():
            c.roles.append(RoleCompte(secteur=secteur, role=role))
        session.add(c)
        session.commit()
        return int(c.id)


def login(client: TestClient, email: str, mdp: str) -> dict[str, str]:
    r = client.post("/api/auth/login", json={"email": email, "password": mdp})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def entete_profil(client: TestClient, profil: str) -> dict[str, str]:
    email = f"{profil}@test.ga"
    creer_compte_direct(email, profil)
    return login(client, email, MDP)


@pytest.fixture()
def admin(client: TestClient) -> dict[str, str]:
    return login(client, ADMIN_EMAIL, ADMIN_MDP)


@pytest.fixture()
def magasinier(client: TestClient) -> dict[str, str]:
    creer_compte_direct("mag@test.ga", "magasinier", nom_complet="Paul Magasin")
    return login(client, "mag@test.ga", MDP)


@pytest.fixture()
def chef(client: TestClient) -> dict[str, str]:
    creer_compte_direct("chef@test.ga", "chef")
    return login(client, "chef@test.ga", MDP)


@pytest.fixture()
def admin_magasin(client: TestClient) -> dict[str, str]:
    creer_compte_direct("adm.mag@test.ga", "admin_magasin", nom_complet="Alice Admin Magasin")
    return login(client, "adm.mag@test.ga", MDP)


@pytest.fixture()
def technicien(client: TestClient) -> dict[str, str]:
    creer_compte_direct("tech@test.ga", "technicien", nom_complet="Tina Technicienne")
    return login(client, "tech@test.ga", MDP)


@pytest.fixture()
def admin_info(client: TestClient) -> dict[str, str]:
    creer_compte_direct("adm.info@test.ga", "admin_informatique", nom_complet="Igor Admin Info")
    return login(client, "adm.info@test.ga", MDP)


@pytest.fixture()
def emprunteur(db: Session) -> Any:
    from app.magasin.models import Emprunteur

    e = Emprunteur(nom_complet="Marie Emprunteuse", service="Rédaction")
    db.add(e)
    db.commit()
    db.refresh(e)
    return e


@pytest.fixture()
def creer_compte(client: TestClient) -> Any:
    def _f(email: str, profil: str, mdp: str = MDP, **kw: Any) -> int:
        return creer_compte_direct(email, profil, mdp, **kw)

    return _f


def dans(heures: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=heures)).isoformat()


def creer_materiel(client: TestClient, headers: dict[str, str], **kw: Any) -> dict[str, Any]:
    corps = {"reference": "REF-1", "designation": "Caméra test", **kw}
    r = client.post("/api/magasin/materiels", json=corps, headers=headers)
    assert r.status_code == 201, r.text
    return dict(r.json())
