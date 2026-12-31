"""Sauvegardes complètes et restauration vérifiée.

Une archive `gtvgestion_AAAAMMJJ_HHMMSS_<type>.zip` contient :
    data/auth/gtv_auth.db, data/magasin/gtv_magasin.db, data/informatique/gtv_informatique.db,
    data/rh/gtv_rh.db (absente des sauvegardes antérieures au secteur RH)
        (copies cohérentes par l'API backup de SQLite, sûres pendant l'utilisation)
    files/magasin/photos/<id>/<fichier>, files/informatique/pieces_jointes/<id>/<fichier>,
    files/rh/documents/<id>/<fichier>, files/rh/photos/<id>/<fichier>,
    files/rh/portraits/<id>/<fichier>, files/magasin/emprunteurs/<id>/<fichier>,
    files/informatique/agents/<id>/<fichier>
    manifest.json : application, version, versions des schémas, compteurs, empreinte SHA-256 de chaque fichier

Chaque archive est relue et contrôlée juste après sa création. Elle peut être copiée automatiquement vers
une destination externe (clé USB, dossier réseau), copie vérifiée par empreinte.

La restauration ne remplace les données qu'après contrôle complet, fait une sauvegarde de sécurité
avant, bascule les dossiers par renommage et revient à l'état précédent au moindre échec.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import time
import zipfile
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app import __version__
from app.admin.schemas import (
    EtatCopieExterne,
    EtatSauvegardesOut,
    ResultatRestauration,
    SauvegardeOut,
    TypeSauvegarde,
)
from app.auth.services import parametres, sessions
from app.auth.services.journal import journaliser
from app.bases import controler_fichier, maintenance, utcnow, version_schema_fichier
from app.bases.registre import AUTH, RH, TOUTES, VERSION_AUTH_AVEC_RH, controler_tout, fermer_tout, initialiser_tout
from app.config import APP_NAME, BASES, dossier_sauvegardes, get_data_dir
from app.core.commun import fuseau_local
from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur

logger = logging.getLogger("gtvgestion")

FORMAT = 1
MANIFESTE = "manifest.json"
NOM_VALIDE = re.compile(r"^gtvgestion_(\d{8}_\d{6})_(auto|manuelle|securite)(?:-(\d+))?\.zip$")
FICHIER_VALIDE = re.compile(
    r"^files/(magasin/photos/\d+/[0-9a-f]{32}\.(jpg|png|webp)"
    r"|informatique/pieces_jointes/\d+/[0-9a-f]{32}\.(pdf|jpg|png|webp|txt|doc|docx|xlsx)"
    r"|rh/documents/\d+/[0-9a-f]{32}\.(pdf|jpg|png|webp|txt|doc|docx|xlsx)"
    r"|(magasin/emprunteurs|informatique/agents|rh/photos|rh/portraits)/\d+/[0-9a-f]{32}\.jpg)$"
)
BASE_VALIDE = re.compile(r"^data/(auth|magasin|informatique|rh)/gtv_\1\.db$")
TAILLE_MAX_IMPORT = 4 * 1024 * 1024 * 1024  # 4 Go
CONSERVATION_SECURITE = 10
SOUS_DOSSIER_EXTERNE = "GTVGestion-sauvegardes"

# Une seule sauvegarde, restauration ou import à la fois (les tâches tournent dans des fils séparés)
VERROU = threading.Lock()


class Operation:
    """Contexte d'opération exclusive (sauvegarde, restauration, import)."""

    def __enter__(self) -> None:
        if not VERROU.acquire(timeout=600):
            raise ErreurMetier("Une autre sauvegarde ou restauration est en cours. Réessayez plus tard.", 409)

    def __exit__(self, *exc: object) -> None:
        VERROU.release()


# ---------- Outils ----------
def empreinte(chemin: Path) -> str:
    h = hashlib.sha256()
    with chemin.open("rb") as f:
        for bloc in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloc)
    return h.hexdigest()


def _empreinte_membre(archive: zipfile.ZipFile, nom: str) -> str:
    h = hashlib.sha256()
    with archive.open(nom) as f:
        for bloc in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloc)
    return h.hexdigest()


def _nom_operateur(operateur: Operateur | None) -> str:
    return operateur.nom_complet if operateur is not None else "Système"


def _journaliser(operateur: Operateur | None, action: str, entite_id: str | None, details: dict[str, Any]) -> None:
    with AUTH.session() as db:
        journaliser(db, operateur, action, "sauvegarde", entite_id, details, nom=_nom_operateur(operateur))
        db.commit()


