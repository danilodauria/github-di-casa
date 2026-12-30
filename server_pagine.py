#!/usr/bin/env python3
# =====================================================================
#  server_pagine.py — serve il sito e i progetti del GitHub di casa
#  su http://localhost:8080 (su Windows; su Linux lo fa nginx).
#
#  Come GitHub Pages: il sito alla radice, ogni progetto in /nome/.
#  I collegamenti scritti per esteso verso danilodauria.github.io
#  vengono riportati qui, così le pagine si navigano anche offline.
#
#  Uso:  pythonw server_pagine.py   (parte da solo all'accesso a Windows)
#        python  server_pagine.py --cartella CARTELLA --porta 8080
# =====================================================================
import argparse
import functools
import http.server
import json
import os
import socketserver
import sys

SITO = b"https://danilodauria.github.io/"
TESTUALI = ("text/", "application/javascript", "application/json", "application/xml",
            "application/manifest+json", "image/svg+xml")


def cartella_predefinita():
    cfg = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "github-di-casa", "config.json")
    try:
        with open(cfg, encoding="utf-8") as f:
            return json.load(f)["cartella_pagine"]
    except (OSError, ValueError, KeyError):
        return os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "github-di-casa", "pagine", "pubblico")


class Gestore(http.server.SimpleHTTPRequestHandler):
    extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map, **{
        ".js": "application/javascript", ".mjs": "application/javascript", ".json": "application/json",
        ".webmanifest": "application/manifest+json", ".svg": "image/svg+xml", ".wasm": "application/wasm",
        ".woff2": "font/woff2", ".pdf": "application/pdf", ".mp3": "audio/mpeg", ".md": "text/plain; charset=utf-8"})

    def log_message(self, *a):
        pass                                   # nessun registro: è un server di casa

    def send_head(self):
        percorso = self.translate_path(self.path)
        # come nginx: /pagina  ->  /pagina.html  se esiste
        if not os.path.exists(percorso) and os.path.exists(percorso + ".html"):
            self.path = self.path.split("?")[0] + ".html"
            percorso += ".html"
        if os.path.basename(percorso).startswith(".") and os.path.basename(percorso) != ".well-known":
            self.send_error(403)
            return None
        if os.path.isdir(percorso):
            indice = os.path.join(percorso, "index.html")
            if not self.path.split("?")[0].endswith("/") or not os.path.isfile(indice):
                return super().send_head()      # aggiunge la «/» finale o elenca la cartella
            percorso = indice
        if not os.path.isfile(percorso):
            return super().send_head()
        tipo = self.guess_type(percorso)
        if not tipo.startswith(TESTUALI):
            return super().send_head()
        try:
            with open(percorso, "rb") as f:
                dati = f.read().replace(SITO, b"/")
        except OSError:
            self.send_error(404)
            return None
        self.send_response(200)
        self.send_header("Content-Type", tipo if "charset" in tipo or not tipo.startswith("text/") else tipo + "; charset=utf-8")
        self.send_header("Content-Length", str(len(dati)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        import io
        return io.BytesIO(dati)

    def send_error(self, code, message=None, explain=None):
        pagina = os.path.join(self.directory, "404.html")
        if code == 404 and os.path.isfile(pagina):
            with open(pagina, "rb") as f:
                dati = f.read().replace(SITO, b"/")
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(dati)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(dati)
            return
        super().send_error(code, message, explain)


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    pa = argparse.ArgumentParser(description="Pagine locali del GitHub di casa")
    pa.add_argument("--cartella", default=None)
    pa.add_argument("--porta", type=int, default=8080)
    pa.add_argument("--solo-questo-pc", action="store_true", help="non raggiungibile dagli altri dispositivi")
    a = pa.parse_args()
    cartella = a.cartella or cartella_predefinita()
    os.makedirs(cartella, exist_ok=True)
    gestore = functools.partial(Gestore, directory=cartella)
    try:
        srv = Server(("127.0.0.1" if a.solo_questo_pc else "0.0.0.0", a.porta), gestore)
    except OSError:
        sys.exit("La porta %d è già occupata: il server è probabilmente già acceso." % a.porta)
    if sys.stdout:
        print("Pagine di casa su http://localhost:%d  (cartella %s)" % (a.porta, cartella))
    srv.serve_forever()


if __name__ == "__main__":
    main()
