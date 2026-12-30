@echo off
rem Ouvre GTV Gestion sur la base des donnees reelles (hors du projet, jamais sur GitHub).
set "GTVGESTION_DATA_DIR=%USERPROFILE%\GTVGestion_reel"
if not exist "%GTVGESTION_DATA_DIR%\data" (
  echo Base introuvable : %GTVGESTION_DATA_DIR%
  pause
  exit /b 1
)
cd /d "%~dp0backend"
start "" ".venv\Scripts\pythonw.exe" desktop.py
