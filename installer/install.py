#!/usr/bin/env python3
"""
Instalador del MCP Calculadora (Linux, macOS y Windows).

No se ejecuta directamente: lo lanzan install.sh (Linux/macOS) o install.ps1 / install.bat
(Windows), que solo buscan un Python 3.10+ y le pasan los argumentos.

Cumple el contrato de KASAII:
- No interactivo con -y o con KASAII=1: sin preguntas, sin sudo, sin pause.
- --home <carpeta> (o KASAII_TARGET) = carpeta de destino; por defecto IA_DIR/MCP/calculator.
- Sin servicios por defecto (--service es opcional) y quita los de versiones anteriores.
- Reinstalable encima: conserva mcp.json, mcp-calculator.env (token), .kasaii-installed.json.
- Mensajes en KASAII_LANG (es, en, fr, it); si no está, el idioma del sistema; si no, inglés.
- Código de salida 0 solo si todo ha ido bien; si falla, el último mensaje dice por qué.
"""
import argparse
import json
import locale
import os
import plistlib
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

PKG = Path(__file__).resolve().parent.parent          # carpeta del paquete descargado
NAME = "calculator"                                   # carpeta = identificador en KASAII
LAUNCHER = "start-mcp-calculator"
ENV_NAME = "mcp-calculator.env"
TOKEN_VAR = "MCP_CALCULATOR_TOKEN"
IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"

# Servicios: el que crea --service y los que dejaron versiones anteriores.
LINUX_UNIT = "mcp-calculator.service"
LINUX_OLD_UNITS = ["maple-calc-mcp.service"]
MAC_LABEL = "com.kasaii.mcp-calculator"
MAC_OLD_LABELS = ["maple-calc-mcp", "com.maple.calc-mcp"]
WIN_STARTUP = "mcp-calculator.vbs"
WIN_OLD_TASKS = ["KASAII-mcp-calculator", "mcp-calculator", "maple-calc-mcp"]
WIN_OLD_STARTUP = [f"{b}.{e}" for b in ("mcp-calculator", "maple-calc-mcp") for e in ("vbs", "bat", "cmd", "lnk")]

# Ficheros que se copian (origen en el paquete -> destino en la carpeta del servidor).
FILES = [
    ("src/server.py", "src/server.py", 0o644),
    (f"{LAUNCHER}.sh", f"{LAUNCHER}.sh", 0o755),
    (f"{LAUNCHER}.bat", f"{LAUNCHER}.bat", 0o644),
    ("kasaii.json", "kasaii.json", 0o644),
    ("README.md", "README.md", 0o644),
]
LEGACY_FILES = ["run.sh", "common.sh", "mcp_calculator.py"]
LEGACY_DIRS = ["venv"]

