"""Socle commun aux quatre bases SQLite (Auth, Magasin, Informatique, RH).

Chaque base a son fichier, son moteur, ses sessions, sa métadonnée SQLAlchemy et ses migrations
versionnées. Aucune base ne référence les tables d'une autre (pas d'ATTACH, pas de clé étrangère
croisée) : le Super Admin passe par les services de chaque secteur.
"""
from __future__ import annotations

import importlib
import logging
import sqlite3
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import Connection, DateTime, Engine, MetaData, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from app.config import chemin_base

logger = logging.getLogger("gtvgestion")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator[datetime]):
    """Stocke des dates UTC naïves dans SQLite et les restitue avec le fuseau UTC."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: object) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: object) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc)


def activer_pragmas(dbapi_connection: object, connection_record: object) -> None:
    curseur = dbapi_connection.cursor()  # type: ignore[attr-defined]
    curseur.execute("PRAGMA foreign_keys=ON")
    curseur.execute("PRAGMA busy_timeout=5000")
    # WAL : lectures pendant les écritures. FULL : une transaction validée survit à une coupure.
    curseur.execute("PRAGMA journal_mode=WAL")
    curseur.execute("PRAGMA synchronous=FULL")
    curseur.close()


Migration = Callable[[Connection], None]

# Pendant une restauration ou un import, les bases sont fermées et leurs fichiers remplacés :
# seules les opérations du fil d'exécution qui mène la maintenance peuvent les rouvrir.
_MAINTENANCE = threading.Event()
_FIL_MAINTENANCE = threading.local()


class EnMaintenance(Exception):
    """Les bases sont momentanément indisponibles (restauration ou import en cours)."""


class maintenance:  # noqa: N801  (gestionnaire de contexte)
    def __enter__(self) -> None:
        _MAINTENANCE.set()
        _FIL_MAINTENANCE.actif = True

    def __exit__(self, *exc: object) -> None:
        _FIL_MAINTENANCE.actif = False
        _MAINTENANCE.clear()


def en_maintenance() -> bool:
    return _MAINTENANCE.is_set() and not getattr(_FIL_MAINTENANCE, "actif", False)


class ErreurBase(Exception):
    """Base absente, verrouillée, endommagée ou plus récente que l'application."""

    def __init__(self, base: str, message: str) -> None:
        super().__init__(f"{base} : {message}")
        self.base = base
        self.message = message


@dataclass
class BaseDonnees:
    """Une base SQLite : moteur paresseux, fabrique de sessions, schéma versionné."""

    nom: str
    libelle: str
    metadata: MetaData
    module_modeles: str = ""
    version: int = 1
    # migrations[n] fait passer le schéma de la version n-1 à n (n >= 2)
    migrations: dict[int, Migration] = field(default_factory=dict)
    apres_init: Callable[[Session], None] | None = None
    _engine: Engine | None = field(default=None, init=False, repr=False)
    fabrique: sessionmaker[Session] = field(
        default_factory=lambda: sessionmaker(autoflush=False, expire_on_commit=False), init=False
    )

    @property
    def chemin(self) -> Path:
        return chemin_base(self.nom)

    def engine(self) -> Engine:
        if en_maintenance():
            raise EnMaintenance()
        if self._engine is None:
            moteur = create_engine(
                f"sqlite:///{self.chemin.as_posix()}",
                connect_args={"check_same_thread": False},
            )
            event.listen(moteur, "connect", activer_pragmas)
            self.fabrique.configure(bind=moteur)
            self._engine = moteur
        return self._engine

    def session(self) -> Session:
        self.engine()
        return self.fabrique()

    def get_db(self) -> Iterator[Session]:
        db = self.session()
        try:
            yield db
        finally:
            db.close()

    def fermer(self) -> None:
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None

    # ---------- Schéma ----------
    def version_actuelle(self, cnx: Connection) -> int:
        cnx.execute(text(
            "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL, applique_le TEXT NOT NULL)"
        ))
        valeur = cnx.execute(text("SELECT MAX(version) FROM schema_version")).scalar()
        return int(valeur or 0)

    def initialiser(self) -> None:
        """Crée les tables, applique les migrations manquantes, puis le seed de la base."""
        if self.module_modeles:
            importlib.import_module(self.module_modeles)
        moteur = self.engine()
        with moteur.begin() as cnx:
            courante = self.version_actuelle(cnx)
            if courante > self.version:
                raise ErreurBase(
                    self.libelle,
                    f"schéma en version {courante}, plus récent que l'application (version {self.version}). "
                    "Installez la dernière version de GTV Gestion.",
                )
            nouvelle = courante == 0 and not _a_des_tables_metier(cnx)
            self.metadata.create_all(cnx)
            if nouvelle:
                _noter_version(cnx, self.version)
            else:
                for cible in range(max(courante, 1) + 1, self.version + 1):
                    migration = self.migrations.get(cible)
                    if migration is not None:
                        logger.info("Base %s : migration vers la version %s.", self.nom, cible)
                        migration(cnx)
                    _noter_version(cnx, cible)
                if courante == 0:
                    _noter_version(cnx, self.version)
        if self.apres_init is not None:
            with self.session() as db:
                self.apres_init(db)

    def controler(self, complet: bool = False) -> list[str]:
        """Contrôle d'intégrité (quick_check ou integrity_check) et des clés étrangères."""
        problemes: list[str] = []
        with self.engine().connect() as cnx:
            pragma = "integrity_check" if complet else "quick_check"
            resultats = [str(r[0]) for r in cnx.execute(text(f"PRAGMA {pragma}"))]
            if resultats != ["ok"]:
                problemes.extend(resultats[:5])
            orphelins = list(cnx.execute(text("PRAGMA foreign_key_check")))
            if orphelins:
                problemes.append(f"{len(orphelins)} référence(s) orpheline(s) (table {orphelins[0][0]}).")
        return problemes


def _a_des_tables_metier(cnx: Connection) -> bool:
    noms = {r[0] for r in cnx.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))}
    return bool(noms - {"schema_version", "sqlite_sequence"})


def _noter_version(cnx: Connection, version: int) -> None:
    cnx.execute(
        text("INSERT INTO schema_version (version, applique_le) VALUES (:v, :d)"),
        {"v": version, "d": utcnow().isoformat()},
    )


def controler_fichier(chemin: Path, libelle: str) -> list[str]:
    """Contrôle complet d'un fichier SQLite isolé (archive de sauvegarde, import) sans moteur partagé."""
    if not chemin.is_file():
        return [f"{libelle} : fichier absent."]
    try:
        cnx = sqlite3.connect(f"file:{chemin.as_posix()}?mode=ro", uri=True)
    except sqlite3.Error as exc:
        return [f"{libelle} : {exc}"]
    try:
        resultats = [str(r[0]) for r in cnx.execute("PRAGMA integrity_check")]
        if resultats != ["ok"]:
            return [f"{libelle} : {r}" for r in resultats[:5]]
    except sqlite3.DatabaseError as exc:
        return [f"{libelle} : fichier endommagé ou non SQLite ({exc})."]
    finally:
        cnx.close()
    return []


def version_schema_fichier(chemin: Path) -> int:
    cnx = sqlite3.connect(f"file:{chemin.as_posix()}?mode=ro", uri=True)
    try:
        existe = cnx.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_version'").fetchone()
        if not existe:
            return 0
        return int(cnx.execute("SELECT MAX(version) FROM schema_version").fetchone()[0] or 0)
    finally:
        cnx.close()
