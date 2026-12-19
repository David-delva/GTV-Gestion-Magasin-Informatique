"""Erreurs métier et gestionnaires d'exceptions renvoyant { detail: "message FR" }."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException


logger = logging.getLogger("gtvgestion")


class ErreurMetier(Exception):
    """Erreur fonctionnelle levée par les services (règle métier non respectée)."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class Introuvable(ErreurMetier):
    def __init__(self, message: str = "Ressource introuvable.") -> None:
        super().__init__(message, 404)


MESSAGES_HTTP_FR: dict[int, str] = {
    401: "Authentification requise.",
    403: "Accès refusé : droits insuffisants.",
    404: "Ressource introuvable.",
    405: "Méthode non autorisée.",
}

DETAILS_ANGLAIS = {
    "Not Found",
    "Method Not Allowed",
    "Not authenticated",
    "Unauthorized",
    "Forbidden",
    "Internal Server Error",
}

TYPES_VALIDATION_FR: dict[str, str] = {
    "missing": "champ obligatoire",
    "string_too_short": "valeur trop courte",
    "string_too_long": "valeur trop longue",
    "int_parsing": "nombre entier attendu",
    "int_type": "nombre entier attendu",
    "int_from_float": "nombre entier attendu",
    "float_parsing": "nombre attendu",
    "bool_parsing": "valeur booléenne attendue",
    "date_parsing": "date invalide",
    "date_from_datetime_parsing": "date invalide",
    "datetime_parsing": "date et heure invalides",
    "datetime_from_date_parsing": "date et heure invalides",
    "greater_than_equal": "valeur trop petite",
    "greater_than": "valeur trop petite",
    "less_than_equal": "valeur trop grande",
    "literal_error": "valeur non autorisée",
    "enum": "valeur non autorisée",
    "json_invalid": "JSON invalide",
    "model_attributes_type": "objet attendu",
    "dict_type": "objet attendu",
    "string_type": "texte attendu",
}


def _message_validation(exc: RequestValidationError) -> str:
    erreurs = exc.errors()
    if not erreurs:
        return "Données invalides."
    err = erreurs[0]
    champ = ".".join(str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path"))
    type_err = str(err.get("type", ""))
    if type_err == "value_error":
        # Message FR fourni par nos validateurs : « Value error, <message> »
        message = str(err.get("msg", "")).removeprefix("Value error, ")
        return message
    message = TYPES_VALIDATION_FR.get(type_err, "valeur invalide")
    return f"Données invalides : {champ}, {message}." if champ else f"Données invalides : {message}."


def installer_gestionnaires(app: FastAPI) -> None:
    @app.exception_handler(ErreurMetier)
    async def _erreur_metier(_: Request, exc: ErreurMetier) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": _message_validation(exc)})

    from app.bases import EnMaintenance, ErreurBase

    @app.exception_handler(EnMaintenance)
    async def _maintenance(_: Request, exc: EnMaintenance) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"detail": "Restauration ou import en cours : réessayez dans quelques instants."},
        )

    @app.exception_handler(ErreurBase)
    async def _erreur_base(_: Request, exc: ErreurBase) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.exception_handler(OperationalError)
    async def _base_indisponible(_: Request, exc: OperationalError) -> JSONResponse:
        message = str(exc.orig) if exc.orig is not None else str(exc)
        if "locked" in message or "busy" in message:
            return JSONResponse(
                status_code=503,
                content={"detail": "Base de données occupée par une autre opération. Réessayez dans un instant."},
            )
        logger.exception("Erreur de base de données.")
        return JSONResponse(
            status_code=500,
            content={"detail": "Erreur d'accès aux données. Consultez le journal technique (À propos)."},
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        detail = exc.detail
        # Les messages par défaut de Starlette sont en anglais : on les traduit.
        if not isinstance(detail, str) or detail in DETAILS_ANGLAIS:
            detail = MESSAGES_HTTP_FR.get(exc.status_code, "Erreur.")
        return JSONResponse(status_code=exc.status_code, content={"detail": detail}, headers=exc.headers)
