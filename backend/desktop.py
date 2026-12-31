"""Point d'entrée de l'exécutable GTV Gestion (fenêtre native pywebview + serveur FastAPI local).

Déroulement :
1. instance unique (mutex Windows nommé) ;
2. vérification de la présence du runtime WebView2 ;
3. contrôle des trois bases (Auth, Magasin, Informatique) avant d'ouvrir quoi que ce soit ;
   en cas de problème, page d'erreur claire avec « Ouvrir le dossier des données »
   et « Restaurer une sauvegarde » ;
4. démarrage d'uvicorn sur un port libre de 127.0.0.1, dans un thread ;
5. attente de /api/health puis ouverture de la fenêtre native ;
6. à la fermeture de la fenêtre : arrêt propre du serveur et fermeture des bases.
"""
from __future__ import annotations

import base64
import ctypes
import html
import logging
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from logging.handlers import RotatingFileHandler
from pathlib import Path

# Titre distinct de l'ancienne application Electron « GTV Gestion » qui peut être installée sur le même poste :
# la recherche de fenêtre ne doit jamais ramener l'autre programme au premier plan.
APP_TITLE = "GTV Gestion (hors ligne)"
MUTEX_NAME = "Local\\GTVGestion_InstanceUnique"
ERROR_ALREADY_EXISTS = 183
WEBVIEW2_URL = "https://developer.microsoft.com/fr-fr/microsoft-edge/webview2/"
WEBVIEW2_CLE = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
DELAI_DEMARRAGE_S = 15.0

MB_OK = 0x0
MB_YESNO = 0x4
MB_ICONERROR = 0x10
MB_ICONWARNING = 0x30
MB_ICONINFORMATION = 0x40
MB_SETFOREGROUND = 0x10000
MB_TOPMOST = 0x40000
IDYES = 6

logger = logging.getLogger("gtvgestion")


# ---------------------------------------------------------------- utilitaires Windows
def message_box(texte: str, style: int = MB_OK | MB_ICONINFORMATION) -> int:
    if sys.platform != "win32":
        print(texte, file=sys.stderr)
        return 0
    return int(ctypes.windll.user32.MessageBoxW(None, texte, APP_TITLE, style | MB_SETFOREGROUND | MB_TOPMOST))


def acquerir_instance_unique() -> object | None:
    """Crée le mutex nommé ; renvoie son handle, ou None si l'application est déjà ouverte."""
    if sys.platform != "win32":
        return object()
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        if handle:
            kernel32.CloseHandle(ctypes.c_void_p(handle))
        return None
    return handle


def ramener_fenetre_existante() -> None:
    if sys.platform != "win32":
        return
    user32 = ctypes.windll.user32
    hwnd = user32.FindWindowW(None, APP_TITLE)
    if hwnd:
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)


def webview2_installe() -> bool:
    """Le runtime Evergreen WebView2 déclare sa version dans le registre (machine ou utilisateur)."""
    if sys.platform != "win32":
        return True
    version = version_webview2()
    return bool(version) and version != "0.0.0.0"


def ecran_trop_petit(largeur: int, hauteur: int) -> bool:
    """Vrai si la zone de travail ne peut pas contenir la fenêtre par défaut (on l'ouvre alors maximisée)."""
    if sys.platform != "win32":
        return False

    class RECT(ctypes.Structure):
        _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

    zone = RECT()
    if not ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(zone), 0):  # SPI_GETWORKAREA
        return False
    return (zone.right - zone.left) < largeur or (zone.bottom - zone.top) < hauteur


