# -*- mode: python ; coding: utf-8 -*-
# Spécification PyInstaller « dossier » : dist/GTVGestion/GTVGestion.exe + ses bibliothèques.
# Démarrage plus rapide (pas d'extraction à chaque lancement) ; utilisé par l'installateur Inno Setup.
# Usage : pyinstaller gtvgestion-onedir.spec --noconfirm
import os

exec(open(os.path.join(SPECPATH, "packaging", "commun_spec.py"), encoding="utf-8").read())

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="GTVGestion",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=ICONE,
    version=VERSION_WINDOWS,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="GTVGestion",
)
