"""Import des données de GTV Stock 1.1.0 (dossier %APPDATA%\\GTVStock ou archive .zip de sauvegarde).

La source n'est jamais modifiée : ses fichiers sont d'abord copiés dans un dossier de préparation. Les
nouvelles bases sont construites à côté, puis contrôlées (compteurs, références, codes-barres, prêts en
cours, valeur du parc, photos). En cas d'écart, rien n'est installé. Sinon, data\\ et files\\ sont
remplacés par renommage, avec retour arrière automatique si le contrôle final échoue.

Correspondances :
    utilisateurs  → emprunteurs (mêmes identifiants) ; les comptes connectables deviennent aussi des comptes
                    de la base Auth avec le même hachage bcrypt : admin → admin_magasin, magasinier →
                    magasinier, chef → chef_magasin. Un compte resté sur un mot de passe d'origine connu
                    (Admin@2026, Magasin@2026, Chef@2026) est désactivé.
    journal       → réparti entre la base Auth (connexions, mots de passe, sauvegardes) et la base Magasin.
    images\\<id>\\ → files\\magasin\\photos\\<id>\\
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, text

from app.admin.schemas import RapportImport
from app.admin.services import sauvegardes
from app.auth.services.journal import journaliser as journaliser_securite
from app.bases import maintenance, utcnow
from app.bases.magasin import BaseMagasin
from app.bases.registre import AUTH, INFORMATIQUE, MAGASIN, RH
from app.config import dossier_gtvstock, dossier_logs, get_data_dir
from app.core.commun import fuseau_local
from app.core.errors import ErreurMetier
from app.core.journal import Operateur
from app.core.security import verify_password

logger = logging.getLogger("gtvgestion")

ROLES = {"admin": "admin_magasin", "magasinier": "magasinier", "chef": "chef_magasin"}
MOTS_DE_PASSE_CONNUS = ("Admin@2026", "Magasin@2026", "Chef@2026")
MOTIF_MDP_CONNU = ("Mot de passe d'origine de GTV Stock encore actif : le Super Admin doit attribuer un "
                   "mot de passe provisoire avant de réactiver ce compte.")
ACTIONS_SECURITE = {"CONNEXION", "CONNEXION_ECHEC", "COMPTE_BLOQUE", "MDP_CHANGE", "MDP_REINITIALISE",
                    "SAUVEGARDE", "SAUVEGARDE_SUPPRIMEE", "RESTAURATION"}
ACTIONS_RENOMMEES = {"UTILISATEUR_CREE": "EMPRUNTEUR_CREE", "UTILISATEUR_MODIFIE": "EMPRUNTEUR_MODIFIE"}
IMAGE_VALIDE = re.compile(r"^images/(\d+)/([0-9a-f]{32}\.(?:jpg|png|webp))$")
TABLES_OBLIGATOIRES = ("categories", "materiels", "utilisateurs", "mouvements")
TABLES_COPIEES = {
    "categories": ("id", "nom", "description", "prefixe"),
    "materiels": ("id", "code_barre", "reference", "designation", "categorie_id", "etat", "date_achat",
                  "valeur_achat", "notes", "created_at"),
    "inventaires": ("id", "materiel_id", "reference_session", "date_inventaire", "present", "etat_constate",
                    "observateur", "remarque"),
}
COLONNES_MOUVEMENTS = ("id", "materiel_id", "type_mouvement", "date_mouvement", "motif", "etat_sortie",
                       "etat_retour", "date_retour_prevue", "date_retour_effective", "remarque", "valide_par")


# ---------- Détection et préparation de la source ----------
def source_detectee() -> Path | None:
    dossier = dossier_gtvstock()
    return dossier if (dossier / "gtv_stock.db").is_file() else None


def magasin_vide() -> bool:
    with MAGASIN.session() as db:
        for table in ("materiels", "mouvements", "emprunteurs", "inventaires"):
            if db.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar():
                return False
    return True


def _copier_dossier(source: Path, cible: Path) -> list[str]:
    """Copie brute de la base (et de son journal WAL) et des photos : la source reste intacte."""
    avertissements: list[str] = []
    cible.mkdir(parents=True)
    for suffixe in ("", "-wal", "-shm"):
        fichier = source / f"gtv_stock.db{suffixe}"
        if fichier.is_file():
            shutil.copy2(fichier, cible / fichier.name)
    if (source / "gtv_stock.db-wal").is_file() and (source / "gtv_stock.db-wal").stat().st_size > 0:
        avertissements.append("GTV Stock était peut-être ouvert pendant la copie : fermez-le pour un import sûr.")
    images = source / "images"
    if images.is_dir():
        for fichier in images.rglob("*"):
            if fichier.is_file():
                relatif = fichier.relative_to(source).as_posix()
                if IMAGE_VALIDE.match(relatif):
                    destination = cible / relatif
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(fichier, destination)
                else:
                    avertissements.append(f"Fichier ignoré dans images : {relatif}")
    return avertissements


def _extraire_zip(archive: Path, cible: Path) -> list[str]:
    if not zipfile.is_zipfile(archive):
        raise ErreurMetier("Ce fichier n'est pas une sauvegarde GTV Stock (archive zip attendue).")
    cible.mkdir(parents=True)
    avertissements: list[str] = []
    with zipfile.ZipFile(archive) as z:
        try:
            manifeste = json.loads(z.read("manifest.json").decode("utf-8"))
        except (KeyError, ValueError) as exc:
            raise ErreurMetier("Sauvegarde GTV Stock invalide : manifeste absent.") from exc
        if not isinstance(manifeste, dict) or manifeste.get("application") != "GTV Stock":
            raise ErreurMetier("Ce fichier n'est pas une sauvegarde de GTV Stock.")
        if "gtv_stock.db" not in z.namelist():
            raise ErreurMetier("Sauvegarde GTV Stock incomplète : base absente.")
        for nom in z.namelist():
            if nom == "gtv_stock.db" or IMAGE_VALIDE.match(nom):
                destination = cible / nom
                destination.parent.mkdir(parents=True, exist_ok=True)
                with z.open(nom) as src, destination.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
            elif nom != "manifest.json":
                avertissements.append(f"Élément ignoré dans l'archive : {nom[:120]}")
    return avertissements


# ---------- Lecture de la source ----------
def _colonnes(cnx: sqlite3.Connection, schema: str, table: str) -> list[str]:
    return [r[1] for r in cnx.execute(f"PRAGMA {schema}.table_info({table})")]


def _tables(cnx: sqlite3.Connection, schema: str) -> set[str]:
    return {r[0] for r in cnx.execute(f"SELECT name FROM {schema}.sqlite_master WHERE type='table'")}


def _empreintes_photos(dossier: Path) -> dict[str, str]:
    """{<id>/<fichier>: sha256} des photos d'un dossier (images\\ ou files\\magasin\\photos\\)."""
    resultat: dict[str, str] = {}
    if dossier.is_dir():
        for fichier in sorted(dossier.rglob("*")):
            if fichier.is_file():
                resultat[fichier.relative_to(dossier).as_posix()] = hashlib.sha256(fichier.read_bytes()).hexdigest()
    return resultat


