"""Documents joints (Informatique, RH) : le type réel est contrôlé par le contenu, jamais par l'extension."""
from __future__ import annotations

import io
import re
import zipfile

TAILLE_MAX = 10 * 1024 * 1024  # 10 Mo par fichier
TYPES_MIME = {
    "pdf": "application/pdf",
    "jpg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "txt": "text/plain; charset=utf-8",
    "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
NOM_FICHIER = re.compile(r"^[0-9a-f]{32}\.(pdf|jpg|png|webp|txt|doc|docx|xlsx)$")


# Ancien Word (.doc) : conteneur OLE2 contenant un flux « WordDocument » (nom stocké en UTF-16)
SIGNATURE_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
FLUX_WORD = "WordDocument".encode("utf-16-le")


def detecter_format(donnees: bytes) -> str | None:
    if donnees.startswith(b"%PDF-"):
        return "pdf"
    if donnees.startswith(SIGNATURE_OLE):
        return "doc" if FLUX_WORD in donnees else None
    if donnees.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if donnees.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(donnees) >= 12 and donnees[:4] == b"RIFF" and donnees[8:12] == b"WEBP":
        return "webp"
    if donnees.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(donnees)) as archive:
                noms = set(archive.namelist())
        except zipfile.BadZipFile:
            return None
        if "[Content_Types].xml" in noms:
            if any(n.startswith("word/") for n in noms):
                return "docx"
            if any(n.startswith("xl/") for n in noms):
                return "xlsx"
        return None
    if b"\x00" not in donnees:
        try:
            donnees.decode("utf-8")
        except UnicodeDecodeError:
            return None
        return "txt"
    return None


# Extensions acceptées comme correspondant déjà au format détecté (pas de doublon ajouté)
EXTENSIONS_EQUIVALENTES = {"jpg": {"jpg", "jpeg"}}


def nom_affiche(nom: str | None, fmt: str) -> str:
    """Nom d'origine débarrassé des caractères interdits (affiché et proposé au téléchargement).

    L'extension finale doit toujours correspondre au format réel détecté dans le contenu (fmt) :
    sinon un .bat ou .vbs téléversé comme texte serait proposé au téléchargement sous ce nom, et
    Windows l'exécuterait au double-clic au lieu de l'ouvrir comme texte.
    """
    nom = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", "_", (nom or "").strip())[:150].rstrip(" .")
    if not nom:
        return f"document.{fmt}"
    extensions_ok = {fmt, *EXTENSIONS_EQUIVALENTES.get(fmt, set())}
    extension_actuelle = nom.rsplit(".", 1)[-1].lower() if "." in nom else ""
    if extension_actuelle not in extensions_ok:
        nom = f"{nom}.{fmt}"
    return nom