# ---------------------------------------------------------------- textos
LANGS = ("es", "en", "fr", "it")
T = {
    "title": {"es": "Instalador MCP Calculadora {ver}", "en": "MCP Calculator installer {ver}",
              "fr": "Installateur MCP Calculatrice {ver}", "it": "Installatore MCP Calcolatrice {ver}"},
    "target": {"es": "Destino", "en": "Target", "fr": "Destination", "it": "Destinazione"},
    "auth": {"es": "Auth", "en": "Auth", "fr": "Auth", "it": "Auth"},
    "auth_bearer": {"es": "bearer (token en {f})", "en": "bearer (token in {f})",
                    "fr": "bearer (jeton dans {f})", "it": "bearer (token in {f})"},
    "auth_same": {"es": "sin cambios", "en": "unchanged", "fr": "inchangée", "it": "invariata"},
    "service": {"es": "Servicio", "en": "Service", "fr": "Service", "it": "Servizio"},
    "service_yes": {"es": "sí (uso sin KASAII)", "en": "yes (for use without KASAII)",
                    "fr": "oui (usage sans KASAII)", "it": "sì (uso senza KASAII)"},
    "service_no": {"es": "no (lo arranca KASAII)", "en": "no (KASAII starts it)",
                   "fr": "non (KASAII le démarre)", "it": "no (lo avvia KASAII)"},
    "dry_run": {"es": "(simulación: no se cambia nada)", "en": "(dry run: nothing is changed)",
                "fr": "(simulation : rien n'est modifié)", "it": "(simulazione: non si modifica nulla)"},
    "q_install": {"es": "¿Instalar?", "en": "Install?", "fr": "Installer ?", "it": "Installare?"},
    "q_continue": {"es": "¿Continuar?", "en": "Continue?", "fr": "Continuer ?", "it": "Continuare?"},
    "yes_no": {"es": "[s/N]", "en": "[y/N]", "fr": "[o/N]", "it": "[s/N]"},
    "cancelled": {"es": "Cancelado.", "en": "Cancelled.", "fr": "Annulé.", "it": "Annullato."},
    "need_yes": {"es": "No hay terminal para preguntar: usa -y.",
                 "en": "No terminal to ask questions: use -y.",
                 "fr": "Pas de terminal pour poser des questions : utilisez -y.",
                 "it": "Nessun terminale per le domande: usa -y."},
    "not_root": {"es": "No lo ejecutes como root ni con sudo: se instala en tu usuario.",
                 "en": "Do not run it as root or with sudo: it installs for your user.",
                 "fr": "Ne l'exécutez pas en root ni avec sudo : il s'installe pour votre utilisateur.",
                 "it": "Non eseguirlo come root né con sudo: si installa per il tuo utente."},
    "missing_file": {"es": "Paquete incompleto: falta {f}.", "en": "Incomplete package: {f} is missing.",
                     "fr": "Paquet incomplet : {f} est manquant.", "it": "Pacchetto incompleto: manca {f}."},
    "outside_mcp": {"es": "AVISO: {d} no está dentro de una carpeta MCP; KASAII solo busca servidores en IA_DIR/MCP/.",
                    "en": "WARNING: {d} is not inside an MCP folder; KASAII only looks for servers in IA_DIR/MCP/.",
                    "fr": "ATTENTION : {d} n'est pas dans un dossier MCP ; KASAII ne cherche les serveurs que dans IA_DIR/MCP/.",
                    "it": "ATTENZIONE: {d} non è in una cartella MCP; KASAII cerca i server solo in IA_DIR/MCP/."},
    "rm_service": {"es": "Quitando el servicio de una versión anterior: {s}",
                   "en": "Removing a service from a previous version: {s}",
                   "fr": "Suppression d'un service d'une version précédente : {s}",
                   "it": "Rimozione di un servizio di una versione precedente: {s}"},
    "rm_manual": {"es": "AVISO: no se puede quitar {s} sin permisos de administrador. Hazlo a mano: {cmd}",
                  "en": "WARNING: {s} cannot be removed without administrator rights. Do it by hand: {cmd}",
                  "fr": "ATTENTION : impossible de supprimer {s} sans droits d'administrateur. Faites-le à la main : {cmd}",
                  "it": "ATTENZIONE: impossibile rimuovere {s} senza diritti di amministratore. Fallo a mano: {cmd}"},
    "stopping": {"es": "Parando la calculadora en marcha...", "en": "Stopping the running calculator...",
                 "fr": "Arrêt de la calculatrice en cours...", "it": "Arresto della calcolatrice in esecuzione..."},
    "copying": {"es": "Copiando ficheros...", "en": "Copying files...",
                "fr": "Copie des fichiers...", "it": "Copia dei file..."},
    "keep_json": {"es": "mcp.json existente: se conserva (el servidor lo actualiza al arrancar).",
                  "en": "Existing mcp.json kept (the server updates it when it starts).",
                  "fr": "mcp.json existant conservé (le serveur le met à jour au démarrage).",
                  "it": "mcp.json esistente mantenuto (il server lo aggiorna all'avvio)."},
    "venv_bad": {"es": "El .venv existente no sirve; se vuelve a crear.",
                 "en": "The existing .venv is not usable; recreating it.",
                 "fr": "Le .venv existant est inutilisable ; il est recréé.",
                 "it": "Il .venv esistente non è utilizzabile; viene ricreato."},
    "venv_new": {"es": "Creando el entorno virtual (.venv)...", "en": "Creating the virtual environment (.venv)...",
                 "fr": "Création de l'environnement virtuel (.venv)...", "it": "Creazione dell'ambiente virtuale (.venv)..."},
    "no_venv_mod": {"es": "A este Python ({py}) le falta el módulo venv. En Debian/Ubuntu: sudo apt install python3-venv. Después, vuelve a instalar.",
                    "en": "This Python ({py}) is missing the venv module. On Debian/Ubuntu: sudo apt install python3-venv. Then install again.",
                    "fr": "Il manque le module venv à ce Python ({py}). Sous Debian/Ubuntu : sudo apt install python3-venv. Puis relancez l'installation.",
                    "it": "A questo Python ({py}) manca il modulo venv. Su Debian/Ubuntu: sudo apt install python3-venv. Poi reinstalla."},
    "venv_fail": {"es": "No se pudo crear el entorno virtual en {d}.", "en": "Could not create the virtual environment in {d}.",
                  "fr": "Impossible de créer l'environnement virtuel dans {d}.", "it": "Impossibile creare l'ambiente virtuale in {d}."},
    "deps": {"es": "Instalando dependencias ({req})...", "en": "Installing dependencies ({req})...",
             "fr": "Installation des dépendances ({req})...", "it": "Installazione delle dipendenze ({req})..."},
    "deps_fail": {"es": "No se pudieron instalar las dependencias de Python (¿sin conexión a internet?).",
                  "en": "Could not install the Python dependencies (no internet connection?).",
                  "fr": "Impossible d'installer les dépendances Python (pas de connexion Internet ?).",
                  "it": "Impossibile installare le dipendenze Python (nessuna connessione a internet?)."},
    "token_kept": {"es": "Token ya presente en {f}; se conserva.", "en": "Token already in {f}; kept.",
                   "fr": "Jeton déjà présent dans {f} ; conservé.", "it": "Token già presente in {f}; mantenuto."},
    "token_saved": {"es": "Token guardado en {f}", "en": "Token saved in {f}",
                    "fr": "Jeton enregistré dans {f}", "it": "Token salvato in {f}"},
    "checking": {"es": "Comprobando...", "en": "Checking...", "fr": "Vérification...", "it": "Verifica..."},
    "check_fail": {"es": "La comprobación final ha fallado (mira los mensajes de arriba).",
                   "en": "The final check failed (see the messages above).",
                   "fr": "La vérification finale a échoué (voir les messages ci-dessus).",
                   "it": "La verifica finale non è riuscita (vedi i messaggi sopra)."},
    "svc_created": {"es": "Arranque automático creado y lanzado: {s}", "en": "Autostart created and launched: {s}",
                    "fr": "Démarrage automatique créé et lancé : {s}", "it": "Avvio automatico creato e lanciato: {s}"},
    "svc_no_systemd": {"es": "No hay sesión systemd de usuario: no se puede usar --service.",
                       "en": "No systemd user session: --service cannot be used.",
                       "fr": "Pas de session systemd utilisateur : --service est impossible.",
                       "it": "Nessuna sessione systemd utente: --service non è utilizzabile."},
    "svc_fail": {"es": "No se pudo crear el arranque automático: {e}", "en": "Could not create the autostart: {e}",
                 "fr": "Impossible de créer le démarrage automatique : {e}", "it": "Impossibile creare l'avvio automatico: {e}"},
    "done": {"es": "MCP Calculadora {ver} instalada en {d}", "en": "MCP Calculator {ver} installed in {d}",
             "fr": "MCP Calculatrice {ver} installée dans {d}", "it": "MCP Calcolatrice {ver} installata in {d}"},
    "launcher": {"es": "Lanzador", "en": "Launcher", "fr": "Lanceur", "it": "Avviatore"},
    "logfile": {"es": "Registro", "en": "Log", "fr": "Journal", "it": "Registro"},
    "status_l": {"es": "Estado", "en": "Status", "fr": "État", "it": "Stato"},
    "remove_l": {"es": "Quitar", "en": "Remove", "fr": "Supprimer", "it": "Rimuovere"},
    "open_kasaii": {"es": "Abre KASAII o pulsa ▶ en 🧠 → Servidores MCP",
                    "en": "Open KASAII or press ▶ in 🧠 → MCP servers",
                    "fr": "Ouvrez KASAII ou appuyez sur ▶ dans 🧠 → Serveurs MCP",
                    "it": "Apri KASAII o premi ▶ in 🧠 → Server MCP"},
    "un_what": {"es": "Se parará la calculadora, se quitará su arranque automático y se borrará: {d}",
                "en": "The calculator will be stopped, its autostart removed and this folder deleted: {d}",
                "fr": "La calculatrice sera arrêtée, son démarrage automatique supprimé et ce dossier effacé : {d}",
                "it": "La calcolatrice verrà fermata, il suo avvio automatico rimosso e questa cartella eliminata: {d}"},
    "un_done": {"es": "MCP Calculadora desinstalada.", "en": "MCP Calculator uninstalled.",
                "fr": "MCP Calculatrice désinstallée.", "it": "MCP Calcolatrice disinstallata."},
    "st_folder": {"es": "Carpeta", "en": "Folder", "fr": "Dossier", "it": "Cartella"},
    "st_missing": {"es": "(no instalada)", "en": "(not installed)", "fr": "(non installée)", "it": "(non installata)"},
    "st_nolauncher": {"es": "(falta: KASAII lo verá «sin lanzador»)", "en": "(missing: KASAII will show it as “no launcher”)",
                      "fr": "(absent : KASAII l'affichera « sans lanceur »)", "it": "(manca: KASAII lo mostrerà «senza avviatore»)"},
    "st_novenv": {"es": "(no creado)", "en": "(not created)", "fr": "(non créé)", "it": "(non creato)"},
    "st_running": {"es": "en marcha", "en": "running", "fr": "en cours", "it": "in esecuzione"},
    "st_stopped": {"es": "parada", "en": "stopped", "fr": "arrêtée", "it": "ferma"},
    "st_noauth": {"es": "ninguna", "en": "none", "fr": "aucune", "it": "nessuna"},
    "st_nosvc": {"es": "ninguno (lo arranca KASAII)", "en": "none (KASAII starts it)",
                 "fr": "aucun (KASAII le démarre)", "it": "nessuno (lo avvia KASAII)"},
    "unexpected": {"es": "Error inesperado: {e}", "en": "Unexpected error: {e}",
                   "fr": "Erreur inattendue : {e}", "it": "Errore imprevisto: {e}"},
}
LANG = "en"


