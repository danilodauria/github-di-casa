#!/usr/bin/env python3
# =====================================================================
#  installa.py — installa il «GitHub di casa» completo in automatico
#
#  Autore: Danilo D'Auria · licenza MIT
#
#  Un solo programma per Windows 10/11 (64 bit) e Linux (Debian, Ubuntu,
#  Mint…): chiede il nome utente GitHub, l'email e una password per
#  l'account di casa; poi installa e configura tutto da solo:
#    - Git e Python (se mancano)
#    - Gitea (Windows) o Forgejo (Linux): il GitHub di casa, offline
#    - l'utente amministratore, la chiave (token) e config.json
#    - il programma di sincronizzazione e le pagine locali (porta 8080)
#    - i pulsanti sul Desktop e il controllo automatico ogni 30 minuti
#    - il primo scaricamento da GitHub (se c'è linea)
#
#  Uso:
#    GitHubDiCasa-Windows.exe        doppio clic (Windows 10/11, 64 bit)
#    github-di-casa-installa         menu applicazioni o terminale (Linux)
#    python3 installa.py --console   nel terminale, senza finestra
#    python3 installa.py --prova     controlla i dati senza installare
#    python3 installa.py --versione
# =====================================================================
import argparse
import getpass
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

NOME = "GitHub di casa"
VERSIONE = "1.0.0"
WINDOWS = os.name == "nt"
GITEA_RISERVA = "28.1.0"
FORGEJO_RISERVA = "15.0.11"
BASE_URL_PROGETTO = "https://github.com/danilodauria/github-di-casa"