def _mesures(cnx: sqlite3.Connection, schema: str, table_personnes: str, colonne_personne: str) -> dict[str, Any]:
    """Grandeurs comparées entre la source et le résultat."""
    def scalaire(requete: str) -> Any:
        return cnx.execute(requete).fetchone()[0]

    return {
        "references": sorted(r[0] for r in cnx.execute(f"SELECT reference FROM {schema}.materiels")),
        "codes_barres": sorted(r[0] for r in cnx.execute(
            f"SELECT code_barre FROM {schema}.materiels WHERE code_barre IS NOT NULL")),
        "prets_en_cours": scalaire(f"SELECT COUNT(*) FROM {schema}.mouvements WHERE type_mouvement='SORTIE' "
                                   "AND date_retour_effective IS NULL"),
        "materiels_en_pret": scalaire(f"SELECT COUNT(*) FROM {schema}.materiels WHERE etat='en_pret'"),
        "valeur_achat": scalaire(f"SELECT COALESCE(SUM(valeur_achat), 0) FROM {schema}.materiels"),
        "mouvements_personnes": sorted(r[0] for r in cnx.execute(
            f"SELECT {colonne_personne} FROM {schema}.mouvements")),
        "personnes": scalaire(f"SELECT COUNT(*) FROM {schema}.{table_personnes}"),
    }


