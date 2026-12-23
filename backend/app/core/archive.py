"""Archive ZIP d'exports (« Tout exporter ») : fichiers produits en mémoire, sommaire LISEZMOI.txt en tête."""
from __future__ import annotations

import io
import zipfile
from collections.abc import Sequence

from app import __version__
from app.config import APP_NAME
from app.core.pdf import maintenant_local

MIME_ZIP = "application/zip"

Fichier = tuple[str, bytes]


def zipper(titre: str, fichiers: Sequence[Fichier], *, auteur: str | None = None) -> bytes:
    """Assemble les fichiers (chemin relatif, octets) dans un ZIP compressé avec un sommaire."""
    edition = maintenant_local()
    lignes = [
        f"{APP_NAME} {__version__} : {titre}",
        f"Édité le {edition:%d/%m/%Y à %H:%M}" + (f" par {auteur}" if auteur else ""),
        "Document interne de Gabon Télévision.",
        "",
        f"Contenu ({len(fichiers)} fichiers) :",
        *(f"  {nom}  ({len(octets) / 1024:.0f} Ko)" for nom, octets in fichiers),
        "",
    ]
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        # Sommaire en CRLF et avec BOM : lisible tel quel dans le Bloc-notes de Windows
        zf.writestr("LISEZMOI.txt", "\ufeff" + "\r\n".join(lignes))
        for nom, octets in fichiers:
            zf.writestr(nom, octets)
    return tampon.getvalue()