def norm_lang(value):
    if not value:
        return None
    first = str(value).split(",")[0].strip().lower()[:2]
    return first if first in LANGS else None


def detect_lang(forced=None):
    """--lang > KASAII_LANG > idioma del sistema > inglés."""
    for v in (forced, os.environ.get("KASAII_LANG")):
        if norm_lang(v):
            return norm_lang(v)
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        if norm_lang(os.environ.get(var)):
            return norm_lang(os.environ.get(var))
    if IS_WIN:
        try:
            import ctypes
            primary = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
            found = {0x0A: "es", 0x09: "en", 0x0C: "fr", 0x10: "it"}.get(primary)
            if found:
                return found
        except Exception:
            pass
    try:
        return norm_lang(locale.getlocale()[0]) or "en"
    except Exception:
        return "en"


def t(key, **kw):
    return T[key][LANG].format(**kw)


class Fail(Exception):
    """Error con mensaje para el usuario: se muestra como última línea."""


def say(msg=""):
    print(msg, flush=True)


def info(msg):
    say(f"==> {msg}")


def run(cmd, **kw):
    """Ejecuta sin lanzar excepción; devuelve el código de salida (127 si no existe)."""
    try:
        return subprocess.run(cmd, **kw).returncode
    except OSError:
        return 127