# ---------- Construction ----------
def _creer_base_magasin(chemin: Path) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    import app.magasin.models  # noqa: F401  (enregistre les tables)

    moteur = create_engine(f"sqlite:///{chemin.as_posix()}")
    try:
        with moteur.begin() as cnx:
            BaseMagasin.metadata.create_all(cnx)
            cnx.execute(text("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL, applique_le TEXT NOT NULL)"))
            cnx.execute(text("INSERT INTO schema_version (version, applique_le) VALUES (:v, :d)"),
                        {"v": MAGASIN.version, "d": utcnow().isoformat()})
    finally:
        moteur.dispose()


def _maintenant_texte() -> str:
    return utcnow().replace(tzinfo=None).isoformat(sep=" ")


def _construire(source_db: Path, preparation: Path, operateur: Operateur | None,
                rapport: dict[str, Any]) -> None:
    """Remplit preparation/data et preparation/files à partir de la copie de la source."""
    data = preparation / "data"
    # Comptes, parc informatique et personnel ne viennent pas de GTV Stock : ils sont repris tels quels.
    for base in (AUTH, INFORMATIQUE, RH):
        cible = data / base.nom / f"gtv_{base.nom}.db"
        cible.parent.mkdir(parents=True, exist_ok=True)
        base.engine()
        sauvegardes.copier_base_sqlite(base.chemin, cible)
    informatique_fichiers = get_data_dir() / "files" / "informatique"
    if informatique_fichiers.is_dir():
        shutil.copytree(informatique_fichiers, preparation / "files" / "informatique")
    else:
        (preparation / "files" / "informatique" / "pieces_jointes").mkdir(parents=True)
    rh_fichiers = get_data_dir() / "files" / "rh"
    if rh_fichiers.is_dir():
        shutil.copytree(rh_fichiers, preparation / "files" / "rh")
    magasin_db = data / "magasin" / "gtv_magasin.db"
    _creer_base_magasin(magasin_db)

    cnx = sqlite3.connect(magasin_db, isolation_level=None)
    try:
        cnx.execute("PRAGMA foreign_keys=OFF")
        cnx.execute("ATTACH DATABASE ? AS src", (str(source_db),))
        cnx.execute("ATTACH DATABASE ? AS auth", (str(data / "auth" / "gtv_auth.db"),))
        tables_src = _tables(cnx, "src")
        manquantes = [t for t in TABLES_OBLIGATOIRES if t not in tables_src]
        if manquantes:
            raise ErreurMetier(f"Base GTV Stock non reconnue : table(s) absente(s) ({', '.join(manquantes)}).")
        compteurs_src: dict[str, int] = {}
        for table in ("categories", "materiels", "utilisateurs", "mouvements", "inventaires", "journal"):
            compteurs_src[table] = (cnx.execute(f"SELECT COUNT(*) FROM src.{table}").fetchone()[0]
                                    if table in tables_src else 0)
        rapport["compteurs_source"].update(compteurs_src)

        cnx.execute("BEGIN")
        cnx.execute("DELETE FROM categories")
        for table, colonnes in TABLES_COPIEES.items():
            if table not in tables_src:
                continue
            presentes = [c for c in colonnes if c in _colonnes(cnx, "src", table)]
            liste = ", ".join(presentes)
            cnx.execute(f"INSERT INTO main.{table} ({liste}) SELECT {liste} FROM src.{table}")

        # Utilisateurs → emprunteurs (mêmes identifiants) et comptes connectables
        col_u = set(_colonnes(cnx, "src", "utilisateurs"))
        cnx.execute("INSERT INTO main.emprunteurs (id, nom_complet, service, email, telephone, actif) "
                    "SELECT id, nom_complet, service, email, telephone, actif FROM src.utilisateurs")
        presentes = [c for c in COLONNES_MOUVEMENTS if c in _colonnes(cnx, "src", "mouvements")]
        liste = ", ".join(presentes)
        cnx.execute(f"INSERT INTO main.mouvements ({liste}, emprunteur_id) "
                    f"SELECT {liste}, utilisateur_id FROM src.mouvements")

        correspondance: dict[int, int] = {}  # id utilisateur GTV Stock → id compte
        champ_mdp = "doit_changer_mdp" if "doit_changer_mdp" in col_u else "0"
        connectables = cnx.execute(
            f"SELECT id, nom_complet, service, email, telephone, role, password_hash, actif, {champ_mdp} "
            "FROM src.utilisateurs WHERE peut_se_connecter = 1 AND email IS NOT NULL AND password_hash IS NOT NULL "
            "ORDER BY id").fetchall()
        rapport["compteurs_source"]["comptes_connectables"] = len(connectables)
        for uid, nom, service, email, tel, role, hachage, actif, doit_changer in connectables:
            email = str(email).strip().lower()
            if role not in ROLES:
                rapport["avertissements"].append(f"Compte {email} : rôle « {role} » non repris (emprunteur seulement).")
                continue
            existant = cnx.execute("SELECT id FROM auth.comptes WHERE lower(email) = ?", (email,)).fetchone()
            if existant is not None:
                correspondance[uid] = existant[0]
                rapport["avertissements"].append(
                    f"Compte {email} déjà présent dans GTV Gestion : conservé tel quel (droits et mot de passe actuels).")
                continue
            connu = any(verify_password(m, hachage) for m in MOTS_DE_PASSE_CONNUS)
            actif_final = bool(actif) and not connu
            motif = MOTIF_MDP_CONNU if connu else (None if actif else "Compte inactif dans GTV Stock.")
            curseur = cnx.execute(
                "INSERT INTO auth.comptes (email, nom_complet, service, telephone, password_hash, super_admin, actif, "
                "doit_changer_mdp, motif_desactivation, cree_le) VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?, ?)",
                (email, nom, service, tel, hachage, int(actif_final), int(bool(doit_changer) or connu), motif,
                 _maintenant_texte()))
            compte_id = int(curseur.lastrowid or 0)
            cnx.execute("INSERT INTO auth.roles_comptes (compte_id, secteur, role) VALUES (?, 'magasin', ?)",
                        (compte_id, ROLES[role]))
            correspondance[uid] = compte_id
            rapport["comptes_importes"].append(f"{email} ({ROLES[role]})")
            if connu:
                rapport["comptes_desactives"].append(email)
        for uid, compte_id in correspondance.items():
            cnx.execute("UPDATE main.emprunteurs SET compte_id = ? WHERE id = ?", (compte_id, uid))

        # Journal réparti entre les deux bases
        nb_journal = 0
        if "journal" in tables_src:
            for date_j, uid, unom, action, entite, eid, details in cnx.execute(
                "SELECT date, utilisateur_id, utilisateur_nom, action, entite, entite_id, details "
                "FROM src.journal ORDER BY id").fetchall():
                cible = "auth.journal" if action in ACTIONS_SECURITE else "main.journal"
                action = ACTIONS_RENOMMEES.get(action, action)
                cnx.execute(f"INSERT INTO {cible} (date, utilisateur_id, utilisateur_nom, action, entite, entite_id, "
                            "details) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (date_j, correspondance.get(uid) if uid is not None else None, unom, action, entite, eid,
                             details))
                nb_journal += 1
        details_import = json.dumps({"source": rapport["source"], "materiels": compteurs_src["materiels"],
                                     "mouvements": compteurs_src["mouvements"]}, ensure_ascii=False)
        cnx.execute("INSERT INTO main.journal (date, utilisateur_id, utilisateur_nom, action, entite, details) "
                    "VALUES (?, ?, ?, 'IMPORT_GTVSTOCK', 'import', ?)",
                    (_maintenant_texte(), operateur.id if operateur else None,
                     operateur.nom_complet if operateur else "Assistant d'installation", details_import))
        cnx.execute("COMMIT")
        cnx.execute("PRAGMA foreign_keys=ON")

        # ---------- Contrôles ----------
        orphelins = cnx.execute("PRAGMA main.foreign_key_check").fetchall()
        if orphelins:
            rapport["ecarts"].append(f"{len(orphelins)} référence(s) orpheline(s) dans les données reprises "
                                     f"(table {orphelins[0][0]}).")
        importes = {
            "categories": cnx.execute("SELECT COUNT(*) FROM main.categories").fetchone()[0],
            "materiels": cnx.execute("SELECT COUNT(*) FROM main.materiels").fetchone()[0],
            "emprunteurs": cnx.execute("SELECT COUNT(*) FROM main.emprunteurs").fetchone()[0],
            "mouvements": cnx.execute("SELECT COUNT(*) FROM main.mouvements").fetchone()[0],
            "inventaires": cnx.execute("SELECT COUNT(*) FROM main.inventaires").fetchone()[0],
            "journal": nb_journal,
            "comptes": len(rapport["comptes_importes"]),
        }
        rapport["compteurs_importes"].update(importes)
        for source_cle, cible_cle in (("categories", "categories"), ("materiels", "materiels"),
                                      ("utilisateurs", "emprunteurs"), ("mouvements", "mouvements"),
                                      ("inventaires", "inventaires"), ("journal", "journal")):
            if compteurs_src[source_cle] != importes[cible_cle]:
                rapport["ecarts"].append(f"{cible_cle} : {compteurs_src[source_cle]} dans GTV Stock, "
                                         f"{importes[cible_cle]} reprises.")
        avant = _mesures(cnx, "src", "utilisateurs", "utilisateur_id")
        apres = _mesures(cnx, "main", "emprunteurs", "emprunteur_id")
        libelles = {
            "references": "Références du matériel", "codes_barres": "Codes-barres",
            "prets_en_cours": "Prêts en cours", "materiels_en_pret": "Matériels en prêt",
            "valeur_achat": "Valeur d'achat totale", "mouvements_personnes": "Emprunteurs des mouvements",
            "personnes": "Emprunteurs",
        }
        for cle, libelle in libelles.items():
            if avant[cle] == apres[cle]:
                rapport["controles"].append(f"{libelle} identiques")
            else:
                rapport["ecarts"].append(f"{libelle} différents entre GTV Stock et l'import.")
        rapport["compteurs_source"]["prets_en_cours"] = avant["prets_en_cours"]
        rapport["compteurs_importes"]["prets_en_cours"] = apres["prets_en_cours"]
        rapport["compteurs_source"]["valeur_achat"] = int(avant["valeur_achat"])
        rapport["compteurs_importes"]["valeur_achat"] = int(apres["valeur_achat"])
        cnx.execute("DETACH DATABASE src")
        cnx.execute("DETACH DATABASE auth")
    except sqlite3.IntegrityError as exc:
        raise ErreurMetier(f"Données GTV Stock incohérentes, import refusé : {exc}.") from exc
    except sqlite3.DatabaseError as exc:
        raise ErreurMetier(f"Base GTV Stock illisible ou endommagée : {exc}.") from exc
    finally:
        cnx.close()


