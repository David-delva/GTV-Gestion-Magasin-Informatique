"""Configuration : emplacement des données locales, ressources embarquées, réglages techniques.

Arborescence des données (racine configurable) :
    <racine>\\data\\auth\\gtv_auth.db
    <racine>\\data\\magasin\\gtv_magasin.db
    <racine>\\data\\informatique\\gtv_informatique.db
    <racine>\\data\\rh\\gtv_rh.db
    <racine>\\files\\magasin\\photos\\<id>\\
    <racine>\\files\\informatique\\pieces_jointes\\<id>\\
    <racine>\\files\\rh\\documents\\<id>\\
    <racine>\\backups\\   <racine>\\logs\\   <racine>\\config\\
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

APP_NAME = "GTV Gestion"
APP_DIR_NAME = "GTVGestion"
FICHIER_EMPLACEMENT = "emplacement.json"
BASES = ("auth", "magasin", "informatique", "rh")

# Racine du projet en développement (…/gtv_gestion)
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

logger = logging.getLogger("gtvgestion")


class Settings(BaseSettings):
    """Réglages techniques surchargeables par variables d'environnement préfixées GTVGESTION_.

    Les réglages fonctionnels (inactivité, verrouillage, sauvegardes…) sont dans la base Auth
    (table parametres) et se modifient depuis l'écran Paramètres du Super Admin.
    """

    model_config = SettingsConfigDict(env_prefix="GTVGESTION_", extra="ignore")

    data_dir: Path | None = None
    session_duree_max_minutes: int = 8 * 60
    bcrypt_rounds: int = 12
    timezone: str = "Africa/Libreville"
    dev: bool = False
    # Sauvegarde automatique (désactivée dans les tests)
    auto_sauvegarde: bool = True
    # Permissions Windows restreintes sur la racine des données (exe uniquement par défaut)
    proteger_dossier: bool | None = None
    # Dossier de données de GTV Stock 1.1.0 à importer (défaut : %APPDATA%\GTVStock)
    gtvstock_dir: Path | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()


def is_frozen() -> bool:
    """Vrai si l'application tourne depuis l'exécutable PyInstaller."""
    return bool(getattr(sys, "frozen", False))


def resource_dir() -> Path:
    """Ressources embarquées (lecture seule) : sys._MEIPASS dans l'exe, racine du projet sinon."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return PROJECT_ROOT


def resource_path(*parts: str) -> Path:
    return resource_dir().joinpath(*parts)


def frontend_dist_dir() -> Path:
    return resource_path("frontend", "dist")


def racine_par_defaut() -> Path:
    """%LOCALAPPDATA%\\GTVGestion pour l'exe, ./data en développement."""
    if is_frozen():
        local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local) / APP_DIR_NAME
    return PROJECT_ROOT / "data"


@lru_cache
def _racine() -> Path:
    settings = get_settings()
    if settings.data_dir is not None:
        return Path(settings.data_dir)
    defaut = racine_par_defaut()
    # Emplacement déplacé par l'administrateur : <racine par défaut>\config\emplacement.json
    pointeur = defaut / "config" / FICHIER_EMPLACEMENT
    if pointeur.is_file():
        try:
            cible = json.loads(pointeur.read_text(encoding="utf-8")).get("racine")
            if isinstance(cible, str) and cible.strip():
                return Path(cible.strip())
        except (OSError, ValueError):
            logger.warning("Fichier %s illisible : emplacement par défaut utilisé.", pointeur)
    return defaut


def get_data_dir() -> Path:
    """Racine des données locales, créée si absente. Jamais à côté de l'exe ni dans sys._MEIPASS."""
    racine = _racine()
    racine.mkdir(parents=True, exist_ok=True)
    return racine


def _dossier(*parts: str) -> Path:
    chemin = get_data_dir().joinpath(*parts)
    chemin.mkdir(parents=True, exist_ok=True)
    return chemin


def dossier_bases() -> Path:
    return _dossier("data")


def chemin_base(nom: str) -> Path:
    """Fichier SQLite d'une base : auth, magasin, informatique ou rh."""
    return _dossier("data", nom) / f"gtv_{nom}.db"


def dossier_fichiers() -> Path:
    return _dossier("files")


def dossier_photos_magasin() -> Path:
    return _dossier("files", "magasin", "photos")


def dossier_pieces_jointes() -> Path:
    return _dossier("files", "informatique", "pieces_jointes")


def dossier_photos_emprunteurs() -> Path:
    return _dossier("files", "magasin", "emprunteurs")


def dossier_photos_agents_info() -> Path:
    return _dossier("files", "informatique", "agents")


def dossier_documents_rh() -> Path:
    return _dossier("files", "rh", "documents")


def dossier_photos_rh() -> Path:
    return _dossier("files", "rh", "photos")


def dossier_portraits_rh() -> Path:
    return _dossier("files", "rh", "portraits")


def dossier_sauvegardes() -> Path:
    return _dossier("backups")


def dossier_logs() -> Path:
    return _dossier("logs")