def quiet(cmd):
    return run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)


# ---------------------------------------------------------------- rutas
class Paths:
    def __init__(self, target, ia_dir):
        env_target = os.environ.get("KASAII_TARGET")
        if target or env_target:
            self.dir = Path(target or env_target).expanduser().resolve()
            parent = self.dir.parent
            default_ia = parent.parent if parent.name.upper() == "MCP" else None
        else:
            default_ia = None
        ia = ia_dir or os.environ.get("IA_DIR") or default_ia or (Path.home() / "IA")
        self.ia = Path(ia).expanduser().resolve()
        if not (target or env_target):
            self.dir = self.ia / "MCP" / NAME
        self.venv = self.dir / ".venv"
        self.vpy = self.venv / ("Scripts/python.exe" if IS_WIN else "bin/python")
        self.log = self.ia / "logs" / f"mcp-{self.dir.name}.log"
        self.env = self.dir / ENV_NAME
        self.mcp_json = self.dir / "mcp.json"


def pkg_version():
    try:
        return json.loads((PKG / "kasaii.json").read_text(encoding="utf-8"))["version"]
    except Exception:
        return "?"


def confirm(args, question):
    if args.yes or os.environ.get("KASAII") == "1":
        return True
    if not sys.stdin or not sys.stdin.isatty():
        raise Fail(t("need_yes"))
    answer = input(f"{question} {t('yes_no')} ").strip().lower()
    return answer[:1] in ("s", "y", "o")