def journaliser_telechargement(operateur: Operateur | None, nom: str) -> None:
    """La sauvegarde complète (mots de passe hachés, documents RH inclus) quitte l'application :
    un téléchargement doit laisser une trace, comme la suppression en laisse déjà une."""
    _journaliser(operateur, "SAUVEGARDE_TELECHARGEE", nom, {"type": vers_type(nom)})


def _nouveau_nom(type_: TypeSauvegarde) -> Path:
    horodatage = datetime.now(fuseau_local()).strftime("%Y%m%d_%H%M%S")
    dossier = dossier_sauvegardes()
    # Le suffixe dépasse tous ceux de la même seconde, même si une rotation a libéré un nom plus petit :
    # sinon la nouvelle archive serait classée comme la plus ancienne et supprimée aussitôt.
    plus_grand = 0
    if dossier.is_dir():
        for f in dossier.iterdir():
            correspondance = NOM_VALIDE.match(f.name.removesuffix(".tmp"))
            if correspondance and correspondance.group(1) == horodatage and correspondance.group(2) == type_:
                plus_grand = max(plus_grand, int(correspondance.group(3) or 1))
    if plus_grand == 0:
        return dossier / f"gtvgestion_{horodatage}_{type_}.zip"
    return dossier / f"gtvgestion_{horodatage}_{type_}-{plus_grand + 1}.zip"


def _fichiers_a_sauvegarder() -> Iterator[tuple[Path, str]]:
    racine = get_data_dir()
    dossier = racine / "files"
    if not dossier.is_dir():
        return
    for fichier in sorted(dossier.rglob("*")):
        if fichier.is_file():
            nom = fichier.relative_to(racine).as_posix()
            if FICHIER_VALIDE.match(nom):
                yield fichier, nom


def copier_base_sqlite(source: Path, destination: Path) -> None:
    """Copie cohérente par l'API de sauvegarde SQLite (sûre en mode WAL, pendant l'utilisation)."""
    src = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(destination)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()