def dossier_config() -> Path:
    return _dossier("config")


def get_log_path() -> Path:
    return dossier_logs() / "gtvgestion.log"


def creer_arborescence() -> None:
    for fonction in (dossier_bases, dossier_photos_magasin, dossier_photos_emprunteurs, dossier_pieces_jointes,
                     dossier_photos_agents_info, dossier_documents_rh,
                     dossier_photos_rh, dossier_portraits_rh, dossier_sauvegardes, dossier_logs, dossier_config):
        fonction()
    for nom in BASES:
        chemin_base(nom)


VERSION_PERMISSIONS = 2


def icacls_exe() -> str:
    """Chemin absolu de icacls.exe dans System32.

    Un exécutable du même nom posé dans le dossier de l'application (version portable) ou le
    dossier courant serait sinon trouvé par Windows avant System32 et exécuté à sa place.
    """
    if os.name != "nt":
        return "icacls"
    import ctypes

    tampon = ctypes.create_unicode_buffer(260)
    ctypes.windll.kernel32.GetSystemDirectoryW(tampon, len(tampon))
    return str(Path(tampon.value) / "icacls.exe")


def proteger_dossier_donnees() -> bool:
    """Restreint l'accès à la racine des données : utilisateur courant, SYSTEM et Administrateurs.

    Utilise des SID (indépendants de la langue de Windows). Sans effet hors Windows. Idempotent :
    un marqueur dans config\\ évite de recommencer à chaque lancement.
    """
    settings = get_settings()
    actif = settings.proteger_dossier if settings.proteger_dossier is not None else is_frozen()
    if not actif or os.name != "nt":
        return False
    racine = get_data_dir()
    marqueur = dossier_config() / ".permissions"
    # Le contenu du marqueur porte la version de la procédure : un marqueur posé par l'ancienne
    # procédure (qui laissait des fichiers sans aucun droit) relance la réparation.
    attendu = f"{VERSION_PERMISSIONS}|{racine}"
    if marqueur.is_file() and marqueur.read_text(encoding="utf-8").strip() == attendu:
        return False
    utilisateur = os.environ.get("USERNAME", "")
    domaine = os.environ.get("USERDOMAIN", "")
    if not utilisateur:
        return False
    compte = f"{domaine}\\{utilisateur}" if domaine else utilisateur
    # 1. Racine seule (sans /T) : coupe l'héritage venant du profil et pose des droits héritables.
    #    Avec /T, « /inheritance:r » s'appliquait aussi aux fichiers, où les drapeaux (OI)(CI) ne
    #    valent rien : les fichiers se retrouvaient avec une DACL vide, inaccessibles même à
    #    l'utilisateur (plantage au démarrage sur logs\gtvgestion.log).
    # 2. Contenu : /reset remet chaque élément en héritage pur depuis la racine (répare aussi les
    #    fichiers abîmés par l'ancienne procédure).
    icacls = icacls_exe()
    # Le dossier peut avoir été créé par un autre compte (relocation manuelle vers un dossier déjà
    # préparé) : takeown en fait d'abord prendre possession au compte courant. Sans succès (compte
    # non administrateur, par exemple), la suite échoue proprement comme avant.
    takeown = str(Path(icacls).with_name("takeown.exe"))
    try:
        subprocess.run(
            [takeown, "/F", str(racine)], capture_output=True, text=True, timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        pass
    commandes = [
        # /reset d'abord : efface toute entrée explicite déjà posée par un autre compte sur la
        # racine elle-même, avant de ne garder que les trois comptes voulus ci-dessous. Sans ce
        # passage, /grant:r ajoute nos droits sans jamais retirer ceux déjà présents.
        [icacls, str(racine), "/reset", "/Q"],
        [
            icacls, str(racine), "/inheritance:r",
            "/grant:r", f"{compte}:(OI)(CI)F",
            "/grant:r", "*S-1-5-18:(OI)(CI)F",
            "/grant:r", "*S-1-5-32-544:(OI)(CI)F",
            "/Q",
        ],
        [icacls, str(racine / "*"), "/reset", "/T", "/C", "/Q"],
    ]
    for commande in commandes:
        try:
            resultat = subprocess.run(
                commande, capture_output=True, text=True, timeout=120,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.SubprocessError):
            logger.exception("Impossible d'appliquer les permissions Windows sur %s.", racine)
            return False
        if resultat.returncode != 0:
            logger.warning(
                "icacls a échoué (%s) : %s %s", resultat.returncode,
                resultat.stdout.strip(), resultat.stderr.strip(),
            )
            return False
    marqueur.write_text(attendu, encoding="utf-8")
    logger.info("Permissions Windows restreintes sur %s.", racine)
    return True


def dossier_gtvstock() -> Path:
    settings = get_settings()
    if settings.gtvstock_dir is not None:
        return Path(settings.gtvstock_dir)
    appdata = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(appdata) / "GTVStock"


def reset_config_caches() -> None:
    """Utilisé par les tests pour relire l'environnement."""
    get_settings.cache_clear()
    _racine.cache_clear()
