"""Permissions Windows du dossier de données et ouverture robuste du journal.

Régression : l'ancienne commande « icacls racine /inheritance:r /grant:r …(OI)(CI)F /T » laissait
les FICHIERS avec une DACL vide (les drapeaux d'héritage ne valent rien sur un fichier) ; au
lancement suivant, l'exe plantait sur PermissionError en ouvrant logs\\gtvgestion.log.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from app import config

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop  # noqa: E402

windows = pytest.mark.skipif(os.name != "nt", reason="icacls : Windows uniquement")


@pytest.fixture()
def protection(racine: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("GTVGESTION_PROTEGER_DOSSIER", "1")
    config.reset_config_caches()
    return config.get_data_dir()


@windows
def test_commandes_icacls_sans_casser_les_fichiers(protection: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    appels: list[list[str]] = []

    def faux_run(commande, **_kw):
        appels.append(commande)
        return subprocess.CompletedProcess(commande, 0, "", "")

    monkeypatch.setattr(config.subprocess, "run", faux_run)
    assert config.proteger_dossier_donnees() is True
    takeown_cmd, reset_racine_cmd, racine_cmd, contenu_cmd = appels
    assert takeown_cmd[0].endswith("takeown.exe") and takeown_cmd[2] == str(protection)
    assert reset_racine_cmd[1] == str(protection) and "/reset" in reset_racine_cmd
    assert "/inheritance:r" in racine_cmd and "/T" not in racine_cmd
    assert contenu_cmd[1] == str(protection / "*") and "/reset" in contenu_cmd and "/T" in contenu_cmd
    marqueur = config.dossier_config() / ".permissions"
    assert marqueur.read_text(encoding="utf-8") == f"{config.VERSION_PERMISSIONS}|{protection}"
    # Idempotent : plus aucun appel au lancement suivant.
    assert config.proteger_dossier_donnees() is False
    assert len(appels) == 4


@windows
def test_ancien_marqueur_relance_la_reparation(protection: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (config.dossier_config() / ".permissions").write_text(str(protection), encoding="utf-8")
    appels: list[list[str]] = []
    monkeypatch.setattr(
        config.subprocess, "run",
        lambda c, **_kw: appels.append(c) or subprocess.CompletedProcess(c, 0, "", ""),
    )
    assert config.proteger_dossier_donnees() is True
    assert len(appels) == 4


@windows
def test_echec_icacls_sans_marqueur(protection: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        config.subprocess, "run", lambda c, **_kw: subprocess.CompletedProcess(c, 5, "", "refus"),
    )
    assert config.proteger_dossier_donnees() is False
    assert not (config.dossier_config() / ".permissions").exists()


@windows
def test_icacls_reel_fichier_ouvert_reste_accessible(protection: Path) -> None:
    journal = config.get_log_path()
    with open(journal, "a", encoding="utf-8") as flux:  # ouvert comme au démarrage de l'exe
        flux.write("avant\n")
        assert config.proteger_dossier_donnees() is True
    with open(journal, "a", encoding="utf-8") as flux:
        flux.write("après\n")
    assert journal.read_text(encoding="utf-8") == "avant\naprès\n"


def test_journal_reparation_puis_reouverture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    chemin = tmp_path / "gtvgestion.log"
    essais: list[Path] = []
    vrai = desktop.JournalTournant

    def faux(p, **kw):
        essais.append(Path(p))
        if len(essais) == 1:
            raise PermissionError(13, "Permission denied", str(p))
        return vrai(p, **kw)

    monkeypatch.setattr(desktop, "JournalTournant", faux)
    monkeypatch.setattr(desktop, "_reparer_droits", lambda p: None)
    gestionnaire, utilise = desktop.ouvrir_journal(chemin)
    assert gestionnaire is not None and utilise == chemin
    gestionnaire.close()


def test_journal_repli_puis_aucun(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    chemin = tmp_path / "gtvgestion.log"
    vrai = desktop.JournalTournant
    monkeypatch.setattr(desktop, "_reparer_droits", lambda p: None)

    def refuse_principal(p, **kw):
        if Path(p) == chemin:
            raise PermissionError(13, "Permission denied", str(p))
        return vrai(p, **kw)

    monkeypatch.setattr(desktop, "JournalTournant", refuse_principal)
    gestionnaire, utilise = desktop.ouvrir_journal(chemin)
    assert gestionnaire is not None and utilise.name == f"gtvgestion-{os.getpid()}.log"
    gestionnaire.close()

    def refuse_tout(p, **_kw):
        raise PermissionError(13, "Permission denied", str(p))

    monkeypatch.setattr(desktop, "JournalTournant", refuse_tout)
    assert desktop.ouvrir_journal(chemin)[0] is None
