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
import os
import sys
import threading

from installa_comune import *
from installa_windows import installa_windows, _amministratore, _eleva
from installa_linux import installa_linux


# =====================================================================
def _tk():
    try:
        import tkinter as tk
        from tkinter import ttk
        return tk, ttk
    except ImportError:
        return None, None


def domande_terminale():
    print("%s %s — installazione" % (NOME, VERSIONE))
    d = {}
    d["utente_github"] = input("Nome utente GitHub (es. danilodauria): ").strip() or "danilodauria"
    d["token_github"] = getpass.getpass("Token GitHub (facoltativo, per repository privati; Invio per saltare): ").strip()
    d["utente_casa"] = input("Nome utente di casa [%s]: " % d["utente_github"]).strip() or d["utente_github"]
    d["email"] = input("Email: ").strip()
    d["password"] = getpass.getpass("Password di casa (almeno 8 caratteri): ")
    d["password2"] = getpass.getpass("Ripeti la password di casa: ")
    if not WINDOWS:
        d["password_pc"] = getpass.getpass("Password del computer (per sudo; Invio se non serve): ")
    else:
        d["password_pc"] = ""
    errori = controlla_dati(d)
    if errori:
        raise SystemExit("\n".join(errori))
    return d


def esegui_installazione(d, log):
    try:
        if WINDOWS:
            return installa_windows(d, log)
        return installa_linux(d, log)
    except Exception as e:
        log("ERRORE: %s" % e)
        _esiti["problemi"] = 1
        return 1


def finestra():
    tk, ttk = _tk()
    if not tk:
        return None
    r = tk.Tk()
    r.title("%s %s — installazione" % (NOME, VERSIONE))
    r.geometry("680x560")
    r.minsize(620, 500)

    riquadro = tk.Frame(r)
    riquadro.pack(fill="both", expand=True, padx=16, pady=12)

    tk.Label(riquadro, text="Installa il GitHub di casa completo", font=("Segoe UI", 14, "bold")).pack(anchor="w")
    testo = ("Su questo PC viene creato un «GitHub» che funziona anche senza Internet: i tuoi repository, "
             "il sito e i progetti in locale, e un pulsante che scarica da GitHub le novità.\n"
             "Servono circa 10-15 minuti la prima volta.")
    tk.Label(riquadro, text=testo, justify="left", wraplength=620).pack(anchor="w", pady=(4, 10))

    campi = {}

    def riga(etichetta, chiave, segreto=False, aiuto=""):
        tk.Label(riquadro, text=etichetta, anchor="w").pack(fill="x", pady=(6, 0))
        v = tk.StringVar()
        e = tk.Entry(riquadro, textvariable=v, show=("•" if segreto else ""), width=50)
        e.pack(fill="x")
        campi[chiave] = v
        if aiuto:
            tk.Label(riquadro, text=aiuto, fg="#4f5c68", wraplength=620, justify="left").pack(anchor="w")
        return e

    riga("Nome utente GitHub (il tuo account su GitHub)", "utente_github", aiuto="Per esempio: danilodauria")
    riga("Token GitHub (facoltativo: serve solo per i repository privati)", "token_github",
         aiuto="Si crea su github.com › Impostazioni › Developer settings › Personal access tokens. Lascia vuoto se i repository sono pubblici.")
    riga("Nome utente di casa (per accedere su questo PC)", "utente_casa", aiuto="Se vuoto, si usa lo stesso nome di GitHub.")
    riga("Email", "email")
    riga("Password di casa (almeno 8 caratteri)", "password", segreto=True,
         aiuto="Vale solo per il GitHub di casa su questo PC, non c'entra con GitHub.")
    riga("Ripeti la password di casa", "password2", segreto=True)
    if not WINDOWS:
        riga("Password del computer (serve per installare i programmi)", "password_pc", segreto=True,
             aiuto="È la password con cui accedi a questo PC Linux. Se l'amministratore non la chiede, lascia vuoto.")

    avviso = tk.Label(riquadro, text="", fg="#b3261e", justify="left", wraplength=620)
    avviso.pack(anchor="w", pady=(8, 0))
    pulsanti = tk.Frame(riquadro)
    pulsanti.pack(fill="x", pady=(10, 0))
    stato = tk.Label(riquadro, text="", fg="#1b5e20", justify="left", wraplength=620)
    stato.pack(anchor="w", pady=(8, 0))

    modulo = tk.Frame(riquadro)
    registro = tk.Text(riquadro, height=14, font=("Consolas", 9), wrap="word")

    def avvia():
        d = {k: v.get().strip() for k, v in campi.items()}
        if not d.get("utente_casa"):
            d["utente_casa"] = d["utente_github"]
        errori = controlla_dati(d)
        if errori:
            avviso.config(text="\n".join(errori))
            return
        avviso.config(text="")
        tasto.config(state="disabled")
        modulo.pack_forget()
        registro.pack(fill="both", expand=True, pady=(8, 0))
        import queue
        coda = queue.Queue()

        def scrivi(t):
            coda.put(t)

        def lavoro():
            esito = esegui_installazione(d, scrivi)
            coda.put(("__fine__", esito))

        def guarda():
            try:
                while True:
                    voce = coda.get_nowait()
                    if isinstance(voce, tuple) and voce[0] == "__fine__":
                        tasto.config(state="normal", text="Chiudi", command=r.destroy)
                        if voce[1] == 0:
                            stato.config(text="Tutto pronto!  GitHub di casa: http://localhost:3000/%s  ·  Sito e progetti: "
                                              "http://localhost:8080  ·  Guarda i pulsanti sulla Scrivania."
                                              % d["utente_casa"], fg="#1b5e20")
                            fine_buona()
                        else:
                            stato.config(text="Installazione finita con avvisi: leggi le righe qui sopra.", fg="#b3261e")
                        return
                    registro.insert("end", str(voce) + "\n")
                    registro.see("end")
            except queue.Empty:
                pass
            r.after(200, guarda)

        threading.Thread(target=lavoro, daemon=True).start()
        r.after(200, guarda)

    tasto = tk.Button(pulsanti, text="Installa ora", command=avvia, bg="#e8702a", fg="white", width=18)
    tasto.pack(side="left")
    tk.Button(pulsanti, text="Annulla", command=r.destroy).pack(side="right")

    def apri(sito):
        import webbrowser
        try:
            webbrowser.open(sito)
        except Exception:
            pass

    aperti = tk.Frame(riquadro)

    def fine_buona():
        tk.Button(aperti, text="Apri GitHub di casa", command=lambda: apri("http://localhost:3000/%s" % campi["utente_casa"].get().strip())).pack(side="left")
        tk.Button(aperti, text="Apri sito e progetti", command=lambda: apri("http://localhost:8080")).pack(side="left", padx=8)
        aperti.pack(anchor="w", pady=(8, 0))

    r.mainloop()
    return _esiti["problemi"]


