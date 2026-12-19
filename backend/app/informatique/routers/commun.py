"""Outils des routeurs Informatique : lecture d'un corps binaire borné, réponse fichier."""
from __future__ import annotations

from urllib.parse import quote

from fastapi import Request, Response

from app.core.errors import ErreurMetier


async def lire_corps(request: Request, taille_max: int, message: str) -> bytes:
    longueur = request.headers.get("content-length")
    if longueur and longueur.isdigit() and int(longueur) > taille_max:
        raise ErreurMetier(message, 413)
    donnees = bytearray()
    async for morceau in request.stream():
        donnees.extend(morceau)
        if len(donnees) > taille_max:
            raise ErreurMetier(message, 413)
    return bytes(donnees)


def piece(contenu: bytes, media_type: str, nom: str, en_ligne: bool = False) -> Response:
    nom_ascii = nom.encode("ascii", "replace").decode("ascii").replace('"', "'")
    mode = "inline" if en_ligne else "attachment"
    return Response(content=contenu, media_type=media_type, headers={
        "Content-Disposition": f"{mode}; filename=\"{nom_ascii}\"; filename*=UTF-8''{quote(nom)}",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    })
