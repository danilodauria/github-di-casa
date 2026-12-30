#!/usr/bin/env python3
# =====================================================================
#  installa_comune.py — parti comuni dell'installatore di GitHub di casa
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
#  Usato da installa.py, installa_windows.py e installa_linux.py.
# =====================================================================
import os
import re
import subprocess
import sys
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
    if token and not re.match(r"^(ghp_|gho_|github_pat_)[A-Za-z0-9_]+$", token):
        errori.append("Il token GitHub (facoltativo) deve iniziare con ghp_, gho_ o github_pat_.")
    return errori


def token_da_output(uscita):
    """Cerca la chiave (40 caratteri esadecimali) nell'output di Gitea/Forgejo."""
    for riga in reversed((uscita or "").splitlines()):
        riga = riga.strip()
        if re.match(r"^[0-9a-fA-F]{40}$", riga):
            return riga
    return ""