# ---------------------------------------------------------------- instancia en marcha
def instance_running(p: Paths) -> bool:
    """La instancia tiene el cerrojo .server.lock; si podemos cogerlo, no hay ninguna."""
    lock = p.dir / ".server.lock"
    if not lock.exists():
        return False
    try:
        f = open(lock, "a+")
    except OSError:
        return False
    try:
        if IS_WIN:
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        return False
    except OSError:
        return True
    finally:
        f.close()


def stop_instance(p: Paths):
    legacy = str(p.dir / "mcp_calculator.py")
    if not IS_WIN:                                   # versiones antiguas, sin cerrojo
        quiet(["pkill", "-TERM", "-f", legacy])
    if not instance_running(p):
        return
    info(t("stopping"))
    pid = None
    try:
        pid = int((p.dir / ".server.pid").read_text().strip())
    except (OSError, ValueError):
        pass
    if IS_WIN:
        if pid:
            quiet(["taskkill", "/PID", str(pid), "/T", "/F"])
        else:                                        # sin PID: buscar por línea de órdenes
            script = (f"Get-CimInstance Win32_Process -Filter \"Name LIKE 'python%'\" | "
                      f"Where-Object {{ $_.CommandLine -like '*{p.dir}\\src\\server.py*' }} | "
                      f"ForEach-Object {{ taskkill /PID $_.ProcessId /T /F }}")
            quiet(["powershell", "-NoProfile", "-Command", script])
    else:
        if pid:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        else:
            quiet(["pkill", "-TERM", "-f", str(p.dir / "src" / "server.py")])
    for i in range(30):                              # hasta 15 s, como KASAII
        if not instance_running(p):
            return
        time.sleep(0.5)
    if not IS_WIN:
        if pid:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        quiet(["pkill", "-KILL", "-f", str(p.dir / "src" / "server.py")])
        time.sleep(0.5)


# ---------------------------------------------------------------- servicios
def user_systemd():
    return shutil.which("systemctl") and quiet(["systemctl", "--user", "show-environment"]) == 0


def remove_services(p: Paths):
    if IS_WIN:
        for task in WIN_OLD_TASKS:
            if quiet(["schtasks", "/Query", "/TN", task]) == 0:
                info(t("rm_service", s=task))
                quiet(["schtasks", "/End", "/TN", task])
                if quiet(["schtasks", "/Delete", "/TN", task, "/F"]) != 0:
                    say(t("rm_manual", s=task, cmd=f'schtasks /Delete /TN "{task}" /F'))
        startup = win_startup()
        for name in WIN_OLD_STARTUP:
            f = startup / name if startup else None
            if f and f.exists():
                info(t("rm_service", s=f))
                f.unlink()
    elif IS_MAC:
        uid = os.getuid()
        agents = Path.home() / "Library" / "LaunchAgents"
        for label in MAC_OLD_LABELS + [MAC_LABEL]:
            plist = agents / f"{label}.plist"
            loaded = quiet(["launchctl", "print", f"gui/{uid}/{label}"]) == 0
            if plist.exists() or loaded:
                info(t("rm_service", s=label))
                if quiet(["launchctl", "bootout", f"gui/{uid}/{label}"]) != 0 and plist.exists():
                    quiet(["launchctl", "unload", str(plist)])
                if plist.exists():
                    plist.unlink()
    else:
        unit_dir = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "systemd" / "user"
        has_systemd = user_systemd()
        for unit in LINUX_OLD_UNITS + [LINUX_UNIT]:
            path = unit_dir / unit
            if path.exists():
                info(t("rm_service", s=unit))
                if has_systemd:
                    quiet(["systemctl", "--user", "disable", "--now", unit])
                path.unlink()
                if has_systemd:
                    quiet(["systemctl", "--user", "daemon-reload"])
            system_unit = Path("/etc/systemd/system") / unit
            if system_unit.exists():                 # sin sudo: solo avisar (KASAII también lo ofrece)
                say(t("rm_manual", s=system_unit,
                      cmd=f"sudo systemctl disable --now {unit} && sudo rm {system_unit} && sudo systemctl daemon-reload"))


def win_startup():
    appdata = os.environ.get("APPDATA")
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" if appdata else None