def compter(chemin: Path, tables: dict[str, str]) -> dict[str, int]:
    resultats: dict[str, int] = {}
    cnx = sqlite3.connect(f"file:{chemin.as_posix()}?mode=ro", uri=True)
    try:
        existantes = {r[0] for r in cnx.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for cle, table in tables.items():
            if table in existantes:
                resultats[cle] = int(cnx.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
    finally:
        cnx.close()
    return resultats


COMPTEURS: dict[str, dict[str, str]] = {
    "auth": {"comptes": "comptes"},
    "magasin": {"materiels": "materiels", "mouvements": "mouvements", "emprunteurs": "emprunteurs"},
    "informatique": {"equipements": "equipements", "interventions": "interventions", "affectations": "affectations"},
    "rh": {"agents": "agents", "contrats": "contrats"},
}


# ---------- Création ----------
def creer(type_: TypeSauvegarde = "manuelle", operateur: Operateur | None = None) -> SauvegardeOut:
    with Operation():
        return _creer(type_, operateur)


def _creer(type_: TypeSauvegarde, operateur: Operateur | None) -> SauvegardeOut:
    chemin = _nouveau_nom(type_)
    temporaire = chemin.with_name(chemin.name + ".tmp")
    try:
        with tempfile.TemporaryDirectory(dir=dossier_sauvegardes(), prefix=".copie_") as tmp:
            empreintes: dict[str, dict[str, Any]] = {}
            compteurs: dict[str, int] = {}
            schemas: dict[str, int] = {}
            with zipfile.ZipFile(temporaire, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                for base in TOUTES:
                    copie = Path(tmp) / f"gtv_{base.nom}.db"
                    base.engine()
                    copier_base_sqlite(base.chemin, copie)
                    nom = f"data/{base.nom}/gtv_{base.nom}.db"
                    archive.write(copie, nom)
                    empreintes[nom] = {"sha256": empreinte(copie), "taille": copie.stat().st_size}
                    compteurs.update(compter(copie, COMPTEURS[base.nom]))
                    schemas[base.nom] = version_schema_fichier(copie)
                nb_fichiers = 0
                for fichier, nom in _fichiers_a_sauvegarder():
                    # Photos et documents déjà compressés : stockés tels quels
                    archive.write(fichier, nom, compress_type=zipfile.ZIP_STORED)
                    empreintes[nom] = {"sha256": empreinte(fichier), "taille": fichier.stat().st_size}
                    nb_fichiers += 1
                manifeste = {
                    "application": APP_NAME,
                    "format": FORMAT,
                    "version": __version__,
                    "date": utcnow().isoformat(),
                    "type": type_,
                    "schemas": schemas,
                    "compteurs": {**compteurs, "fichiers": nb_fichiers},
                    "fichiers": empreintes,
                }
                archive.writestr(MANIFESTE, json.dumps(manifeste, ensure_ascii=False, indent=2))
        # Contrôle de l'archive écrite avant de l'annoncer comme valide
        with tempfile.TemporaryDirectory(dir=dossier_sauvegardes(), prefix=".controle_") as tmp:
            verifier_archive(temporaire, Path(tmp))
        temporaire.replace(chemin)
    except Exception as exc:
        temporaire.unlink(missing_ok=True)
        logger.exception("Échec de la sauvegarde %s.", type_)
        _journaliser(operateur, "SAUVEGARDE_ECHEC", None, {"type": type_, "erreur": str(exc)[:300]})
        if type_ == "auto":
            _noter_auto(False, str(exc))
        if isinstance(exc, ErreurMetier):
            raise
        raise ErreurMetier(f"La sauvegarde a échoué : {exc}", 500) from exc

    logger.info("Sauvegarde %s créée et vérifiée : %s", type_, chemin.name)
    copie_ok = copier_vers_externe(chemin, operateur)
    _journaliser(operateur, "SAUVEGARDE", chemin.name, {
        "type": type_, "taille": chemin.stat().st_size, "fichiers": nb_fichiers,
        "copie_externe": "non configurée" if copie_ok is None else ("réussie" if copie_ok else "échec"),
    })
    if type_ == "auto":
        _noter_auto(True, None)
    _rotation()
    resultat = vers_out(chemin)
    resultat.copie_externe = copie_ok
    return resultat


def _noter_auto(ok: bool, message: str | None) -> None:
    with AUTH.session() as db:
        parametres.ecrire(db, "derniere_sauvegarde_auto", {"date": utcnow().isoformat(), "ok": ok, "message": message})
        db.commit()


# ---------- Contrôle d'une archive ----------
def lire_manifeste(chemin: Path) -> dict[str, Any]:
    try:
        with zipfile.ZipFile(chemin) as archive:
            charge = json.loads(archive.read(MANIFESTE).decode("utf-8"))
            return charge if isinstance(charge, dict) else {}
    except (KeyError, ValueError, zipfile.BadZipFile, OSError):
        return {}


def _base_dans(racine: Path, nom: str) -> Path:
    return racine / "data" / nom / f"gtv_{nom}.db"


def completer_rh(preparation: Path) -> list[str]:
    """Sauvegarde antérieure au secteur RH : les données RH actuelles sont reprises dans la préparation.

    Les liens comptes ↔ agents sont effacés : les comptes reviennent à un état plus ancien, un numéro
    de compte pourrait y désigner une autre personne.
    """
    cible = _base_dans(preparation, RH.nom)
    if cible.is_file() or not RH.chemin.is_file():
        return []
    cible.parent.mkdir(parents=True, exist_ok=True)
    try:
        copier_base_sqlite(RH.chemin, cible)
        cnx = sqlite3.connect(cible)
        try:
            cnx.execute("UPDATE agents SET compte_id = NULL")
            cnx.commit()
        finally:
            cnx.close()
    except sqlite3.Error:
        logger.exception("Données RH actuelles illisibles : elles ne sont pas reprises.")
        cible.unlink(missing_ok=True)
        return ["Sauvegarde sans données RH ; les données RH actuelles sont illisibles et ne sont pas reprises."]
    documents = get_data_dir() / "files" / "rh"
    if documents.is_dir():
        shutil.copytree(documents, preparation / "files" / "rh", dirs_exist_ok=True)
    return ["Sauvegarde antérieure au secteur RH : les données RH actuelles sont conservées. "
            "Reliez à nouveau les comptes aux agents."]


def verifier_archive(chemin: Path, extraction: Path) -> list[str]:
    """Contrôle complet ; extrait data/ et files/ dans `extraction`. Lève ErreurMetier si invalide.

    Renvoie la liste des contrôles réussis (affichée à l'utilisateur).
    """
    if not zipfile.is_zipfile(chemin):
        raise ErreurMetier("Ce fichier n'est pas une sauvegarde GTV Gestion (archive zip attendue).")
    manifeste = lire_manifeste(chemin)
    if manifeste.get("application") == "GTV Stock":
        raise ErreurMetier(
            "Ce fichier est une sauvegarde de GTV Stock 1.1.0. Utilisez « Importer depuis GTV Stock » "
            "(Administration > Sauvegardes) pour reprendre ses données."
        )
    if manifeste.get("application") != APP_NAME or not isinstance(manifeste.get("fichiers"), dict):
        raise ErreurMetier("Ce fichier n'est pas une sauvegarde GTV Gestion valide (manifeste absent ou invalide).")
    if int(manifeste.get("format", 0)) > FORMAT:
        raise ErreurMetier("Cette sauvegarde vient d'une version plus récente de GTV Gestion : mettez l'application à jour.")
    controles = ["Manifeste lu"]
    attendus: dict[str, Any] = manifeste["fichiers"]
    with zipfile.ZipFile(chemin) as archive:
        noms = set(archive.namelist()) - {MANIFESTE}
        for base in BASES:
            # La RH manque aux sauvegardes plus anciennes : vérifié après extraction, sur le schéma d'Auth.
            if base != RH.nom and f"data/{base}/gtv_{base}.db" not in attendus:
                raise ErreurMetier(f"Sauvegarde incomplète : base {base} absente.")
        inconnus = sorted(noms - set(attendus))
        if inconnus:
            raise ErreurMetier(f"Sauvegarde invalide : fichier inattendu ({inconnus[0]}).")
        for nom, infos in attendus.items():
            if not (BASE_VALIDE.match(nom) or FICHIER_VALIDE.match(nom)):
                raise ErreurMetier(f"Sauvegarde invalide : chemin refusé ({nom}).")
            if nom not in noms:
                raise ErreurMetier(f"Sauvegarde incomplète : {nom} manquant.")
            if not isinstance(infos, dict) or _empreinte_membre(archive, nom) != str(infos.get("sha256")):
                raise ErreurMetier(f"Sauvegarde endommagée : empreinte incorrecte pour {nom}.")
            cible = extraction / nom
            cible.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(nom) as src, cible.open("wb") as dst:
                shutil.copyfileobj(src, dst)
    controles.append(f"Empreintes SHA-256 vérifiées ({len(attendus)} fichiers)")
    bases = list(TOUTES)
    if not _base_dans(extraction, RH.nom).is_file():
        auth = _base_dans(extraction, AUTH.nom)
        if controler_fichier(auth, AUTH.libelle) == [] and version_schema_fichier(auth) >= VERSION_AUTH_AVEC_RH:
            raise ErreurMetier("Sauvegarde incomplète : base rh absente.")
        bases.remove(RH)
    for base_donnees in bases:
        fichier = _base_dans(extraction, base_donnees.nom)
        problemes = controler_fichier(fichier, base_donnees.libelle)
        if problemes:
            raise ErreurMetier("Sauvegarde endommagée : " + " ; ".join(problemes))
        if version_schema_fichier(fichier) > base_donnees.version:
            raise ErreurMetier(
                f"{base_donnees.libelle} : schéma plus récent que l'application. Mettez GTV Gestion à jour."
            )
    controles.append(f"Intégrité SQLite des {len(bases)} bases vérifiée")
    controles.append("Compatibilité des schémas vérifiée")
    return controles


# ---------- Destination externe ----------
def dossier_externe(destination: str | None = None) -> Path | None:
    if destination is None:
        with AUTH.session() as db:
            destination = str(parametres.lire(db, "destination_externe") or "")
    destination = destination.strip()
    return Path(destination) / SOUS_DOSSIER_EXTERNE if destination else None


def _restreindre_acl_externe(dossier: Path) -> None:
    """Limite la lecture du dossier de copie externe au compte courant, SYSTEM et Administrateurs.

    Sans ceci, un autre compte Windows qui a préparé ce dossier avant que l'administrateur ne le
    choisisse comme destination (ou qui a des droits hérités dessus) pourrait lire les sauvegardes,
    qui contiennent les mots de passe hachés de tous les comptes. Sans effet si la destination n'a
    pas d'ACL NTFS (clé FAT/exFAT, certains partages réseau) : l'échec de icacls est alors ignoré,
    comme pour le reste de cette fonction.
    """
    if os.name != "nt":
        return
    from app.config import icacls_exe

    utilisateur = os.environ.get("USERNAME", "")
    domaine = os.environ.get("USERDOMAIN", "")
    if not utilisateur:
        return
    compte = f"{domaine}\\{utilisateur}" if domaine else utilisateur
    try:
        subprocess.run(
            [
                icacls_exe(), str(dossier), "/inheritance:r",
                "/grant:r", f"{compte}:(OI)(CI)F",
                "/grant:r", "*S-1-5-18:(OI)(CI)F",
                "/grant:r", "*S-1-5-32-544:(OI)(CI)F",
                "/Q",
            ],
            capture_output=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        pass


def copier_vers_externe(chemin: Path, operateur: Operateur | None = None) -> bool | None:
    """Copie vérifiée vers la destination externe. None si aucune destination n'est configurée."""
    cible_dossier = dossier_externe()
    if cible_dossier is None:
        return None
    etat_copie: dict[str, Any] = {"date": utcnow().isoformat(), "destination": str(cible_dossier.parent)}
    try:
        if not cible_dossier.parent.is_dir():
            raise OSError(f"destination introuvable ({cible_dossier.parent}) : clé USB ou dossier réseau absent ?")
        cible_dossier.mkdir(exist_ok=True)
        _restreindre_acl_externe(cible_dossier)
        cible = cible_dossier / chemin.name
        temporaire = cible.with_name(cible.name + ".tmp")
        shutil.copyfile(chemin, temporaire)
        if empreinte(temporaire) != empreinte(chemin):
            temporaire.unlink(missing_ok=True)
            raise OSError("la copie ne correspond pas à l'original (empreinte différente)")
        temporaire.replace(cible)
        _rotation(cible_dossier)
        etat_copie.update(ok=True, message=f"Copie vérifiée : {cible}")
        logger.info("Copie externe vérifiée : %s", cible)
        _journaliser(operateur, "SAUVEGARDE_COPIEE", chemin.name, {"destination": str(cible_dossier)})
    except OSError as exc:
        etat_copie.update(ok=False, message=f"Copie externe impossible : {exc}")
        logger.warning("Copie externe impossible : %s", exc)
        _journaliser(operateur, "COPIE_EXTERNE_ECHEC", chemin.name, {"erreur": str(exc)[:300]})
    with AUTH.session() as db:
        parametres.ecrire(db, "etat_copie_externe", etat_copie)
        db.commit()
    return bool(etat_copie["ok"])


# ---------- Liste, rotation ----------
def vers_type(nom: str) -> str:
    correspondance = NOM_VALIDE.match(nom)
    return correspondance.group(2) if correspondance else ""


def vers_out(chemin: Path) -> SauvegardeOut:
    manifeste = lire_manifeste(chemin)
    date = _date(manifeste.get("date")) or datetime.fromtimestamp(chemin.stat().st_mtime, tz=timezone.utc)
    type_: TypeSauvegarde = vers_type(chemin.name) or "manuelle"  # type: ignore[assignment]
    compteurs = manifeste.get("compteurs")
    return SauvegardeOut(
        nom=chemin.name,
        taille=chemin.stat().st_size,
        date=date,
        type=type_,
        automatique=type_ == "auto",
        version=str(manifeste["version"]) if manifeste.get("version") is not None else None,
        compteurs={k: int(v) for k, v in compteurs.items() if isinstance(v, int)} if isinstance(compteurs, dict) else {},
    )


def _ordre(f: Path) -> tuple[str, int]:
    correspondance = NOM_VALIDE.match(f.name)
    assert correspondance is not None
    return correspondance.group(1), int(correspondance.group(3) or 1)


def _archives(dossier: Path | None = None) -> list[Path]:
    """Archives de la plus récente à la plus ancienne."""
    dossier = dossier or dossier_sauvegardes()
    if not dossier.is_dir():
        return []
    return sorted((f for f in dossier.iterdir() if f.is_file() and NOM_VALIDE.match(f.name)), key=_ordre, reverse=True)


def lister() -> list[SauvegardeOut]:
    return [vers_out(f) for f in _archives()]


def _rotation(dossier: Path | None = None) -> None:
    """Garde les N dernières automatiques (paramètre) et les 10 dernières de sécurité.

    Les sauvegardes manuelles ne sont jamais supprimées automatiquement.
    """
    with AUTH.session() as db:
        retention = max(1, parametres.entier(db, "sauvegarde_retention"))
    for type_, conserver in (("auto", retention), ("securite", CONSERVATION_SECURITE)):
        archives = [f for f in _archives(dossier) if vers_type(f.name) == type_]
        for ancienne in archives[conserver:]:
            try:
                ancienne.unlink()
                logger.info("Rotation : sauvegarde %s supprimée.", ancienne.name)
            except OSError:
                logger.warning("Rotation : impossible de supprimer %s.", ancienne.name)


def chemin(nom: str) -> Path:
    if not NOM_VALIDE.match(nom):
        raise Introuvable("Sauvegarde introuvable.")
    fichier = dossier_sauvegardes() / nom
    if not fichier.is_file():
        raise Introuvable("Sauvegarde introuvable.")
    return fichier


def supprimer(nom: str, operateur: Operateur | None = None) -> None:
    fichier = chemin(nom)
    with Operation():
        fichier.unlink()
    _journaliser(operateur, "SAUVEGARDE_SUPPRIMEE", nom, {"type": vers_type(nom)})


def _date(valeur: object) -> datetime | None:
    if not isinstance(valeur, str):
        return None
    try:
        return datetime.fromisoformat(valeur)
    except ValueError:
        return None


def etat() -> EtatSauvegardesOut:
    sauvegardes = lister()
    with AUTH.session() as db:
        auto = parametres.lire(db, "derniere_sauvegarde_auto")
        externe = parametres.lire(db, "etat_copie_externe")
        destination = str(parametres.lire(db, "destination_externe") or "")
        intervalle = parametres.entier(db, "sauvegarde_intervalle_heures")
        auto_active = bool(parametres.lire(db, "sauvegarde_auto"))
    auto = auto if isinstance(auto, dict) else {}
    externe = externe if isinstance(externe, dict) else {}
    alertes: list[str] = []
    if auto.get("ok") is False:
        alertes.append(f"La dernière sauvegarde automatique a échoué : {auto.get('message') or 'erreur inconnue'}.")
    derniere = sauvegardes[0].date if sauvegardes else None
    if auto_active and (derniere is None or utcnow() - derniere > timedelta(hours=intervalle * 2)):
        alertes.append("Aucune sauvegarde récente : faites une sauvegarde maintenant.")
    if not destination:
        alertes.append(
            "Aucune destination externe configurée : une panne du disque ferait perdre les données et les sauvegardes."
        )
    elif externe.get("ok") is False:
        alertes.append(str(externe.get("message")))
    else:
        date_externe = _date(externe.get("date"))
        if date_externe is not None and utcnow() - date_externe > timedelta(days=3):
            alertes.append("Dernière copie externe il y a plus de 3 jours : rebranchez le support externe.")
    return EtatSauvegardesOut(
        sauvegardes=sauvegardes,
        derniere=derniere,
        derniere_auto=_date(auto.get("date")),
        derniere_auto_ok=auto.get("ok") if isinstance(auto.get("ok"), bool) else None,
        derniere_auto_message=auto.get("message") if isinstance(auto.get("message"), str) else None,
        copie_externe=EtatCopieExterne(
            destination=destination,
            date=_date(externe.get("date")),
            ok=externe.get("ok") if isinstance(externe.get("ok"), bool) else None,
            message=externe.get("message") if isinstance(externe.get("message"), str) else None,
        ),
        alerte=" ".join(alertes) or None,
    )


def sauvegarde_auto_si_necessaire() -> SauvegardeOut | None:
    with AUTH.session() as db:
        if not parametres.lire(db, "sauvegarde_auto"):
            return None
        intervalle = timedelta(hours=parametres.entier(db, "sauvegarde_intervalle_heures"))
    automatiques = [f for f in _archives() if vers_type(f.name) == "auto"]
    if automatiques and utcnow() - vers_out(automatiques[0]).date < intervalle:
        return None
    return creer("auto")


def tester_destination(destination: str) -> str:
    """Vérifie qu'on peut écrire dans la destination externe proposée."""
    dossier = dossier_externe(destination)
    if dossier is None:
        raise ErreurMetier("Indiquez un dossier (ex. E:\\ pour une clé USB).")
    if not dossier.parent.is_dir():
        raise ErreurMetier(f"Dossier introuvable : {dossier.parent}. Branchez la clé USB ou vérifiez le chemin.")
    try:
        dossier.mkdir(exist_ok=True)
        essai = dossier / ".test_ecriture"
        essai.write_bytes(b"GTV Gestion")
        essai.unlink()
    except OSError as exc:
        raise ErreurMetier(f"Écriture impossible dans {dossier} : {exc}") from exc
    return f"Écriture possible dans {dossier}."


# ---------- Restauration ----------
def renommer(source: Path, cible: Path) -> None:
    """Renommage avec quelques essais (Windows : fichier brièvement verrouillé)."""
    for essai in range(40):
        try:
            source.rename(cible)
            return
        except PermissionError:
            if essai == 39:
                raise
            time.sleep(0.25)


def _remettre_en_place(racine: Path, ancien: Path, deplaces: list[str], horodatage: str) -> None:
    """Remet data/ et files/ d'origine (conservés dans `ancien`) à leur place.

    Seul un nom présent dans `deplaces` a un original dans `ancien` : lui seul est restauré depuis
    `ancien`. Un nom absent de `deplaces` n'a jamais été déplacé par la bascule (son renommage initial
    a échoué, ou le dossier n'existait pas avant) ; s'il existe tout de même ici, c'est que la bascule
    l'a créé ou y a installé les nouvelles données, jamais l'original à protéger : il est seulement
    écarté, sans jamais toucher `ancien/nom` pour ce nom.
    """
    fermer_tout()
    rebut = racine / f".echec_{horodatage}"
    rebut.mkdir(exist_ok=True)
    for nom in ("data", "files"):
        if nom in deplaces:
            if (racine / nom).exists():
                renommer(racine / nom, rebut / nom)
            renommer(ancien / nom, racine / nom)
        elif (racine / nom).exists():
            renommer(racine / nom, rebut / nom)
    shutil.rmtree(rebut, ignore_errors=True)
    shutil.rmtree(ancien, ignore_errors=True)
    initialiser_tout()


def reprendre_bascule_interrompue() -> str | None:
    """Au démarrage : si un remplacement a été interrompu (coupure, arrêt forcé), remet l'état d'origine.

    Un dossier `.avant_bascule_*` n'existe que pendant un remplacement ; il contient les données
    d'origine complètes. S'il est encore là au démarrage, le remplacement n'est pas allé au bout.
    """
    racine = get_data_dir()
    for residu in (*racine.glob(".termine_*"), *racine.glob(".preparation_*"), *racine.glob(".echec_*")):
        shutil.rmtree(residu, ignore_errors=True)
    restes = sorted(racine.glob(".avant_bascule_*"))
    if not restes:
        return None
    ancien = restes[-1]
    horodatage = ancien.name.removeprefix(".avant_bascule_")
    deplaces = [nom for nom in ("data", "files") if (ancien / nom).exists()]
    if not deplaces:
        shutil.rmtree(ancien, ignore_errors=True)
        return None
    logger.warning("Remplacement des données interrompu détecté : remise en place de %s.", ancien.name)
    rebut = racine / f".echec_{horodatage}"
    rebut.mkdir(exist_ok=True)
    for nom in deplaces:
        if (racine / nom).exists():
            renommer(racine / nom, rebut / nom)
        renommer(ancien / nom, racine / nom)
    shutil.rmtree(rebut, ignore_errors=True)
    shutil.rmtree(ancien, ignore_errors=True)
    return ancien.name


def basculer(preparation: Path, operateur: Operateur | None, origine: str, action: str = "RESTAURATION",
             details: dict[str, Any] | None = None) -> list[str]:
    """Remplace data/ et files/ par ceux de `preparation`, contrôle, et revient en arrière en cas d'échec.

    Doit être appelée dans `maintenance()` et sous `Operation()`.
    """
    racine = get_data_dir()
    horodatage = datetime.now(fuseau_local()).strftime("%Y%m%d_%H%M%S")
    ancien = racine / f".avant_bascule_{horodatage}"
    ancien.mkdir()
    deplaces: list[str] = []
    fermer_tout()
    try:
        for nom in ("data", "files"):
            if (racine / nom).exists():
                renommer(racine / nom, ancien / nom)
                deplaces.append(nom)
        for nom in ("data", "files"):
            source = preparation / nom
            if source.exists():
                renommer(source, racine / nom)
            else:
                (racine / nom).mkdir(parents=True, exist_ok=True)
        initialiser_tout()  # migre une sauvegarde d'une version antérieure
        problemes = controler_tout(complet=True)
        if problemes:
            raise ErreurMetier("Contrôle après remplacement en échec : " + " ; ".join(problemes))
    except Exception as exc:
        logger.exception("Remplacement des données échoué : retour à l'état précédent.")
        message = exc.message if isinstance(exc, ErreurMetier) else f"Opération impossible ({exc})."
        try:
            _remettre_en_place(racine, ancien, deplaces, horodatage)
        except Exception as exc_retour:
            # Les données d'origine restent intactes dans `ancien` : reprises au prochain démarrage.
            logger.critical("Retour arrière impossible (%s) ; données d'origine conservées dans %s.", exc_retour, ancien)
            raise ErreurMetier(
                f"{message} Le retour arrière n'a pas pu se terminer : fermez puis relancez GTV Gestion, "
                f"les données d'origine (conservées dans {ancien.name}) seront remises en place au démarrage.",
                500,
            ) from exc
        _journaliser(operateur, f"{action}_ECHEC", origine, {"erreur": str(exc)[:300], **(details or {})})
        raise ErreurMetier(f"{message} Les données d'origine ont été remises en place.") from exc
    # Remplacement validé : l'ancien état n'est plus à reprendre (renommage atomique, puis effacement).
    termine = racine / f".termine_{horodatage}"
    renommer(ancien, termine)
    shutil.rmtree(termine, ignore_errors=True)
    # Toutes les sessions (y compris celles présentes dans les données restaurées) sont fermées.
    with AUTH.session() as db:
        sessions.revoquer_tout(db)
        journaliser(db, operateur, action, "sauvegarde", origine, details, nom=_nom_operateur(operateur))
        db.commit()
    return ["Bases rouvertes et migrées", "Contrôle d'intégrité complet après remplacement", "Sessions fermées"]


def restaurer(archive: Path, operateur: Operateur | None = None, origine: str | None = None) -> ResultatRestauration:
    origine = origine or archive.name
    with Operation():
        # L'archive peut avoir mis longtemps à arriver (gros fichier) : la session vérifiée par la
        # dépendance de la route, avant cette réception, peut avoir été révoquée entre-temps.
        from app.core.deps import reverifier

        reverifier(operateur, "admin.sauvegardes")  # type: ignore[arg-type]
        preparation = Path(tempfile.mkdtemp(dir=get_data_dir(), prefix=".preparation_"))
        try:
            controles = verifier_archive(archive, preparation)
            securite = _creer("securite", operateur)
            controles += completer_rh(preparation)
            with maintenance():
                controles += basculer(preparation, operateur, origine, "RESTAURATION",
                                      {"sauvegarde_de_securite": securite.nom})
        finally:
            shutil.rmtree(preparation, ignore_errors=True)
    logger.warning("Données restaurées depuis %s (sécurité : %s).", origine, securite.nom)
    return ResultatRestauration(
        message="Restauration réussie. Toutes les sessions ont été fermées : reconnectez-vous.",
        sauvegarde_de_securite=securite.nom,
        controles=controles,
    )


def restaurer_secours(archive: Path) -> ResultatRestauration:
    """Restauration lancée depuis l'écran d'erreur du démarrage, quand une base ne s'ouvre plus.

    La sauvegarde de sécurité habituelle passe par SQLite et échouerait sur une base endommagée :
    les dossiers data/ et files/ actuels sont donc copiés tels quels (octet par octet) dans
    backups/donnees_avant_secours_<horodatage>/ avant le remplacement. Rien n'est effacé.
    """
    with Operation():
        preparation = Path(tempfile.mkdtemp(dir=get_data_dir(), prefix=".preparation_"))
        try:
            controles = verifier_archive(archive, preparation)
            fermer_tout()
            horodatage = datetime.now(fuseau_local()).strftime("%Y%m%d_%H%M%S")
            copie = dossier_sauvegardes() / f"donnees_avant_secours_{horodatage}"
            racine = get_data_dir()
            for nom in ("data", "files"):
                if (racine / nom).exists():
                    shutil.copytree(racine / nom, copie / nom)
            controles.append(f"Données actuelles copiées telles quelles dans backups\\{copie.name}")
            controles += completer_rh(preparation)
            with maintenance():
                controles += basculer(preparation, None, archive.name, "RESTAURATION_SECOURS",
                                      {"copie_donnees_precedentes": copie.name})
        finally:
            shutil.rmtree(preparation, ignore_errors=True)
    logger.warning("Restauration de secours depuis %s (données précédentes : %s).", archive, copie)
    return ResultatRestauration(
        message="Restauration réussie. Relancez GTV Gestion puis reconnectez-vous.",
        sauvegarde_de_securite=copie.name,
        controles=controles,
    )


def fichier_import_temporaire() -> Path:
    descripteur, nom = tempfile.mkstemp(dir=dossier_sauvegardes(), prefix=".import_", suffix=".zip")
    os.close(descripteur)
    return Path(nom)