def _copier_photos(source_images: Path, preparation: Path, rapport: dict[str, Any]) -> None:
    cible = preparation / "files" / "magasin" / "photos"
    cible.mkdir(parents=True, exist_ok=True)
    if source_images.is_dir():
        shutil.copytree(source_images, cible, dirs_exist_ok=True)
    avant = _empreintes_photos(source_images)
    apres = _empreintes_photos(cible)
    rapport["compteurs_source"]["photos"] = len(avant)
    rapport["compteurs_importes"]["photos"] = len(apres)
    rapport["compteurs_source"]["taille_photos"] = sum(f.stat().st_size for f in source_images.rglob("*")
                                                       if f.is_file()) if source_images.is_dir() else 0
    rapport["compteurs_importes"]["taille_photos"] = sum(f.stat().st_size for f in cible.rglob("*") if f.is_file())
    if avant == apres:
        rapport["controles"].append(f"Photos identiques ({len(apres)}, empreintes SHA-256 vérifiées)")
    else:
        rapport["ecarts"].append("Photos : contenu différent entre GTV Stock et l'import.")


def _ecrire_rapport(rapport: dict[str, Any]) -> Path:
    horodatage = datetime.now(fuseau_local()).strftime("%Y%m%d_%H%M%S")
    dossier = dossier_logs()
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / f"migration_{horodatage}.json"
    n = 2
    while fichier.exists():
        fichier = dossier / f"migration_{horodatage}_{n}.json"
        n += 1
    fichier.write_text(json.dumps(rapport, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return fichier


def importer(source: Path, operateur: Operateur | None) -> RapportImport:
    """Importe GTV Stock depuis un dossier (contenant gtv_stock.db) ou une archive .zip de sauvegarde."""
    rapport: dict[str, Any] = {
        "source": str(source), "date": utcnow().isoformat(), "ok": False, "message": "",
        "compteurs_source": {}, "compteurs_importes": {}, "controles": [], "ecarts": [], "avertissements": [],
        "comptes_importes": [], "comptes_desactives": [],
    }
    with sauvegardes.Operation():
        if operateur is None:
            # Assistant de premier lancement (pas encore de compte) : l'installation a pu se
            # terminer pendant que ce gros fichier était reçu. /auth/installation prend le même
            # verrou, donc ce contrôle, exécuté après lui, voit son résultat à coup sûr.
            from app.auth.services import installation

            with AUTH.session() as db:
                if installation.est_installe(db):
                    raise ErreurMetier(
                        "L'application a été installée entre-temps : connectez-vous avec le compte "
                        "existant pour importer depuis Administration > Sauvegardes.", 409,
                    )
        else:
            # Import authentifié (Super Admin, Administration > Sauvegardes) : même raison, la
            # session a pu être révoquée pendant la réception du fichier.
            from app.core.deps import reverifier

            reverifier(operateur, "admin.sauvegardes")  # type: ignore[arg-type]
        if not magasin_vide():
            raise ErreurMetier("La base Magasin contient déjà du matériel, des mouvements ou des emprunteurs : "
                               "l'import de GTV Stock n'est possible que dans une base Magasin vide.", 409)
        preparation = Path(tempfile.mkdtemp(dir=get_data_dir(), prefix=".preparation_"))
        bascule_tentee = False
        try:
            copie = preparation / "source"
            if source.is_dir():
                if not (source / "gtv_stock.db").is_file():
                    raise ErreurMetier(f"Aucune base GTV Stock (gtv_stock.db) dans {source}.")
                rapport["avertissements"] += _copier_dossier(source, copie)
            else:
                rapport["avertissements"] += _extraire_zip(source, copie)
            source_db = copie / "gtv_stock.db"
            cnx = sqlite3.connect(source_db)
            try:
                integrite = [str(r[0]) for r in cnx.execute("PRAGMA integrity_check")]
                cnx.execute("PRAGMA wal_checkpoint(TRUNCATE)")  # intègre le journal WAL copié
            except sqlite3.DatabaseError as exc:
                raise ErreurMetier(f"Base GTV Stock illisible ou endommagée : {exc}.") from exc
            finally:
                cnx.close()
            if integrite != ["ok"]:
                raise ErreurMetier("Base GTV Stock endommagée : " + "; ".join(integrite[:3]))
            rapport["controles"].append("Intégrité de la base GTV Stock vérifiée (copie)")
            _construire(source_db, preparation, operateur, rapport)
            _copier_photos(copie / "images", preparation, rapport)
            shutil.rmtree(copie, ignore_errors=True)
            if rapport["ecarts"]:
                raise ErreurMetier("Import annulé : des écarts ont été détectés entre GTV Stock et les données "
                                   "préparées. Rien n'a été modifié. Détails dans le rapport.")
            bascule_tentee = True  # en cas d'échec, basculer() journalise lui-même
            with maintenance():
                rapport["controles"] += sauvegardes.basculer(
                    preparation, operateur, str(source), "IMPORT_GTVSTOCK",
                    {"materiels": rapport["compteurs_importes"].get("materiels"),
                     "comptes": len(rapport["comptes_importes"])})
            rapport["ok"] = True
            rapport["message"] = ("Import réussi. Les données de GTV Stock sont reprises et contrôlées. "
                                  "Toutes les sessions ont été fermées.")
        except ErreurMetier as exc:
            rapport["message"] = exc.message
            fichier = _ecrire_rapport(rapport)
            logger.warning("Import GTV Stock refusé : %s (rapport %s)", exc.message, fichier.name)
            if not bascule_tentee:
                with AUTH.session() as db:
                    journaliser_securite(db, operateur, "IMPORT_GTVSTOCK_ECHEC", "import", None,
                                         {"source": str(source), "erreur": exc.message[:300]},
                                         nom=operateur.nom_complet if operateur else "Assistant d'installation")
                    db.commit()
            exc.message = f"{exc.message} (rapport : {fichier.name})"
            raise
        finally:
            shutil.rmtree(preparation, ignore_errors=True)
    fichier = _ecrire_rapport(rapport)
    rapport["fichier_rapport"] = fichier.name
    logger.info("Import GTV Stock réussi depuis %s (rapport %s).", source, fichier.name)
    return RapportImport(**rapport)
