"""Hachage des mots de passe (bcrypt, sel aléatoire) et jetons de session opaques."""
from __future__ import annotations

import hashlib
import secrets

import bcrypt

from app.config import get_settings

BCRYPT_MAX_BYTES = 72


def hash_password(mot_de_passe: str) -> str:
    sel = bcrypt.gensalt(rounds=get_settings().bcrypt_rounds)
    return bcrypt.hashpw(mot_de_passe.encode("utf-8"), sel).decode("utf-8")


def verify_password(mot_de_passe: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    donnees = mot_de_passe.encode("utf-8")
    if len(donnees) > BCRYPT_MAX_BYTES:
        return False
    try:
        return bcrypt.checkpw(donnees, password_hash.encode("utf-8"))
    except ValueError:
        return False


# Hachage de référence utilisé quand il n'y a pas de compte ou code éligible, pour que le rejet
# coûte le même temps bcrypt qu'une vérification réelle (sinon le délai de réponse révèle si le
# compte ou le code existe).
HACHAGE_FICTIF = hash_password("mot-de-passe-fictif-delai-constant")


def nouveau_jeton() -> str:
    """Jeton de session aléatoire (256 bits) remis au client ; seule son empreinte est stockée."""
    return secrets.token_urlsafe(32)


def empreinte_jeton(jeton: str) -> str:
    return hashlib.sha256(jeton.encode("utf-8")).hexdigest()


ALPHABET_CODE = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sans 0/O ni 1/I


def nouveau_code_recuperation() -> str:
    """Code de récupération administrateur, format XXXX-XXXX-XXXX-XXXX (80 bits)."""
    caracteres = "".join(secrets.choice(ALPHABET_CODE) for _ in range(16))
    return "-".join(caracteres[i:i + 4] for i in range(0, 16, 4))


def normaliser_code(code: str) -> str:
    brut = "".join(c for c in code.upper() if c.isalnum())
    return "-".join(brut[i:i + 4] for i in range(0, len(brut), 4))


def verifier_politique(mot_de_passe: str) -> str | None:
    """Message d'erreur si le mot de passe est trop faible, None s'il est accepté."""
    if len(mot_de_passe) < 8:
        return "Le mot de passe doit contenir au moins 8 caractères."
    if len(mot_de_passe.encode("utf-8")) > BCRYPT_MAX_BYTES:
        return "Le mot de passe est trop long (72 octets maximum)."
    if not any(c.isalpha() for c in mot_de_passe) or not any(c.isdigit() for c in mot_de_passe):
        return "Le mot de passe doit contenir au moins une lettre et un chiffre."
    return None