def list_services(p: Paths):
    found = []
    if IS_WIN:
        found += [task for task in WIN_OLD_TASKS if quiet(["schtasks", "/Query", "/TN", task]) == 0]
        startup = win_startup()
        found += [n for n in WIN_OLD_STARTUP if startup and (startup / n).exists()]
    elif IS_MAC:
        agents = Path.home() / "Library" / "LaunchAgents"
        found += [lb for lb in MAC_OLD_LABELS + [MAC_LABEL] if (agents / f"{lb}.plist").exists()]
    else:
        unit_dir = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "systemd" / "user"
        for unit in LINUX_OLD_UNITS + [LINUX_UNIT]:
            if (unit_dir / unit).exists():
                found.append(unit)
            if (Path("/etc/systemd/system") / unit).exists():
                found.append(f"/etc/systemd/system/{unit}")
    return found


def create_service(p: Paths):
    p.log.parent.mkdir(parents=True, exist_ok=True)
    if IS_WIN:
        startup = win_startup()
        if not startup:
            raise Fail(t("svc_fail", e="APPDATA"))
        bat = p.dir / f"{LAUNCHER}.bat"
        cmd = f'cmd /c ""{bat}" >> "{p.log}" 2>&1"'
        vbs = "\r\n".join([
            "' Creado por el instalador (opcion -Service). Solo para usar la calculadora sin KASAII.",
            'Set sh = CreateObject("WScript.Shell")',
            'sh.Run "' + cmd.replace('"', '""') + '", 0, False',
        ]) + "\r\n"
        path = startup / WIN_STARTUP
        path.write_text(vbs, encoding="utf-16")          # UTF-16 con BOM: rutas con tildes
        subprocess.Popen(["wscript.exe", str(path)])
        info(t("svc_created", s=path))
    elif IS_MAC:
        agents = Path.home() / "Library" / "LaunchAgents"
        agents.mkdir(parents=True, exist_ok=True)
        plist = agents / f"{MAC_LABEL}.plist"
        with open(plist, "wb") as f:
            plistlib.dump({
                "Label": MAC_LABEL,
                "ProgramArguments": ["/bin/sh", str(p.dir / f"{LAUNCHER}.sh")],
                "WorkingDirectory": str(p.dir),
                "EnvironmentVariables": {"PYTHONUNBUFFERED": "1"},
                "RunAtLoad": True,
                "KeepAlive": {"SuccessfulExit": False},
                "ThrottleInterval": 10,
                "StandardOutPath": str(p.log),
                "StandardErrorPath": str(p.log),
            }, f)
        uid = os.getuid()
        if quiet(["launchctl", "bootstrap", f"gui/{uid}", str(plist)]) != 0:
            quiet(["launchctl", "load", "-w", str(plist)])
        info(t("svc_created", s=MAC_LABEL))
    else:
        if not user_systemd():
            raise Fail(t("svc_no_systemd"))
        unit_dir = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "systemd" / "user"
        unit_dir.mkdir(parents=True, exist_ok=True)
        (unit_dir / LINUX_UNIT).write_text(
            "# Creado por install.sh --service. Solo para usar la calculadora sin KASAII.\n"
            "# KASAII la verá en marcha y la usará como externa, sin pararla.\n"
            "[Unit]\nDescription=MCP Calculadora (fuera de KASAII)\n\n"
            f"[Service]\nType=simple\nWorkingDirectory={p.dir}\n"
            f"ExecStart=/bin/sh {p.dir / (LAUNCHER + '.sh')}\nRestart=on-failure\nRestartSec=5\n\n"
            "[Install]\nWantedBy=default.target\n", encoding="utf-8")
        quiet(["systemctl", "--user", "daemon-reload"])
        if quiet(["systemctl", "--user", "enable", "--now", LINUX_UNIT]) != 0:
            raise Fail(t("svc_fail", e=f"systemctl --user enable --now {LINUX_UNIT}"))
        info(t("svc_created", s=LINUX_UNIT))


# ---------------------------------------------------------------- utilidades
def copy_file(src: Path, dst: Path, mode: int):
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name("." + dst.name + ".new")
    shutil.copyfile(src, tmp)
    if not IS_WIN:
        os.chmod(tmp, mode)
    os.replace(tmp, dst)


def python_ok(py: Path) -> bool:
    return py.exists() and quiet([str(py), "-c", "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"]) == 0


