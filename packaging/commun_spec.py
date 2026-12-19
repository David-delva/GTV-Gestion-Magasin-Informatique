# -*- mode: python ; coding: utf-8 -*-
# Analyse PyInstaller partagée par gtvgestion.spec (un seul fichier) et gtvgestion-onedir.spec (installateur).
# Exécuté par exec() depuis un fichier .spec : Analysis, SPECPATH… sont fournis par PyInstaller.
import os

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

RACINE = os.path.abspath(SPECPATH)
BACKEND = os.path.join(RACINE, "backend")
DIST_FRONT = os.path.join(RACINE, "frontend", "dist")
ICONE = os.path.join(RACINE, "assets", "icon.ico")
VERSION_WINDOWS = os.path.join(RACINE, "assets", "version_info.txt")

if not os.path.isfile(os.path.join(DIST_FRONT, "index.html")):
    raise SystemExit("frontend/dist absent : lancez d'abord « npm run build » dans frontend/.")

datas = [
    (DIST_FRONT, os.path.join("frontend", "dist")),
    (os.path.join(RACINE, "assets"), "assets"),
    # Logo des rapports PDF et de la page d'erreur de démarrage
    (os.path.join(BACKEND, "app", "core", "ressources"), os.path.join("app", "core", "ressources")),
]
binaries = []
hiddenimports = [
    "bcrypt",
    "sqlalchemy.dialects.sqlite",
    "app.main",
    "openpyxl",
    "et_xmlfile",
]
# uvicorn charge ses boucles / protocoles par nom : on embarque tous ses sous-modules (hors workers gunicorn)
hiddenimports += collect_submodules("uvicorn", filter=lambda nom: not nom.startswith("uvicorn.workers"))
hiddenimports += collect_submodules("app")

# pywebview (backend WinForms + EdgeChromium, DLL WebView2) et pythonnet
for paquet in ("webview", "clr_loader", "pythonnet"):
    d, b, h = collect_all(paquet)
    datas += d
    binaries += b
    hiddenimports += h

# Rapports PDF : reportlab charge polices et modules de rendu par nom ; Pillow lit le logo PNG
datas += collect_data_files("reportlab")
hiddenimports += collect_submodules("reportlab")
hiddenimports += ["PIL.Image", "PIL.PngImagePlugin"]

# Base des fuseaux horaires (Africa/Libreville) : Windows n'en fournit pas
datas += collect_data_files("tzdata")
hiddenimports += collect_submodules("tzdata")

a = Analysis(
    [os.path.join(BACKEND, "desktop.py")],
    pathex=[BACKEND],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "pytest", "_pytest", "IPython", "matplotlib", "numpy", "pandas"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)