def main():
    pa = argparse.ArgumentParser(description="Installa il GitHub di casa completo (Windows 10/11 e Linux)")
    pa.add_argument("--versione", action="store_true", help="mostra la versione ed esce")
    pa.add_argument("--console", action="store_true", help="chiedi i dati nel terminale, senza finestra")
    pa.add_argument("--prova", action="store_true", help="controlla i dati e mostra il piano, senza installare")
    a = pa.parse_args()

    if a.versione:
        stampa("%s %s" % (NOME, VERSIONE))
        return 0

    if a.prova:
        d = domande_terminale()
        errori = controlla_dati(d)
        if errori:
            stampa("\n".join(errori))
            return 1
        stampa("Dati validi. Sistema: %s. Il programma installerebbe: %s, l'utente di casa «%s», i pulsanti "
               "e il controllo ogni 30 minuti." % ("Windows" if WINDOWS else "Linux",
                                                    "Gitea" if WINDOWS else "Forgejo", d["utente_casa"]))
        return 0

    if a.console or not _tk()[0]:
        d = domande_terminale()
        return esegui_installazione(d, stampa)

    if WINDOWS and not _amministratore():
        # Su Windows serve l'amministratore: riapriamo subito lo stesso programma con i permessi
        # (finestra del Controllo account utente), prima di chiedere i dati.
        if _eleva():
            return 0
        tk, _ = _tk()
        if tk:
            from tkinter import messagebox
            radice = tk.Tk()
            radice.withdraw()
            messagebox.showerror(NOME, "Servono i permessi di amministratore per installare il GitHub di casa.")
            radice.destroy()
        return 1

    esito = finestra()
    return 1 if esito else 0


if __name__ == "__main__":
    sys.exit(main())