def port_open(url) -> bool:
    try:
        u = urlparse(url)
        socket.create_connection((u.hostname, u.port), 1).close()
        return True
    except (OSError, ValueError, TypeError):
        return False


def has_token(p: Paths) -> bool:
    try:
        return any(line.startswith(f"{TOKEN_VAR}=") and len(line.strip()) > len(TOKEN_VAR) + 1
                   for line in p.env.read_text(encoding="utf-8-sig").splitlines())
    except OSError:
        return False


def write_token(p: Paths, value):
    lines = []
    if p.env.exists():
        lines = p.env.read_text(encoding="utf-8-sig").splitlines()
    if not value and has_token(p):
        info(t("token_kept", f=p.env.name))
        return
    value = value or secrets.token_urlsafe(32)
    lines = [ln for ln in lines if not ln.startswith(f"{TOKEN_VAR}=")] + [f"{TOKEN_VAR}={value}"]
    tmp = p.env.with_name("." + p.env.name + ".new")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")   # sin BOM: también lo lee la WebUI
    if not IS_WIN:
        os.chmod(tmp, 0o600)
    os.replace(tmp, p.env)
    info(t("token_saved", f=p.env))


def hint(cmd_posix, cmd_win):
    return cmd_win if IS_WIN else cmd_posix


# ---------------------------------------------------------------- modos
def do_status(p: Paths):
    def row(label, value):
        say(f"{label + ':':<12}{value}")
    row(t("st_folder"), f"{p.dir}" + ("" if p.dir.exists() else f" {t('st_missing')}"))
    launcher = p.dir / f"{LAUNCHER}.{'bat' if IS_WIN else 'sh'}"
    row(t("launcher"), launcher.name + " ✓" if launcher.exists() else t("st_nolauncher"))
    if p.vpy.exists():
        out = subprocess.run([str(p.vpy), "--version"], capture_output=True, text=True)
        row("venv", (out.stdout or out.stderr).strip())
    else:
        row("venv", t("st_novenv"))
    try:
        cfg = json.loads(p.mcp_json.read_text(encoding="utf-8-sig"))
        row("mcp.json", f"url={cfg.get('url')}  enabled={cfg.get('enabled', True)}")
        row(t("status_l"), t("st_running") if port_open(cfg.get("url")) else t("st_stopped"))
    except (OSError, ValueError):
        pass
    row(t("auth"), t("auth_bearer", f=ENV_NAME) if has_token(p) else t("st_noauth"))
    services = list_services(p)
    row(t("service"), ", ".join(services) if services else t("st_nosvc"))
    row(t("logfile"), p.log)


def do_uninstall(args, p: Paths):
    say(t("un_what", d=p.dir))
    if args.dry_run:
        say(t("dry_run"))
        return
    if not confirm(args, t("q_continue")):
        say(t("cancelled"))
        return
    remove_services(p)
    stop_instance(p)
    if p.dir.exists():
        shutil.rmtree(p.dir)
    say(f"✅ {t('un_done')}")


