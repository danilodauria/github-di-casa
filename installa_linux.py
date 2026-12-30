#!/usr/bin/env python3
# =====================================================================
#  installa_linux.py — installazione del GitHub di casa su Linux (base Debian)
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
#  Usato da installa.py.
# =====================================================================
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

from installa_comune import *
from installa_linux_servizi import NGINX_PAGINE, SERVIZIO_FORGEJO


# =====================================================================
class Sudo:
    """Esegue i comandi che servono da amministratore, chiedendo la password del PC una volta."""

    def __init__(self, password, log):
        self.password = password or ""
        self.log = log

    def pronta(self):
        if self.password:
            return True
        rc, _ = esegui(["sudo", "-n", "true"])
        return rc == 0

    def esegui(self, comando, input_testo=None):
        testo = (self.password + "\n") if self.password else ""
        if input_testo is not None:
            testo += input_testo
        return esegui(["sudo", "-S", "-p", ""] + list(comando), input_testo=testo)

    def scrivi(self, percorso, contenuto, modo=None):
        rc, uscita = self.esegui(["tee", percorso], input_testo=contenuto)
        if rc != 0:
            return rc, uscita
        if modo:
            return self.esegui(["chmod", modo, percorso])
        return 0, ""


def _ip_lan_linux():
    rc, uscita = esegui(["hostname", "-I"])
    if rc == 0 and uscita.split():
        return uscita.split()[0]
    return _ip_lan()


def _app_ini_forgejo(utente_casa, ip, lavoro, segreto, interno):
    host = ip or "localhost"
    return (
        "APP_NAME = GitHub di casa di {u}\n"
        "RUN_USER = git\n"
        "RUN_MODE = prod\n"
        "WORK_PATH = {l}\n"
        "\n"
        "[server]\n"
        "HTTP_ADDR = 0.0.0.0\n"
        "HTTP_PORT = 3000\n"
        "DOMAIN = {h}\n"
        "ROOT_URL = http://{h}:3000/\n"
        "DISABLE_SSH = true\n"
        "LFS_START_SERVER = true\n"
        "OFFLINE_MODE = true\n"
        "\n"
        "[database]\n"
        "DB_TYPE = sqlite3\n"
        "PATH = {l}/data/forgejo.db\n"
        "\n"
        "[repository]\n"
        "ROOT = {l}/data/forgejo-repositories\n"
        "DEFAULT_BRANCH = main\n"
        "\n"
        "[security]\n"
        "INSTALL_LOCK = true\n"
        "SECRET_KEY = {s}\n"
        "INTERNAL_TOKEN = {i}\n"
        "\n"
        "[service]\n"
        "DISABLE_REGISTRATION = true\n"
        "REQUIRE_SIGNIN_VIEW = false\n"
        "\n"
        "[mirror]\n"
        "ENABLED = true\n"
        "DEFAULT_INTERVAL = 8h\n"
        "\n"
        "[attachment]\n"
        "; allegati delle versioni (Releases): fino a 2 GB l'uno\n"
        "MAX_SIZE = 2048\n"
        "MAX_FILES = 50\n"
        "\n"
        "[i18n]\n"
        "LANGS = it-IT,en-US\n"
        "NAMES = Italiano,English\n"
        "\n"
        "[log]\n"
        "MODE = file\n"
        "LEVEL = Warn\n"
        "ROOT_PATH = {l}/log\n"
    ).format(u=utente_casa, l=lavoro, h=host, s=segreto, i=interno)


