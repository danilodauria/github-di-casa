#!/usr/bin/env python3
"""Rimette insieme i sorgenti di sincronizza.py (le parti in sorgenti/)
e ricrea sincronizza.py nella cartella principale. Serve alla compilazione.

Uso: python3 scripts/componi.py
Autore: Danilo D'Auria · codice MIT.
"""
import glob
import os

QUI = os.path.dirname(os.path.abspath(__file__))
RADICE = os.path.dirname(QUI)
parti = sorted(glob.glob(os.path.join(RADICE, "sorgenti", "sincronizza.py.*")))
if not parti:
    raise SystemExit("Nessuna parte in sorgenti/: sincronizza.py non può essere ricreato.")
destinazione = os.path.join(RADICE, "sincronizza.py")
with open(destinazione, "w", encoding="utf-8", newline="") as out:
    for parte in parti:
        with open(parte, encoding="utf-8", newline="") as f:
            out.write(f.read())
print("Creato sincronizza.py da %d parti (%d byte)." % (len(parti), os.path.getsize(destinazione)))
