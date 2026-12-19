"""Génère frontend/src/types/api.gen.ts à partir du schéma OpenAPI du backend.

Usage (depuis backend) : .venv\\Scripts\\python.exe -I outils\\generer_types_ts.py
Les types TypeScript restent ainsi alignés sur les modèles Pydantic. Ne modifiez pas le fichier généré.
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

BACKEND = Path(__file__).resolve().parents[1]
SORTIE = BACKEND.parent / "frontend" / "src" / "types" / "api.gen.ts"


def nom_type(ref: str) -> str:
    """`app__magasin__schemas__MouvementOut` devient `MagasinMouvementOut` ; `Page_X_` devient `Page<X>`."""
    nom = ref.split("/")[-1]
    m = re.match(r"^app__(\w+?)__schemas__(.+)$", nom)
    if m:
        module, reste = m.groups()
        if module == "core" and reste.startswith("Page_"):
            return reste  # résolu plus bas par la forme générique
        nom = module.capitalize() + reste
    return nom


def references(objet: Any) -> set[str]:
    """Noms des schémas cités (directement) dans un fragment OpenAPI."""
    trouves: set[str] = set()
    if isinstance(objet, dict):
        if isinstance(objet.get("$ref"), str):
            trouves.add(objet["$ref"].split("/")[-1])
        for valeur in objet.values():
            trouves |= references(valeur)
    elif isinstance(objet, list):
        for valeur in objet:
            trouves |= references(valeur)
    return trouves


def schemas_de_reponse(spec: dict[str, Any]) -> set[str]:
    """Schémas atteints depuis les réponses : FastAPI y sérialise toujours chaque champ (valeurs par défaut comprises)."""
    schemas = spec["components"]["schemas"]
    a_voir = set()
    for operations in spec["paths"].values():
        for operation in operations.values():
            a_voir |= references(operation.get("responses", {}))
    vus: set[str] = set()
    while a_voir:
        nom = a_voir.pop()
        if nom in vus or nom not in schemas:
            continue
        vus.add(nom)
        a_voir |= references(schemas[nom])
    return vus - {"HTTPValidationError", "ValidationError"}


class Generateur:
    def __init__(self, schemas: dict[str, Any], reponses: set[str] | None = None) -> None:
        self.schemas = schemas
        self.reponses = reponses or set()

    def page(self, nom: str, schema: dict[str, Any]) -> str | None:
        """Les modèles `Page[...]` deviennent `Page<T>` (un seul générique déclaré)."""
        if not (nom.startswith("Page_") or "__Page_" in nom):
            return None
        items = schema.get("properties", {}).get("items", {})
        return f"Page<{self.ts(items.get('items', {}))}>"

    def ts(self, s: dict[str, Any]) -> str:
        if "$ref" in s:
            cible = s["$ref"].split("/")[-1]
            page = self.page(cible, self.schemas.get(cible, {}))
            return page or nom_type(cible)
        if "anyOf" in s:
            parties = [self.ts(x) for x in s["anyOf"]]
            return " | ".join(dict.fromkeys(parties))
        if "enum" in s:
            return " | ".join(f'"{v}"' if isinstance(v, str) else str(v) for v in s["enum"])
        if "const" in s:
            return f'"{s["const"]}"'
        t = s.get("type")
        if t == "null":
            return "null"
        if t in ("integer", "number"):
            return "number"
        if t == "string":
            return "string"
        if t == "boolean":
            return "boolean"
        if t == "array":
            interne = self.ts(s.get("items", {}))
            return f"({interne})[]" if "|" in interne else f"{interne}[]"
        if t == "object":
            add = s.get("additionalProperties")
            if isinstance(add, dict) and add:
                return f"Record<string, {self.ts(add)}>"
            if s.get("properties"):
                return "{ " + "; ".join(f"{k}: {self.ts(v)}" for k, v in s["properties"].items()) + " }"
            return "Record<string, unknown>"
        return "unknown"

    def interface(self, nom: str, s: dict[str, Any]) -> str:
        if "enum" in s:
            return f"export type {nom_type(nom)} = {self.ts(s)};\n"
        requis = set(s.get("properties", {})) if nom in self.reponses else set(s.get("required", []))
        lignes = [f"export interface {nom_type(nom)} {{"]
        for cle, prop in s.get("properties", {}).items():
            optionnel = "" if cle in requis else "?"
            lignes.append(f"  {cle}{optionnel}: {self.ts(prop)};")
        lignes.append("}\n")
        return "\n".join(lignes)


def main() -> int:
    os.environ.setdefault("GTVGESTION_DATA_DIR", tempfile.mkdtemp(prefix="gtvgestion_openapi_"))
    sys.path.insert(0, str(BACKEND))
    from app.main import create_app

    spec = create_app().openapi()
    schemas: dict[str, Any] = spec["components"]["schemas"]
    gen = Generateur(schemas, schemas_de_reponse(spec))
    blocs = [
        "// Fichier généré par backend/outils/generer_types_ts.py à partir du schéma OpenAPI. Ne pas modifier.\n",
        "export interface Page<T> {\n  items: T[];\n  total: number;\n  page: number;\n  page_size: number;\n}\n",
    ]
    vus: set[str] = set()
    for nom in sorted(schemas, key=nom_type):
        if gen.page(nom, schemas[nom]) is not None or nom in ("HTTPValidationError", "ValidationError"):
            continue
        ts_nom = nom_type(nom)
        if ts_nom in vus:
            raise SystemExit(f"Nom TypeScript en double : {ts_nom} ({nom})")
        vus.add(ts_nom)
        blocs.append(gen.interface(nom, schemas[nom]))
    SORTIE.write_text("\n".join(blocs), encoding="utf-8", newline="\n")
    print(f"{len(vus)} types écrits dans {SORTIE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