def do_install(args, p: Paths):
    for src, _, _ in FILES:
        if not (PKG / src).is_file():
            raise Fail(t("missing_file", f=src))
    for extra in ("requirements.txt", "mcp.json"):
        if not (PKG / extra).is_file():
            raise Fail(t("missing_file", f=extra))
    if not IS_WIN and os.geteuid() == 0:
        raise Fail(t("not_root"))

    ver = pkg_version()
    want_token = args.token is not None
    line = "=" * 54
    say(line)
    say(f" {t('title', ver=ver)}")
    say(line)
    say(f" {t('target') + ':':<13}{p.dir}")
    say(f" {'Python:':<13}{sys.executable} ({sys.version.split()[0]})")
    say(f" {t('auth') + ':':<13}{t('auth_bearer', f=ENV_NAME) if want_token else t('auth_same')}")
    say(f" {t('service') + ':':<13}{t('service_yes') if args.service else t('service_no')}")
    say(line)
    if p.dir.parent.name.upper() != "MCP":
        say(t("outside_mcp", d=p.dir))
    if args.dry_run:
        say(t("dry_run"))
        return
    if not confirm(args, t("q_install")):
        say(t("cancelled"))
        return

    try:
        import ensurepip  # noqa: F401
        import venv  # noqa: F401
    except ImportError:
        raise Fail(t("no_venv_mod", py=sys.executable))

    remove_services(p)                       # migración: sin servicios por defecto
    stop_instance(p)                         # libera .venv (imprescindible en Windows)

    info(t("copying"))
    p.dir.mkdir(parents=True, exist_ok=True)
    p.log.parent.mkdir(parents=True, exist_ok=True)
    for src, dst, mode in FILES:
        copy_file(PKG / src, p.dir / dst, mode)
    if p.mcp_json.exists():
        say(f"    {t('keep_json')}")
    else:
        copy_file(PKG / "mcp.json", p.mcp_json, 0o644)
    for name in LEGACY_FILES:
        f = p.dir / name
        if f.is_file():
            f.unlink()
    for name in LEGACY_DIRS:
        d = p.dir / name
        if d.is_dir():
            shutil.rmtree(d, ignore_errors=True)
    if IS_MAC:                               # descargado con el navegador: quitar cuarentena
        quiet(["xattr", "-dr", "com.apple.quarantine", str(p.dir)])

    if p.venv.exists() and not python_ok(p.vpy):
        info(t("venv_bad"))
        shutil.rmtree(p.venv, ignore_errors=True)
    if not p.vpy.exists():
        info(t("venv_new"))
        if run([sys.executable, "-m", "venv", str(p.venv)]) != 0 or not p.vpy.exists():
            raise Fail(t("venv_fail", d=p.venv))

    req = (PKG / "requirements.txt").read_text(encoding="utf-8").split()
    info(t("deps", req=" ".join(req)))
    if run([str(p.vpy), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
            "-r", str(PKG / "requirements.txt")]) != 0:
        raise Fail(t("deps_fail"))

    if want_token:
        write_token(p, args.token)

    info(t("checking"))
    if run([str(p.vpy), "-X", "utf8", str(p.dir / "src" / "server.py"), "--selftest"]) != 0:
        raise Fail(t("check_fail"))

    if args.service:
        create_service(p)

    launcher = p.dir / f"{LAUNCHER}.{'bat' if IS_WIN else 'sh'}"
    say()
    say(line)
    say(f" ✅ {t('done', ver=ver, d=p.dir)}")
    say(line)
    say(f" {t('launcher') + ':':<13}{launcher}")
    say(f" {t('logfile') + ':':<13}{p.log}")
    say(f" {t('status_l') + ':':<13}{hint('./install.sh --status', 'install.bat -Status')}")
    say(f" {t('remove_l') + ':':<13}{hint('./install.sh --uninstall', 'install.bat -Uninstall')}")
    say(line)
    if not args.service:
        say(t("open_kasaii"))               # última línea: lo que tiene que hacer el usuario


def main(argv=None):
    global LANG
    ap = argparse.ArgumentParser(prog="install", description="MCP Calculator installer (KASAII)")
    ap.add_argument("--home", "--target", dest="target", help="carpeta de destino (por defecto IA_DIR/MCP/calculator)")
    ap.add_argument("--ia-dir", "--install-dir", dest="ia_dir", help="carpeta base de la IA (por defecto ~/IA)")
    ap.add_argument("-y", "--yes", action="store_true", help="sin preguntas")
    ap.add_argument("--token", nargs="?", const="", default=None, help="activa auth bearer (genera un token si no se da)")
    ap.add_argument("--service", action="store_true", help="arranque automático para usarlo sin KASAII")
    ap.add_argument("--no-service", "--no-services", dest="no_service", action="store_true", help="(no hace nada)")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--uninstall", "--purge", dest="uninstall", action="store_true")
    ap.add_argument("-n", "--dry-run", dest="dry_run", action="store_true")
    ap.add_argument("--lang", help="es, en, fr o it")
    ap.add_argument("--python", help=argparse.SUPPRESS)          # lo usa el lanzador
    args = ap.parse_args(argv)
    LANG = detect_lang(args.lang)
    if args.service and args.no_service:
        args.service = False

    try:
        p = Paths(args.target, args.ia_dir)
        if args.status:
            do_status(p)
        elif args.uninstall:
            do_uninstall(args, p)
        else:
            do_install(args, p)
        return 0
    except Fail as e:
        say(f"❌ {e}")
        return 1
    except KeyboardInterrupt:
        say(f"❌ {t('cancelled')}")
        return 130
    except Exception as e:                          # el último mensaje siempre dice por qué
        import traceback
        traceback.print_exc()
        say(f"❌ {t('unexpected', e=e)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
