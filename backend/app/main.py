"""Application FastAPI : API sous /api + frontend React compilé (si présent).

    /api/auth/...            connexion, session, installation, récupération
    /api/admin/...           Super Admin : comptes, rôles, paramètres, journaux, sauvegardes
    /api/magasin/...         secteur Magasin
    /api/informatique/...    secteur Informatique
    /api/rh/...              secteur Ressources humaines
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path, PurePosixPath, PureWindowsPath

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.config import (
    APP_NAME,
    creer_arborescence,
    frontend_dist_dir,
    get_settings,
    is_frozen,
    proteger_dossier_donnees,
)
from app.core.errors import installer_gestionnaires

logger = logging.getLogger("gtvgestion")


def dev_active() -> bool:
    return not is_frozen() or get_settings().dev


DELAI_PREMIERE_SAUVEGARDE = 20  # secondes : ne pas ralentir le démarrage
INTERVALLE_VERIFICATION = 3600  # secondes


async def _sauvegardes_automatiques() -> None:
    """Sauvegarde automatique selon les paramètres (vérification toutes les heures)."""
    from app.admin.services import sauvegardes as svc_sauvegardes

    await asyncio.sleep(DELAI_PREMIERE_SAUVEGARDE)
    while True:
        try:
            await asyncio.to_thread(svc_sauvegardes.sauvegarde_auto_si_necessaire)
        except Exception:
            logger.exception("Échec de la sauvegarde automatique.")
        await asyncio.sleep(INTERVALLE_VERIFICATION)


def demarrer_donnees() -> None:
    """Crée l'arborescence locale, protège le dossier et initialise les bases."""
    from app.admin.services.sauvegardes import reprendre_bascule_interrompue
    from app.auth.services import horloge
    from app.bases.registre import AUTH, initialiser_tout

    # Une restauration ou un import coupé en plein remplacement est annulé avant toute ouverture des bases.
    reprendre_bascule_interrompue()
    creer_arborescence()
    proteger_dossier_donnees()
    initialiser_tout()
    with AUTH.session() as db:
        horloge.verifier(db)


def expliquer_erreur_base(exc: BaseException) -> str:
    """Message compréhensible pour l'écran d'erreur du démarrage."""
    texte = str(exc)
    bas = texte.lower()
    if "locked" in bas or "verrouill" in bas or isinstance(exc, PermissionError):
        return (f"{texte}. Le fichier est verrouillé : un autre programme l'utilise (copie en cours, antivirus, "
                "synchronisation OneDrive). Attendez quelques instants puis relancez GTV Gestion.")
    if "not a database" in bas or "malformed" in bas or "corrupt" in bas or "disk image" in bas:
        return f"{texte}. Le fichier est endommagé : restaurez la dernière sauvegarde."
    return texte


def diagnostic_demarrage() -> list[str]:
    """Contrôles faits avant d'ouvrir la fenêtre. Liste vide : toutes les bases sont utilisables.

    Les bases sont refermées à la fin : le serveur les rouvre à son démarrage.
    """
    from app.bases import ErreurBase
    from app.bases.registre import controler_tout, fermer_tout, fichiers_absents

    problemes = [f"{libelle} : fichier absent (effacé ou déplacé). Restaurez la dernière sauvegarde."
                 for libelle in fichiers_absents()]
    if problemes:
        return problemes
    try:
        demarrer_donnees()
        problemes = [expliquer_erreur_base(Exception(p)) for p in controler_tout()]
    except ErreurBase as exc:
        problemes = [expliquer_erreur_base(exc)]
    except Exception as exc:  # sqlite3 / SQLAlchemy / OSError : fichier illisible
        logger.exception("Contrôle des bases au démarrage en échec.")
        problemes = [expliquer_erreur_base(getattr(exc, "orig", None) or exc)]
    finally:
        fermer_tout()
    return problemes


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    demarrer_donnees()
    tache = asyncio.create_task(_sauvegardes_automatiques()) if get_settings().auto_sauvegarde else None
    yield
    if tache is not None:
        tache.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await tache


# Noms d'hôte acceptés dans l'en-tête Host. Le serveur n'écoute que sur 127.0.0.1 : refuser tout autre nom
# bloque le DNS rebinding (une page web qui fait pointer son propre domaine vers 127.0.0.1).
HOTES_AUTORISES = ["127.0.0.1", "localhost"]


def chemin_statique_sur(chemin: str) -> bool:
    """Vrai si `chemin` est un chemin relatif simple, sans risque à joindre au dossier du frontend.

    Refusé AVANT tout accès disque : un chemin absolu, UNC (\\\\hote\\partage), avec lecteur (C:) ou avec
    « .. » remplacerait ou quitterait la racine. Sous Windows, Path.resolve() sur un chemin UNC ouvre une
    connexion SMB et envoie le hash NTLM de l'utilisateur à l'hôte distant.
    """
    if not chemin or "\\" in chemin or ":" in chemin or "\x00" in chemin:
        return False
    if PurePosixPath(chemin).is_absolute() or PureWindowsPath(chemin).anchor:
        return False
    return ".." not in PurePosixPath(chemin).parts


def _monter_frontend(app: FastAPI, dist: Path) -> None:
    index = dist / "index.html"
    if not index.is_file():
        logger.info("Frontend non compilé (%s absent) : API seule.", index)
        return
    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")
    racine = dist.resolve()

    @app.get("/{chemin:path}", include_in_schema=False)
    def spa(chemin: str) -> FileResponse:
        if chemin == "api" or chemin.startswith("api/"):
            raise HTTPException(status_code=404, detail="Ressource introuvable.")
        if chemin_statique_sur(chemin):
            fichier = (racine / chemin).resolve()
            if fichier.is_relative_to(racine) and fichier.is_file():
                return FileResponse(fichier)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


def create_app() -> FastAPI:
    app = FastAPI(
        title=APP_NAME,
        lifespan=lifespan,
        docs_url="/api/docs" if dev_active() else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if dev_active() else None,
    )
    installer_gestionnaires(app)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=HOTES_AUTORISES)
    from app.admin.routers import a_propos, health
    from app.auth.routers import auth, comptes
    from app.magasin.routers import (
        categories,
        emprunteurs,
        exports,
        images,
        inventaires,
        journal,
        materiels,
        mouvements,
        reservations,
        stats,
    )

    app.include_router(health.router, prefix="/api")
    app.include_router(a_propos.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(comptes.router, prefix="/api")
    for module in (categories, materiels, images, mouvements, reservations, emprunteurs, stats, journal, exports,
                   inventaires):
        app.include_router(module.router, prefix="/api/magasin")
    from app.admin.routers import tous as admin_tous
    from app.informatique.routers import tous as informatique_tous
    from app.rh.routers import tous as rh_tous

    for routeur in informatique_tous.ROUTEURS:
        app.include_router(routeur, prefix="/api/informatique")
    for routeur in rh_tous.ROUTEURS:
        app.include_router(routeur, prefix="/api/rh")
    for routeur in admin_tous.ROUTEURS:
        app.include_router(routeur, prefix="/api/admin")
    for routeur in admin_tous.ROUTEURS_API:
        app.include_router(routeur, prefix="/api")
    if dev_active():
        from app.admin.routers import dev

        app.include_router(dev.router, prefix="/api")

    @app.api_route(
        "/api/{reste:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        include_in_schema=False,
    )
    def api_inconnue(reste: str) -> None:
        raise HTTPException(status_code=404, detail="Ressource introuvable.")

    _monter_frontend(app, frontend_dist_dir())
    return app


app = create_app()