def version_webview2() -> str | None:
    if sys.platform != "win32":
        return None
    import winreg

    for racine, chemin in (
        (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{WEBVIEW2_CLE}"),
        (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{WEBVIEW2_CLE}"),
        (winreg.HKEY_CURRENT_USER, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{WEBVIEW2_CLE}"),
    ):
        try:
            with winreg.OpenKey(racine, chemin) as cle:
                version = str(winreg.QueryValueEx(cle, "pv")[0])
                if version and version != "0.0.0.0":
                    return version
        except OSError:
            continue
    return None


def faire_clignoter_fenetre() -> None:
    """Fait clignoter le bouton de la barre des tâches tant que la fenêtre n'est pas au premier plan."""
    if sys.platform != "win32":
        return

    class FLASHWINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", ctypes.c_uint),
            ("hwnd", ctypes.c_void_p),
            ("dwFlags", ctypes.c_uint),
            ("uCount", ctypes.c_uint),
            ("dwTimeout", ctypes.c_uint),
        ]

    user32 = ctypes.windll.user32
    hwnd = user32.FindWindowW(None, APP_TITLE)
    if not hwnd or user32.GetForegroundWindow() == hwnd:
        return
    FLASHW_ALL, FLASHW_TIMERNOFG = 0x3, 0xC
    info = FLASHWINFO(ctypes.sizeof(FLASHWINFO), hwnd, FLASHW_ALL | FLASHW_TIMERNOFG, 0, 0)
    user32.FlashWindowEx(ctypes.byref(info))


def ouvrir_explorateur(dossier: Path) -> bool:
    dossier.mkdir(parents=True, exist_ok=True)
    os.startfile(str(dossier))  # type: ignore[attr-defined]
    return True


class PontBureau:
    """Fonctions exposées à l'interface (window.pywebview.api.*). Aucune donnée sensible n'y transite."""

    def ouvrir_dossier_donnees(self) -> bool:
        from app.config import get_data_dir

        return ouvrir_explorateur(get_data_dir())

    def signaler_retards(self, nombre: int) -> bool:
        try:
            if int(nombre) > 0:
                faire_clignoter_fenetre()
        except (TypeError, ValueError):
            return False
        return True

    def informations(self) -> dict[str, str | None]:
        return {"webview2": version_webview2()}


# ---------------------------------------------------------------- écran d'erreur du démarrage
class PontSecours:
    """Boutons de la page d'erreur : ouvrir les dossiers, restaurer une sauvegarde, fermer."""

    def ouvrir_dossier_donnees(self) -> bool:
        from app.config import get_data_dir

        return ouvrir_explorateur(get_data_dir())

    def ouvrir_sauvegardes(self) -> bool:
        from app.config import dossier_sauvegardes

        return ouvrir_explorateur(dossier_sauvegardes())

    def restaurer(self) -> dict[str, object]:
        import webview

        from app.admin.services import sauvegardes
        from app.config import dossier_sauvegardes
        from app.core.errors import ErreurMetier

        fenetre = webview.windows[0]
        mode_ouverture = getattr(getattr(webview, "FileDialog", None), "OPEN", None) or webview.OPEN_DIALOG
        choix = fenetre.create_file_dialog(
            mode_ouverture, directory=str(dossier_sauvegardes()), allow_multiple=False,
            file_types=("Sauvegardes GTV Gestion (*.zip)",),
        )
        if not choix:
            return {"ok": False, "annule": True}
        archive = Path(choix[0] if isinstance(choix, (list, tuple)) else choix)
        try:
            resultat = sauvegardes.restaurer_secours(archive)
        except ErreurMetier as exc:
            logger.error("Restauration de secours refusée : %s", exc.message)
            return {"ok": False, "message": exc.message}
        except Exception as exc:
            logger.exception("Restauration de secours en échec.")
            return {"ok": False, "message": f"Restauration impossible : {exc}"}
        return {"ok": True, "message": resultat.message, "controles": resultat.controles,
                "copie": resultat.sauvegarde_de_securite}

    def fermer(self) -> bool:
        import webview

        for fenetre in list(webview.windows):
            fenetre.destroy()
        return True


def page_erreur(problemes: list[str], dossier_donnees: Path) -> str:
    """Page autonome (aucune ressource externe) qui explique le problème et propose les gestes utiles."""
    logo = Path(__file__).parent / "app" / "core" / "ressources" / "logo_gtv.png"
    if getattr(sys, "frozen", False):
        logo = Path(getattr(sys, "_MEIPASS", ".")) / "app" / "core" / "ressources" / "logo_gtv.png"
    image = ""
    if logo.is_file():
        image = f'<img src="data:image/png;base64,{base64.b64encode(logo.read_bytes()).decode()}" alt="">'
    liste = "".join(f"<li>{html.escape(p)}</li>" for p in problemes)
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>{html.escape(APP_TITLE)}</title>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<style>
  body {{ margin:0; font-family:"Segoe UI",Arial,sans-serif; background:#f4f6fb; color:#384152; }}
  header {{ display:flex; align-items:center; gap:14px; padding:18px 32px; background:#fff; border-top:6px solid #3d55a5;
           border-bottom:1px solid #dde2ec; }}
  header img {{ height:46px; }} header b {{ color:#24336c; font-size:17px; }} header span {{ color:#677285; font-size:13px; }}
  main {{ max-width:760px; margin:28px auto; background:#fff; border:1px solid #dde2ec; border-radius:10px; padding:26px 30px; }}
  h1 {{ margin:0 0 6px; font-size:21px; color:#c8222a; }}
  ul {{ background:#fdf2f2; border:1px solid #f3c7c9; border-radius:8px; padding:12px 12px 12px 30px; }}
  li {{ margin:4px 0; }} code {{ background:#eef1f8; padding:2px 6px; border-radius:4px; }}
  .actions {{ display:flex; flex-wrap:wrap; gap:10px; margin-top:20px; }}
  button {{ font:inherit; padding:9px 16px; border-radius:7px; border:1px solid #3d55a5; background:#fff; color:#2f4389; cursor:pointer; }}
  button.principal {{ background:#3d55a5; color:#fff; }} button:disabled {{ opacity:.55; cursor:wait; }}
  #resultat {{ margin-top:18px; padding:12px 14px; border-radius:8px; display:none; white-space:pre-line; }}
  #resultat.ok {{ display:block; background:#eef8f0; border:1px solid #b9dfc1; }}
  #resultat.erreur {{ display:block; background:#fdf2f2; border:1px solid #f3c7c9; }}
</style></head>
<body>
<header>{image}<div><b>Gabon Télévision</b><br><span>{html.escape(APP_TITLE)}</span></div></header>
<main>
  <h1>Les données ne peuvent pas être ouvertes</h1>
  <p>GTV Gestion a contrôlé ses bases avant de démarrer et a trouvé ceci :</p>
  <ul>{liste}</ul>
  <p>Aucune donnée n'a été modifiée. Dossier des données : <code>{html.escape(str(dossier_donnees))}</code></p>
  <p>Si un autre programme utilise le fichier, fermez-le puis relancez GTV Gestion. Si le fichier est absent
     ou endommagé, restaurez la dernière sauvegarde (dossier <code>backups</code>, ou la copie sur clé USB).
     Les données actuelles sont d'abord copiées telles quelles dans <code>backups</code> : rien n'est effacé.</p>
  <div class="actions">
    <button class="principal" id="restaurer" onclick="restaurer()">Restaurer une sauvegarde…</button>
    <button onclick="pywebview.api.ouvrir_dossier_donnees()">Ouvrir le dossier des données</button>
    <button onclick="pywebview.api.ouvrir_sauvegardes()">Ouvrir le dossier des sauvegardes</button>
    <button onclick="pywebview.api.fermer()">Fermer</button>
  </div>
  <div id="resultat"></div>
</main>
<script>
  async function restaurer() {{
    const bouton = document.getElementById("restaurer");
    const zone = document.getElementById("resultat");
    if (!confirm("Remplacer les données actuelles par la sauvegarde choisie ?")) return;
    bouton.disabled = true; zone.className = ""; zone.textContent = "";
    try {{
      const r = await pywebview.api.restaurer();
      if (r.annule) return;
      zone.className = r.ok ? "ok" : "erreur";
      zone.textContent = r.ok
        ? r.message + "\\n\\n" + (r.controles || []).join("\\n") + "\\n\\nFermez cette fenêtre puis relancez GTV Gestion."
        : r.message;
      if (r.ok) bouton.style.display = "none";
    }} finally {{ bouton.disabled = false; }}
  }}
</script>
</body></html>"""


def afficher_page_erreur(problemes: list[str]) -> None:
    import webview

    from app.config import get_data_dir

    webview.create_window(APP_TITLE, html=page_erreur(problemes, get_data_dir()), js_api=PontSecours(),
                          width=900, height=680, min_size=(720, 520))
    webview.start(gui="edgechromium", private_mode=True)


# ---------------------------------------------------------------- journalisation
class JournalTournant(RotatingFileHandler):
    """RotatingFileHandler qui ne fait jamais planter l'application si la rotation échoue."""

    def doRollover(self) -> None:  # noqa: N802 (nom imposé par logging)
        try:
            super().doRollover()
        except OSError:
            # Fichier verrouillé (antivirus, autre lecteur) : on continue dans le fichier courant.
            if self.stream is None:
                try:
                    self.stream = self._open()
                except OSError:
                    pass


def _reparer_droits(chemin: Path) -> None:
    """Remet le fichier en héritage des droits du dossier ; à défaut, le supprime (simple journal)."""
    if sys.platform == "win32":
        import subprocess

        from app.config import icacls_exe

        try:
            subprocess.run(
                [icacls_exe(), str(chemin), "/reset", "/Q"], capture_output=True, timeout=30,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        with open(chemin, "a", encoding="utf-8"):
            return
    except OSError:
        pass
    try:
        chemin.unlink()
    except OSError:
        pass


def ouvrir_journal(chemin: Path) -> tuple[RotatingFileHandler | None, Path]:
    """Ouvre le journal sans jamais lever : réparation, puis fichier de repli, puis rien."""

    def ouvrir(p: Path) -> RotatingFileHandler:
        return JournalTournant(p, maxBytes=1_000_000, backupCount=5, encoding="utf-8")

    try:
        return ouvrir(chemin), chemin
    except PermissionError:
        _reparer_droits(chemin)
        try:
            return ouvrir(chemin), chemin
        except OSError:
            pass
    except OSError:
        pass
    repli = chemin.with_name(f"{chemin.stem}-{os.getpid()}{chemin.suffix}")
    try:
        return ouvrir(repli), repli
    except OSError:
        return None, chemin


def configurer_logs() -> Path:
    from app.config import dossier_logs, get_data_dir, get_log_path

    dossier_logs()
    # --noconsole : stdout/stderr valent None ; on les redirige pour éviter les plantages d'écriture.
    if sys.stdout is None or sys.stderr is None:
        flux = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
        sys.stdout = sys.stdout or flux
        sys.stderr = sys.stderr or flux

    chemin = get_log_path()
    gestionnaire, chemin = ouvrir_journal(chemin)
    if gestionnaire is None:
        return chemin
    gestionnaire.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))
    racine = logging.getLogger()
    racine.setLevel(logging.INFO)
    racine.addHandler(gestionnaire)
    for nom in ("uvicorn", "uvicorn.error", "pywebview"):
        logging.getLogger(nom).setLevel(logging.INFO)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logger.info("Démarrage de %s, données : %s", APP_TITLE, get_data_dir())
    return chemin


# ---------------------------------------------------------------- serveur local
def ouvrir_socket_local() -> socket.socket:
    """Réserve un port libre sur 127.0.0.1 et renvoie le socket ouvert, à passer tel quel à uvicorn.

    Le socket n'est jamais refermé entre le choix du port et le démarrage du serveur : un autre processus
    ne peut pas prendre le port entre-temps et servir une fausse page dans la fenêtre de l'application.
    SO_EXCLUSIVEADDRUSE (Windows) empêche aussi un vol du port par SO_REUSEADDR.
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind(("127.0.0.1", 0))
        s.listen(128)
    except OSError:
        s.close()
        raise
    return s


def attendre_serveur(url: str, delai: float = DELAI_DEMARRAGE_S) -> bool:
    limite = time.monotonic() + delai
    while time.monotonic() < limite:
        try:
            with urllib.request.urlopen(f"{url}/api/health", timeout=1) as rep:
                if rep.status == 200:
                    return True
        except (urllib.error.URLError, ConnectionError, TimeoutError, OSError):
            pass
        time.sleep(0.15)
    return False


def main() -> int:
    mutex = acquerir_instance_unique()
    if mutex is None:
        ramener_fenetre_existante()
        message_box("GTV Gestion est déjà ouverte.", MB_OK | MB_ICONINFORMATION)
        return 0

    journal = configurer_logs()

    if not webview2_installe():
        logger.error("Runtime WebView2 introuvable.")
        reponse = message_box(
            "Le composant Microsoft Edge WebView2 est nécessaire pour afficher GTV Gestion, "
            "mais il n'est pas installé sur ce poste.\n\n"
            f"Téléchargez le « Evergreen Runtime » gratuit sur :\n{WEBVIEW2_URL}\n\n"
            "Ouvrir la page de téléchargement maintenant ?",
            MB_YESNO | MB_ICONWARNING,
        )
        if reponse == IDYES:
            os.startfile(WEBVIEW2_URL)  # type: ignore[attr-defined]
        return 1

    from app.main import diagnostic_demarrage

    problemes = diagnostic_demarrage()
    if problemes:
        for probleme in problemes:
            logger.error("Démarrage bloqué : %s", probleme)
        try:
            afficher_page_erreur(problemes)
        except Exception:
            logger.exception("Page d'erreur impossible à afficher.")
            message_box("GTV Gestion ne peut pas ouvrir ses données :\n\n" + "\n".join(problemes)
                        + f"\n\nJournal : {journal}", MB_OK | MB_ICONERROR)
        return 1

    import uvicorn
    import webview

    from app.bases.registre import fermer_tout
    from app.config import get_data_dir
    from app.main import app

    sock = ouvrir_socket_local()
    port = int(sock.getsockname()[1])
    url = f"http://127.0.0.1:{port}"
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_config=None, access_log=False, lifespan="on")
    serveur = uvicorn.Server(config)
    # uvicorn écoute sur le socket déjà réservé : aucun intervalle où le port est libre.
    thread = threading.Thread(target=serveur.run, kwargs={"sockets": [sock]}, name="uvicorn", daemon=True)
    thread.start()

    if not attendre_serveur(url):
        logger.error("Le serveur local n'a pas répondu dans les %s s.", DELAI_DEMARRAGE_S)
        serveur.should_exit = True
        thread.join(timeout=5)
        sock.close()
        message_box(f"Le serveur interne de GTV Gestion n'a pas pu démarrer.\nConsultez le journal : {journal}",
                    MB_OK | MB_ICONERROR)
        return 1

    logger.info("Serveur prêt sur %s", url)
    largeur, hauteur = 1400, 900
    # Téléchargements (exports Excel et PDF, sauvegardes) : boîte « Enregistrer sous » native.
    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.create_window(
        APP_TITLE,
        url,
        js_api=PontBureau(),
        width=largeur,
        height=hauteur,
        min_size=(800, 560),  # interface responsive : menu en tiroir sous 1024 px
        maximized=ecran_trop_petit(largeur, hauteur),
    )
    try:
        webview.start(
            gui="edgechromium",
            # Profil WebView2 dans le dossier des données (jamais à côté de l'exe). Le jeton de session reste en
            # sessionStorage côté interface : il faut se reconnecter à chaque lancement.
            private_mode=False,
            storage_path=str(get_data_dir() / "webview"),
            localization={"windows.fileFilter.allFiles": "Tous les fichiers"},
        )
    except Exception:
        logger.exception("Erreur de la fenêtre native")
        message_box(f"Impossible d'ouvrir la fenêtre GTV Gestion (WebView2).\nConsultez le journal : {journal}",
                    MB_OK | MB_ICONERROR)
    finally:
        logger.info("Fermeture : arrêt du serveur local.")
        serveur.should_exit = True
        thread.join(timeout=5)
        sock.close()
        fermer_tout()
        logger.info("Application fermée.")
        logging.shutdown()
    return 0


if __name__ == "__main__":
    code = main()
    # Sortie immédiate : les bases sont fermées et les journaux vidés ; on évite la finalisation
    # lente du runtime .NET (pythonnet) qui retarde la fin du processus de plusieurs secondes.
    os._exit(code)