def installa_linux(d, log):
    """Installa GitHub di casa su Linux base Debian (apt + systemd). Utente normale."""
    casa = os.path.expanduser("~")
    dati = os.path.join(casa, ".local", "share", "github-di-casa")
    conf_dir = os.path.join(casa, ".config", "github-di-casa")
    pagine_root = "/var/www/github-di-casa"
    pagine = os.path.join(pagine_root, "pubblico")
    lavoro = "/var/lib/forgejo"
    config_forgejo = "/etc/forgejo/app.ini"
    fj = "/usr/local/bin/forgejo"
    utente = d["utente_casa"]
    sudo = Sudo(d.get("password_pc"), log)
    problemi = 0

    rc, _ = esegui(["sh", "-c", "command -v apt-get"])
    if rc != 0:
        raise RuntimeError("Questo installatore è per Linux su base Debian (Debian, Ubuntu, Mint, Zorin…).")
    if not os.path.isdir("/run/systemd/system"):
        raise RuntimeError("Serve systemd (su MX Linux e antiX scegli la voce «systemd» all'avvio).")
    if os.geteuid() == 0:
        raise RuntimeError("Avvialo come utente normale, non come amministratore.")
    if not sudo.pronta():
        raise RuntimeError("Serve la password del computer per installare i programmi (campo «Password del computer»).")

    # ----- 1. Forgejo
    log("Parte 1 di 5 — Forgejo, il GitHub di casa")
    log("  Installo i programmi necessari (git, git-lfs, curl, python3-tk, nginx, zenity)…")
    rc, uscita = sudo.esegui(["env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "update"])
    rc, uscita = sudo.esegui(["env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y",
                              "git", "git-lfs", "curl", "python3", "python3-tk", "nginx", "zenity",
                              "libnotify-bin"])
    if rc != 0:
        raise RuntimeError("apt non è riuscito: " + uscita[-300:])

    rc, _ = esegui(["sh", "-c", "test -x %s && test -f %s" % (fj, config_forgejo)])
    if rc != 0:
        versione = None
        try:
            with urllib.request.urlopen(urllib.request.Request(
                    "https://codeberg.org/api/v1/repos/forgejo/forgejo/releases/latest",
                    headers={"User-Agent": "github-di-casa"}), timeout=30) as r:
                versione = json.loads(r.read().decode("utf-8"))["tag_name"].lstrip("v")
        except Exception:
            versione = None
        versione = versione or FORGEJO_RISERVA
        arch = {"x86_64": "amd64", "aarch64": "arm64", "armv7l": "arm-6"}.get(os.uname().machine, "amd64")
        tmp = os.path.join(tempfile.gettempdir(), "forgejo-scarica")
        log("  Scarico Forgejo %s da Codeberg…" % versione)
        if not scarica("https://codeberg.org/forgejo/forgejo/releases/download/v%s/forgejo-%s-linux-%s"
                       % (versione, versione, arch), tmp, log, "Forgejo"):
            raise RuntimeError("Non riesco a scaricare Forgejo. Controlla la connessione e riprova.")
        rc, uscita = sudo.esegui(["install", "-m", "755", tmp, fj])
        os.remove(tmp)
        if rc != 0:
            raise RuntimeError("Non riesco a installare Forgejo: " + uscita[-200:])
        log("  Forgejo installato in " + fj)

        rc, uscita = esegui(["id", "git"])
        if rc != 0:
            sudo.esegui(["adduser", "--system", "--shell", "/bin/bash", "--gecos", "Git Version Control",
                         "--group", "--disabled-password", "--home", "/home/git", "git"])
        sudo.esegui(["mkdir", "-p", lavoro, "/etc/forgejo"])
        sudo.esegui(["chown", "git:git", lavoro])
        sudo.esegui(["chmod", "750", lavoro])
        sudo.esegui(["chown", "root:git", "/etc/forgejo"])
        sudo.esegui(["chmod", "770", "/etc/forgejo"])
        _, segreto = esegui([fj, "generate", "secret", "SECRET_KEY"])
        _, interno = esegui([fj, "generate", "secret", "INTERNAL_TOKEN"])
        contenuto = _app_ini_forgejo(utente, _ip_lan_linux(), lavoro, segreto.strip(), interno.strip())
        rc, uscita = sudo.scrivi(config_forgejo, contenuto)
        sudo.esegui(["chown", "root:git", config_forgejo])
        sudo.esegui(["chmod", "660", config_forgejo])
        unit = (SERVIZIO_FORGEJO.replace("__LAVORO__", lavoro).replace("__CONFIG__", config_forgejo))
        sudo.scrivi("/etc/systemd/system/forgejo.service", unit)
        sudo.esegui(["systemctl", "daemon-reload"])
        sudo.esegui(["systemctl", "enable", "--now", "forgejo"])
    else:
        log("  Forgejo è già installato: lo riavvio se serve.")
        sudo.esegui(["systemctl", "enable", "--now", "forgejo"])

    log("  Attendo che Forgejo sia pronto…")
    pronto = False
    for _ in range(60):
        rc, _ = esegui(["curl", "-fs", "http://127.0.0.1:3000/api/healthz"])
        if rc == 0:
            pronto = True
            break
        time.sleep(2)
    if not pronto:
        raise RuntimeError("Forgejo non risponde su http://127.0.0.1:3000")
    log("  GitHub di casa acceso su http://localhost:3000")

    # ----- 2. utente e chiave
    log("Parte 2 di 5 — Il tuo utente nel GitHub di casa")
    fj_cli = ["-u", "git", fj, "--work-path", lavoro, "--config", config_forgejo]
    rc, uscita = sudo.esegui(fj_cli + ["admin", "user", "list"])
    if not re.search(r"\b%s\b" % re.escape(utente), uscita or ""):
        rc, uscita = sudo.esegui(fj_cli + ["admin", "user", "create", "--admin", "--username", utente,
                                           "--email", d["email"], "--password", d["password"],
                                           "--must-change-password=false"])
        if rc != 0:
            raise RuntimeError("Non riesco a creare l'utente di casa: " + uscita[-200:])
        log("  Utente di casa creato: " + utente)
    else:
        log("  Utente di casa già presente: " + utente)
    rc, uscita = sudo.esegui(fj_cli + ["admin", "user", "generate-access-token", "--username", utente,
                                       "--token-name", "sincronizza-%d" % int(time.time()),
                                       "--scopes", "write:repository,write:user", "--raw"])
    token = token_da_output(uscita)
    if not token:
        raise RuntimeError("Non riesco a creare la chiave (token) di casa. Output: " + uscita[-200:])
    os.makedirs(conf_dir, exist_ok=True)
    os.makedirs(dati, exist_ok=True)
    config = {
        "utente_github": d["utente_github"], "token_github": d.get("token_github", ""),
        "forgejo_url": "http://127.0.0.1:3000", "forgejo_utente": utente,
        "forgejo_token": token, "cartella_pagine": pagine, "automatico": False, "allegati": "ultima",
    }
    cfg_json = os.path.join(conf_dir, "config.json")
    with open(cfg_json, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
    os.chmod(cfg_json, 0o600)
    log("  Configurazione salvata: " + cfg_json)

    # ----- 3. pagine locali (nginx sulla porta 8080)
    log("Parte 3 di 5 — Pagine web locali (porta 8080)")
    sudo.esegui(["mkdir", "-p", pagine])
    sudo.esegui(["chown", "-R", "%s:%s" % (os.environ.get("USER", utente), os.environ.get("USER", utente)),
                 pagine_root])
    sudo.scrivi("/etc/nginx/sites-available/github-di-casa", NGINX_PAGINE.replace("__PAGINE__", pagine))
    sudo.esegui(["ln", "-sf", "/etc/nginx/sites-available/github-di-casa",
                 "/etc/nginx/sites-enabled/github-di-casa"])
    sudo.esegui(["rm", "-f", "/etc/nginx/sites-enabled/danilodauria"])
    rc, uscita = sudo.esegui(["nginx", "-t"])
    if rc != 0:
        raise RuntimeError("Configurazione nginx non valida: " + uscita[-200:])
    sudo.esegui(["systemctl", "enable", "--now", "nginx"])
    sudo.esegui(["systemctl", "reload", "nginx"])
    log("  Sito e progetti su http://localhost:8080")

    # ----- 4. programma, pulsanti, controllo automatico
    log("Parte 4 di 5 — Programma di sincronizzazione, pulsanti e controllo ogni 30 minuti")
    programma = os.path.join(dati, "sincronizza.py")
    shutil.copyfile(risorsa("sincronizza.py"), programma)
    os.chmod(programma, 0o755)
    apps = os.path.join(casa, ".local", "share", "applications")
    os.makedirs(apps, exist_ok=True)
    rc, scrivania = esegui(["xdg-user-dir", "DESKTOP"])
    scrivania = scrivania.strip() if rc == 0 and scrivania.strip() else os.path.join(casa, "Scrivania")
    os.makedirs(scrivania, exist_ok=True)

    def pulsante(file, nome, commento, comando, icona):
        testo = ("[Desktop Entry]\nType=Application\nName=%s\nComment=%s\nExec=%s\n"
                 "Icon=%s\nTerminal=false\nCategories=Development;\n" % (nome, commento, comando, icona))
        for cartella in (apps, scrivania):
            percorso = os.path.join(cartella, file)
            with open(percorso, "w", encoding="utf-8") as f:
                f.write(testo)
            os.chmod(percorso, 0o755)
            esegui(["gio", "set", percorso, "metadata::trusted", "true"])

    pulsante("sincronizza-github.desktop", "Sincronizza con GitHub",
             "Scarica nel GitHub di casa le novità di GitHub",
             "python3 %s --gui" % programma, "emblem-synchronizing")
    pulsante("github-di-casa.desktop", "GitHub di casa", "Apre i tuoi repository (Forgejo)",
             "xdg-open http://localhost:3000/%s" % utente, "folder-remote")
    pulsante("pagine-di-casa.desktop", "Sito e progetti offline", "Apre il sito e i progetti in locale",
             "xdg-open http://localhost:8080", "web-browser")

    systemd_utente = os.path.join(casa, ".config", "systemd", "user")
    os.makedirs(systemd_utente, exist_ok=True)
    with open(os.path.join(systemd_utente, "github-di-casa.service"), "w", encoding="utf-8") as f:
        f.write("[Unit]\nDescription=GitHub di casa: controllo delle novità su GitHub\n\n"
                "[Service]\nType=oneshot\nExecStart=/usr/bin/python3 %s --controlla --notifica\n" % programma)
    with open(os.path.join(systemd_utente, "github-di-casa.timer"), "w", encoding="utf-8") as f:
        f.write("[Unit]\nDescription=GitHub di casa: controllo ogni 30 minuti\n\n"
                "[Timer]\nOnBootSec=5min\nOnUnitActiveSec=30min\nPersistent=true\n\n"
                "[Install]\nWantedBy=timers.target\n")
    esegui(["systemctl", "--user", "daemon-reload"])
    esegui(["systemctl", "--user", "enable", "--now", "github-di-casa.timer"])
    log("  Pulsanti sulla Scrivania e nel menu; controllo ogni 30 minuti attivo.")

    # ----- 5. primo caricamento
    log("Parte 5 di 5 — Primo caricamento dei repository")
    log("  Scarico tutto da GitHub (se manca la linea il primo giro salta; riprova dopo).")
    rc, uscita = esegui(["python3", programma], timeout=1800)
    for riga in (uscita or "").splitlines()[-12:]:
        log("  " + riga)
    if rc != 0:
        problemi += 1
        log("  ATTENZIONE: il primo caricamento ha segnalato avvisi (vedi sopra).")
    _esiti["problemi"] = problemi
    return problemi
