"""Contrôles du démarrage (avant l'ouverture de la fenêtre) et restauration de secours."""
from __future__ import annotations

import sys
from pathlib import Path

from app.admin.services import sauvegardes as svc
from app.bases.registre import MAGASIN, fermer_tout
from app.main import diagnostic_demarrage
from tests.conftest import ADMIN_EMAIL, ADMIN_MDP, creer_materiel, login

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop  # noqa: E402


def test_premier_lancement_sans_probleme(racine):
    assert diagnostic_demarrage() == []
    assert MAGASIN.chemin.is_file()


def test_fichier_absent_signale_sans_recreation(client, racine):
    fermer_tout()
    MAGASIN.chemin.unlink()
    for suffixe in ("-wal", "-shm"):
        Path(f"{MAGASIN.chemin}{suffixe}").unlink(missing_ok=True)
    problemes = diagnostic_demarrage()
    assert len(problemes) == 1 and "Magasin" in problemes[0] and "absent" in problemes[0]
    assert not MAGASIN.chemin.exists()  # rien n'est recréé à la place des données perdues


def test_base_endommagee(client, racine):
    fermer_tout()
    MAGASIN.chemin.write_bytes(b"pas une base SQLite" * 100)
    for suffixe in ("-wal", "-shm"):
        Path(f"{MAGASIN.chemin}{suffixe}").unlink(missing_ok=True)
    problemes = diagnostic_demarrage()
    assert problemes and "endommagé" in problemes[0]


def test_restauration_de_secours(client, admin, racine):
    creer_materiel(client, admin, reference="GTV-CAM-777")
    archive = svc.dossier_sauvegardes() / svc.creer("manuelle").nom
    fermer_tout()
    abime = b"base abimee" * 50
    MAGASIN.chemin.write_bytes(abime)
    for suffixe in ("-wal", "-shm"):
        Path(f"{MAGASIN.chemin}{suffixe}").unlink(missing_ok=True)
    assert diagnostic_demarrage()

    resultat = svc.restaurer_secours(archive)
    assert "Relancez" in resultat.message
    # Les données abîmées sont gardées telles quelles, rien n'est effacé
    copie = svc.dossier_sauvegardes() / resultat.sauvegarde_de_securite
    assert (copie / "data" / "magasin" / MAGASIN.chemin.name).read_bytes() == abime
    assert diagnostic_demarrage() == []
    h = login(client, ADMIN_EMAIL, ADMIN_MDP)
    refs = [m["reference"] for m in client.get("/api/magasin/materiels", headers=h).json()["items"]]
    assert "GTV-CAM-777" in refs
    actions = [j["action"] for j in client.get("/api/admin/journaux", headers=h).json()["items"]]
    assert "RESTAURATION_SECOURS" in actions


def test_page_erreur_echappe_le_texte(racine):
    page = desktop.page_erreur(["Magasin : <script>alert(1)</script>"], racine)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page
    assert "Restaurer une sauvegarde" in page and "Ouvrir le dossier des données" in page
    assert "http://" not in page and "https://" not in page  # page autonome, hors ligne


def test_identite_distincte_de_l_ancienne_application():
    assert desktop.MUTEX_NAME == "Local\\GTVGestion_InstanceUnique"
    assert desktop.APP_TITLE != "GTV Gestion"  # titre de la fenêtre de l'application Electron existante
