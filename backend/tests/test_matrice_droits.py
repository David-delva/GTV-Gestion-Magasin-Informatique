"""Matrice des droits : chaque route de l'API est protégée par une permission vérifiée côté serveur.

Le test parcourt toutes les routes de l'application, vérifie que chacune déclare une permission (sauf la
courte liste des routes publiques ou ouvertes à tout compte connecté), puis l'appelle avec chaque profil :
403 si le profil n'a pas la permission, jamais 403 sinon, 401 sans jeton.
"""
from __future__ import annotations

import re
from collections.abc import Iterator

from fastapi.routing import APIRoute

from app.core.permissions import PERMISSIONS, permissions_de
from tests.conftest import ADMIN_EMAIL, ADMIN_MDP, PROFILS, entete_profil, login

PUBLIQUES = {
    ("GET", "/api/health"),
    ("GET", "/api/auth/etat-installation"),
    ("POST", "/api/auth/installation"),
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/recuperation"),
    # Assistant : refusé (409) dès qu'un Super Admin existe
    ("POST", "/api/auth/installation/import-gtvstock"),
    ("POST", "/api/auth/installation/import-gtvstock-fichier"),
}
# Ouvertes à tout compte connecté (son propre compte, la version) ; le code de récupération vérifie
# lui-même le profil Super Admin.
CONNECTE = {
    ("GET", "/api/auth/me"),
    ("POST", "/api/auth/logout"),
    ("POST", "/api/auth/activite"),
    ("PUT", "/api/auth/mot-de-passe"),
    ("POST", "/api/auth/code-recuperation"),
    ("GET", "/api/a-propos"),
    # Résultats filtrés selon les droits du compte (vérifié par tests/test_recherche_globale.py)
    ("GET", "/api/recherche"),
}


def _permissions_dependances(dependant) -> set[str]:  # type: ignore[no-untyped-def]
    trouvees: set[str] = set()
    for sous in dependant.dependencies:
        permission = getattr(sous.call, "permission", None)
        if permission:
            trouvees.add(permission)
        trouvees |= _permissions_dependances(sous)
    return trouvees


def _routes(app) -> Iterator[tuple[str, str, set[str]]]:  # type: ignore[no-untyped-def]
    def parcourir(routes, prefixe: str, deps_parentes: list) -> Iterator[tuple[str, str, set[str]]]:  # type: ignore[no-untyped-def]
        for route in routes:
            if isinstance(route, APIRoute):
                perms = _permissions_dependances(route.dependant)
                for dep in deps_parentes:
                    if getattr(dep.dependency, "permission", None):
                        perms.add(dep.dependency.permission)
                for methode in route.methods:
                    yield methode, prefixe + route.path, perms
            elif hasattr(route, "original_router"):
                contexte = route.include_context
                yield from parcourir(route.original_router.routes, prefixe + contexte.prefix,
                                     deps_parentes + list(contexte.dependencies))

    yield from parcourir(app.routes, "", [])


def _toutes(client) -> list[tuple[str, str, set[str]]]:  # type: ignore[no-untyped-def]
    routes = [(m, p, perms) for m, p, perms in _routes(client.app) if p.startswith("/api") and m != "HEAD"]
    routes = [r for r in routes if "{chemin" not in r[1] and r[1] != "/api/{reste:path}"]
    return sorted(routes)


def _url(chemin: str) -> str:
    chemin = chemin.replace("{entite}", "equipements")
    return re.sub(r"\{[^}]+\}", "999999", chemin)


def test_chaque_route_declare_une_permission(client):
    routes = _toutes(client)
    assert len(routes) > 80
    sans = [(m, p) for m, p, perms in routes if not perms and (m, p) not in PUBLIQUES | CONNECTE]
    assert sans == [], f"Routes sans permission : {sans}"
    inconnues = {perm for _, _, perms in routes for p in perms for perm in p.split("|") if perm not in PERMISSIONS}
    assert inconnues == set()
    # Les listes d'exception ne contiennent que des routes qui existent
    existantes = {(m, p) for m, p, _ in routes}
    assert (PUBLIQUES | CONNECTE) <= existantes


def test_sans_jeton_401(client):
    for methode, chemin, _ in _toutes(client):
        if (methode, chemin) in PUBLIQUES:
            continue
        r = client.request(methode, _url(chemin), json={})
        assert r.status_code == 401, (methode, chemin, r.status_code)


def test_matrice_par_profil(client):
    profils: dict[str, tuple[dict[str, str], frozenset[str]]] = {
        "super_admin": (login(client, ADMIN_EMAIL, ADMIN_MDP), permissions_de(True, {})),
    }
    for nom, profil in PROFILS.items():
        if nom in ("admin", "aucun"):
            continue
        profils[nom] = (entete_profil(client, nom), permissions_de(False, profil["roles"]))
    ecarts = []
    for methode, chemin, perms in _toutes(client):
        if not perms or (methode, chemin) == ("POST", "/api/auth/logout"):
            continue
        for nom, (entetes, accordees) in profils.items():
            autorise = all(any(p in accordees for p in perm.split("|")) for perm in perms)
            r = client.request(methode, _url(chemin), json={}, headers=entetes)
            if autorise == (r.status_code == 403):
                ecarts.append((nom, methode, chemin, r.status_code, sorted(perms)))
    assert ecarts == []


def test_mot_de_passe_a_changer_bloque_toutes_les_routes(client, creer_compte):
    creer_compte("nouveau@test.ga", "admin_magasin", doit_changer_mdp=True)
    h = login(client, "nouveau@test.ga", "Secret@2026")
    for methode, chemin, perms in _toutes(client):
        if perms:
            assert client.request(methode, _url(chemin), json={}, headers=h).status_code == 403, chemin