# Su Windows i programmi lanciati (git, gitea, powershell, sc) non devono
# aprire finestre nere e non devono rubare il fuoco.
OPZIONI_AVVIO = {}
if WINDOWS:
    OPZIONI_AVVIO["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

_esiti = {"problemi": 0}


def stampa(testo):
    try:
        print(testo, flush=True)
    except (OSError, ValueError, UnicodeError, AttributeError):
        pass                       # nella finestra dell'eseguibile non c'è console


def risorsa(nome):
    """Percorso di un file allegato al programma (anche dentro l'eseguibile)."""
    cartella = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(cartella, nome)


def esegui(comando, cwd=None, input_testo=None, timeout=None):
    """Lancia un comando senza finestra. Ritorna (codice, output insieme)."""
    try:
        r = subprocess.run(comando, cwd=cwd, input=input_testo, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, **OPZIONI_AVVIO)
        uscita = ((r.stdout or "") + (r.stderr or "")).strip()
        return r.returncode, uscita
    except FileNotFoundError:
        return 127, "programma non trovato: %s" % comando[0]
    except subprocess.TimeoutExpired:
        return 124, "tempo scaduto: %s" % " ".join(str(x) for x in comando[:3])


def scarica(url, destinazione, log, cosa):
    """Scarica un file mostrando l'avanzamento. Ritorna True se riuscito."""
    req = urllib.request.Request(url, headers={"User-Agent": "github-di-casa"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r, open(destinazione, "wb") as f:
            totale = int(r.headers.get("Content-Length") or 0)
            fatti, ultimo = 0, -1
            while True:
                blocco = r.read(1 << 18)
                if not blocco:
                    break
                f.write(blocco)
                fatti += len(blocco)
                if totale:
                    perc = int(fatti * 100 / totale)
                    if perc >= ultimo + 10 or perc == 100:
                        ultimo = perc
                        log("  %s: %d%%" % (cosa, perc))
        return True
    except Exception as e:
        log("  Download non riuscito (%s): %s" % (cosa, e))
        try:
            os.remove(destinazione)
        except OSError:
            pass
        return False


def controlla_dati(d):
    """Controlla i dati scritti nella finestra. Ritorna l'elenco degli errori."""
    errori = []
    gh = (d.get("utente_github") or "").strip().lstrip("@")
    if not re.match(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$", gh):
        errori.append("Nome utente GitHub non valido: lettere, numeri e trattini, senza spazi.")
    if (d.get("utente_casa") or "") and not re.match(r"^[A-Za-z0-9._-]{2,39}$", d["utente_casa"]):
        errori.append("Nome utente di casa non valido: almeno 2 caratteri, senza spazi.")
    if "@" not in (d.get("email") or ""):
        errori.append("Email non valida.")
    if len(d.get("password") or "") < 8:
        errori.append("La password di casa deve avere almeno 8 caratteri.")
    if d.get("password") != d.get("password2"):
        errori.append("Le due password non coincidono.")
    token = (d.get("token_github") or "").strip()
    if token and not re.match(r"^(ghp_|gho_|github_pat_)[A-Za-z0-9_]+", token):
        errori.append("Il token GitHub (facoltativo) deve iniziare con ghp_, gho_ o github_pat_.")
    return errori


# =====================================================================
#  WINDOWS 10/11
# =====================================================================
def _amministratore():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _eleva():
    """Riapre l'installatore con i permessi di amministratore (finestra UAC)."""
    import ctypes
    if getattr(sys, "frozen", False):
        eseguibile, parametri = sys.executable, " ".join(sys.argv[1:])
    else:
        eseguibile = sys.executable
        parametri = '"%s" %s' % (os.path.abspath(__file__), " ".join(sys.argv[1:]))
    esito = ctypes.windll.shell32.ShellExecuteW(None, "runas", eseguibile, parametri, None, 1)
    return esito > 32


def _aggiorna_path():
    """Rilegge PATH dal registro, per trovare subito Git e Python appena installati."""
    try:
        import winreg
        pezzi = []
        for radice, chiave in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                               (winreg.HKEY_CURRENT_USER, r"Environment")):
            try:
                with winreg.OpenKey(radice, chiave) as k:
                    valore, _ = winreg.QueryValueEx(k, "Path")
                    pezzi.append(valore)
            except OSError:
                pass
        os.environ["Path"] = ";".join(pezzi) + ";" + os.environ.get("Path", "")
    except Exception:
        pass


def _trova_python():
    """Percorso di python.exe vero (non quello finto del Microsoft Store)."""
    prove = [["py", "-3"], ["python"]]
    if not getattr(sys, "frozen", False) and sys.executable:
        prove.append([sys.executable])
    for p in prove:
        rc, uscita = esegui(p + ["-c", "import sys;print(sys.executable)"])
        if rc == 0 and uscita:
            exe = uscita.splitlines()[-1].strip()
            if exe and os.path.isfile(exe) and "WindowsApps" not in exe:
                return exe
    return None


def _ip_lan():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip if ip and not ip.startswith("127.") else ""
    except OSError:
        return ""


def _ps_apice(testo):
    return testo.replace("'", "''")


def _app_ini_windows(utente_casa, ip, git_exe, segreto, interno, g_win):
    host = ip or "localhost"
    return (
        "APP_NAME = GitHub di casa di {u}\r\n"
        "RUN_USER = {pc}$\r\n"
        "RUN_MODE = prod\r\n"
        "WORK_PATH = {g}\r\n"
        "\r\n"
        "[server]\r\n"
        "HTTP_ADDR = 0.0.0.0\r\n"
        "HTTP_PORT = 3000\r\n"
        "DOMAIN = {h}\r\n"
        "ROOT_URL = http://{h}:3000/\r\n"
        "DISABLE_SSH = true\r\n"
        "LFS_START_SERVER = true\r\n"
        "OFFLINE_MODE = true\r\n"
        "\r\n"
        "[database]\r\n"
        "DB_TYPE = sqlite3\r\n"
        "PATH = {g}/data/gitea.db\r\n"
        "\r\n"
        "[repository]\r\n"
        "ROOT = {g}/data/gitea-repositories\r\n"
        "DEFAULT_BRANCH = main\r\n"
        "\r\n"
        "[security]\r\n"
        "INSTALL_LOCK = true\r\n"
        "SECRET_KEY = {s}\r\n"
        "INTERNAL_TOKEN = {i}\r\n"
        "\r\n"
        "[service]\r\n"
        "DISABLE_REGISTRATION = true\r\n"
        "REQUIRE_SIGNIN_VIEW = false\r\n"
        "\r\n"
        "[mirror]\r\n"
        "ENABLED = true\r\n"
        "DEFAULT_INTERVAL = 8h\r\n"
        "\r\n"
        "[git]\r\n"
        "; percorso completo: il servizio di Windows non vede il PATH aggiornato fino al riavvio\r\n"
        "PATH = {ge}\r\n"
        "\r\n"
        "[attachment]\r\n"
        "MAX_SIZE = 2048\r\n"
        "MAX_FILES = 50\r\n"
        "\r\n"
        "[i18n]\r\n"
        "LANGS = it-IT,en-US\r\n"
        "NAMES = Italiano,English\r\n"
        "\r\n"
        "[log]\r\n"
        "MODE = file\r\n"
        "LEVEL = Warn\r\n"
        "ROOT_PATH = {g}/log\r\n"
    ).format(u=utente_casa, pc=os.environ.get("COMPUTERNAME", "PC"), g=g_win, h=host,
             s=segreto, i=interno, ge=git_exe)


def token_da_output(uscita):
    """Cerca la chiave (40 caratteri esadecimali) nell'output di Gitea/Forgejo."""
    for riga in reversed((uscita or "").splitlines()):
        riga = riga.strip()
        if re.match(r"^[0-9a-fA-F]{40}$", riga):
            return riga
    return ""


def installa_windows(d, log):
    """Installa GitHub di casa su Windows 10/11 (64 bit). Deve girare da amministratore."""
    base = r"C:\GitHubCasa"
    gitea_dir = os.path.join(base, "gitea")
    prog = os.path.join(base, "programmi")
    exe = os.path.join(gitea_dir, "gitea.exe")
    ini = os.path.join(gitea_dir, "custom", "conf", "app.ini")
    cfg_dir = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "github-di-casa")
    cfg_json = os.path.join(cfg_dir, "config.json")
    pagine = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                          "github-di-casa", "pagine", "pubblico")
    utente = d["utente_casa"]
    problemi = 0

    # ----- 1. Git e Python
    log("Parte 1 di 6 — Git e Python")
    rc, uscita = esegui(["git", "--version"])
    if rc != 0:
        rcw, _ = esegui(["where", "winget"])
        if rcw != 0:
            raise RuntimeError("Manca Git e manca winget. Installa Git da git-scm.com e Python da "
                               "python.org (spunta «Add Python to PATH»), poi rilancia.")
        log("  Installo Git con winget (qualche minuto)…")
        rc, uscita = esegui(["winget", "install", "-e", "--id", "Git.Git", "--silent",
                             "--accept-package-agreements", "--accept-source-agreements"], timeout=900)
        _aggiorna_path()
        rc, uscita = esegui(["git", "--version"])
        if rc != 0:
            raise RuntimeError("Git non risulta installato. Chiudi e rilancia questo programma.")
    log("  " + uscita.splitlines()[0])

    python = _trova_python()
    if not python:
        rcw, _ = esegui(["where", "winget"])
        if rcw != 0:
            raise RuntimeError("Manca Python e manca winget. Installa Python 3.12 da python.org "
                               "(spunta «Add Python to PATH») e rilancia.")
        log("  Installo Python 3.12 con winget (qualche minuto)…")
        esegui(["winget", "install", "-e", "--id", "Python.Python.3.12", "--silent",
                "--accept-package-agreements", "--accept-source-agreements",
                "--override", "/quiet InstallAllUsers=1 PrependPath=1 Include_tcltk=1"], timeout=900)
        _aggiorna_path()
        python = _trova_python()
        if not python:
            raise RuntimeError("Python installato: chiudi e rilancia questo programma una seconda volta.")
    pythonw = os.path.join(os.path.dirname(python), "pythonw.exe")
    if not os.path.isfile(pythonw):
        pythonw = python
    log("  Python: " + python)

    # ----- 2. Gitea
    log("Parte 2 di 6 — Gitea, il GitHub di casa")
    for cartella in (gitea_dir, os.path.join(gitea_dir, "custom", "conf"),
                     os.path.join(gitea_dir, "data"), os.path.join(gitea_dir, "log"), prog, pagine):
        os.makedirs(cartella, exist_ok=True)
    if not os.path.isfile(exe):
        versione = None
        try:
            with urllib.request.urlopen(urllib.request.Request(
                    "https://dl.gitea.com/gitea/version.json",
                    headers={"User-Agent": "github-di-casa"}), timeout=30) as r:
                versione = json.loads(r.read().decode("utf-8"))["latest"]["version"]
        except Exception:
            versione = None
        if not versione:
            versione = GITEA_RISERVA
        log("  Scarico Gitea %s da dl.gitea.com…" % versione)
        scaricato = False
        for nome in ("gitea-%s-windows-amd64.exe" % versione,
                     "gitea-%s-windows-4.0-amd64.exe" % versione):
            if scarica("https://dl.gitea.com/gitea/%s/%s" % (versione, nome), exe, log, "Gitea"):
                scaricato = True
                break
        if not scaricato:
            raise RuntimeError("Non riesco a scaricare Gitea. Controlla la connessione e riprova.")
    rc, uscita = esegui([exe, "--version"])
    if rc != 0:
        raise RuntimeError("gitea.exe non parte: " + uscita[-200:])
    log("  " + uscita.splitlines()[0])

    g_win = gitea_dir.replace("\\", "/")
    if not os.path.isfile(ini):
        _, git_path = esegui(["where", "git"])
        git_exe = git_path.splitlines()[0].strip().replace("\\", "/") if git_path else "git"
        _, segreto = esegui([exe, "generate", "secret", "SECRET_KEY"])
        _, interno = esegui([exe, "generate", "secret", "INTERNAL_TOKEN"])
        contenuto = _app_ini_windows(utente, _ip_lan(), git_exe, segreto.strip(), interno.strip(), g_win)
        with open(ini, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(contenuto)
        log("  Configurazione creata: " + ini)

    rc, uscita = esegui(["sc.exe", "query", "gitea"])
    if rc != 0:
        comando = '"%s" web --config "%s"' % (exe, ini)
        rc, uscita = esegui(["sc.exe", "create", "gitea", "DisplayName=", "Gitea (GitHub di casa)",
                             "start=", "delayed-auto", "binPath=", comando])
        if rc != 0:
            raise RuntimeError("Non riesco a creare il servizio gitea: " + uscita[-200:])
    rc, uscita = esegui(["sc.exe", "start", "gitea"])
    log("  Attendo che Gitea sia pronto…")
    pronto = False
    for _ in range(60):
        try:
            with urllib.request.urlopen("http://127.0.0.1:3000/api/healthz", timeout=3) as r:
                if r.status == 200:
                    pronto = True
                    break
        except Exception:
            pass
        time.sleep(2)
    if not pronto:
        raise RuntimeError("Gitea non si è avviato. Guarda il file %s\\log\\gitea.log" % gitea_dir)
    log("  GitHub di casa acceso su http://localhost:3000")

    # ----- 3. utente e chiave
    log("Parte 3 di 6 — Il tuo utente nel GitHub di casa")
    gitea_cli = [exe, "--config", ini, "--work-path", gitea_dir]
    rc, uscita = esegui(gitea_cli + ["admin", "user", "list"])
    if not re.search(r"\b%s\b" % re.escape(utente), uscita or ""):
        rc, uscita = esegui(gitea_cli + ["admin", "user", "create", "--admin", "--username", utente,
                                         "--email", d["email"], "--password", d["password"],
                                         "--must-change-password=false"])
        if rc != 0:
            raise RuntimeError("Non riesco a creare l'utente di casa: " + uscita[-200:])
        log("  Utente di casa creato: " + utente)
    else:
        log("  Utente di casa già presente: " + utente)
    _, uscita = esegui(gitea_cli + ["admin", "user", "generate-access-token", "--username", utente,
                                    "--token-name", "sincronizza-%d" % int(time.time()),
                                    "--scopes", "write:repository,write:user", "--raw"])
    token = token_da_output(uscita)
    if not token:
        raise RuntimeError("Non riesco a creare la chiave (token) di casa. Output: " + uscita[-200:])
    os.makedirs(cfg_dir, exist_ok=True)
    config = {
        "utente_github": d["utente_github"], "token_github": d.get("token_github", ""),
        "forgejo_url": "http://127.0.0.1:3000", "forgejo_utente": utente,
        "forgejo_token": token, "cartella_pagine": pagine, "automatico": False, "allegati": "ultima",
    }
    with open(cfg_json, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
    log("  Configurazione salvata: " + cfg_json)

    # ----- 4. programmi e pagine
    log("Parte 4 di 6 — Programma di sincronizzazione e pagine locali")
    for nome in ("sincronizza.py", "server_pagine.py"):
        shutil.copyfile(risorsa(nome), os.path.join(prog, nome))
    log("  Programmi copiati in " + prog)

    # ----- 5. operazioni pianificate, pulsanti, firewall
    log("Parte 5 di 6 — Pulsanti e controllo ogni 30 minuti")
    ps1 = r"""
$ErrorActionPreference = 'Continue'
$Pythonw = '__PYTHONW__'
$Prog = '__PROG__'
$Utente = '__UTENTE__'
$io = "$env:USERDOMAIN\$env:USERNAME"
$principale = New-ScheduledTaskPrincipal -UserId $io -LogonType Interactive -RunLevel Limited
$regole = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero)
$azione = New-ScheduledTaskAction -Execute $Pythonw -Argument ('"{0}"' -f (Join-Path $Prog 'server_pagine.py')) -WorkingDirectory $Prog
Register-ScheduledTask -TaskPath '\GitHubDiCasa\' -TaskName 'Pagine locali' -Action $azione -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $io) -Principal $principale -Settings $regole -Force | Out-Null
Start-ScheduledTask -TaskPath '\GitHubDiCasa\' -TaskName 'Pagine locali'

$azione = New-ScheduledTaskAction -Execute $Pythonw -Argument ('"{0}" --controlla --notifica' -f (Join-Path $Prog 'sincronizza.py')) -WorkingDirectory $Prog
$ripeti = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Minutes 30) -RepetitionDuration (New-TimeSpan -Days 3650)
$regole = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskPath '\GitHubDiCasa\' -TaskName 'Controllo novita' -Action $azione -Trigger $ripeti -Principal $principale -Settings $regole -Force | Out-Null

$sh = New-Object -ComObject WScript.Shell
$cartelle = @([Environment]::GetFolderPath('Desktop'), (Join-Path ([Environment]::GetFolderPath('Programs')) 'GitHub di casa'))
foreach ($c in $cartelle) {
    New-Item -ItemType Directory -Force -Path $c | Out-Null
    $l = $sh.CreateShortcut((Join-Path $c 'Sincronizza con GitHub.lnk'))
    $l.TargetPath = $Pythonw
    $l.Arguments = ('"{0}" --gui' -f (Join-Path $Prog 'sincronizza.py'))
    $l.WorkingDirectory = $Prog
    $l.IconLocation = "$env:SystemRoot\System32\shell32.dll,238"
    $l.Description = 'Scarica nel GitHub di casa le novita di GitHub'
    $l.Save()
    [IO.File]::WriteAllText((Join-Path $c 'GitHub di casa.url'), "[InternetShortcut]`r`nURL=http://localhost:3000/$Utente`r`n", [Text.Encoding]::ASCII)
    [IO.File]::WriteAllText((Join-Path $c 'Sito e progetti offline.url'), "[InternetShortcut]`r`nURL=http://localhost:8080/`r`n", [Text.Encoding]::ASCII)
}
if (-not (Get-NetFirewallRule -DisplayName 'GitHub di casa' -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -DisplayName 'GitHub di casa' -Direction Inbound -Protocol TCP -LocalPort 3000, 8080 -Action Allow -Profile Private | Out-Null
}
"""
    ps1 = (ps1.replace("__PYTHONW__", _ps_apice(pythonw)).replace("__PROG__", _ps_apice(prog))
              .replace("__UTENTE__", _ps_apice(utente)))
    with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8-sig") as f:
        f.write(ps1)
        nome_ps1 = f.name
    try:
        rc, uscita = esegui(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", nome_ps1])
        if rc != 0:
            problemi += 1
            log("  ATTENZIONE: i pulsanti o le operazioni pianificate non sono andati a buon fine:")
            log("  " + uscita[-300:])
        else:
            log("  Pulsanti sul Desktop e nel menu Start creati; controllo ogni 30 minuti attivo.")
    finally:
        try:
            os.remove(nome_ps1)
        except OSError:
            pass

    # ----- 6. primo caricamento
    log("Parte 6 di 6 — Primo caricamento dei repository")
    log("  Scarico tutto da GitHub (se manca la linea il primo giro salta; riprova dopo).")
    rc, uscita = esegui([python, os.path.join(prog, "sincronizza.py")], cwd=prog, timeout=1800)
    for riga in (uscita or "").splitlines()[-12:]:
        log("  " + riga)
    if rc != 0:
        problemi += 1
        log("  ATTENZIONE: il primo caricamento ha segnalato avvisi (vedi sopra).")
    _esiti["problemi"] = problemi
    return problemi
