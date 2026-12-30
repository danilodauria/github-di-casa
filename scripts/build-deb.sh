#!/bin/sh
# Costruisce il pacchetto Debian di GitHub di casa. Autore: Danilo D'Auria - licenza MIT.
set -eu
TAG="${TAG:-${GITHUB_REF_NAME:-v1.0.0}}"
python3 scripts/componi.py
VER="${TAG#v}"
PKG="github-di-casa_${VER}_all"
rm -rf "$PKG" GitHubDiCasa-Linux.deb
mkdir -p "$PKG/DEBIAN" \
         "$PKG/usr/bin" \
         "$PKG/usr/share/github-di-casa" \
         "$PKG/usr/share/applications" \
         "$PKG/usr/share/doc/github-di-casa"

cp installa.py installa_comune.py installa_windows.py installa_windows_ps.py \
   installa_linux.py installa_linux_servizi.py sincronizza.py server_pagine.py \
   "$PKG/usr/share/github-di-casa/"
cp LICENSE README.md "$PKG/usr/share/doc/github-di-casa/"

printf '%s\n' '#!/bin/sh' 'exec python3 /usr/share/github-di-casa/installa.py "$@"' > "$PKG/usr/bin/github-di-casa-installa"
chmod 755 "$PKG/usr/bin/github-di-casa-installa"
chmod 644 "$PKG/usr/share/github-di-casa/"*.py

cat > "$PKG/usr/share/applications/github-di-casa-installa.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Installa GitHub di casa
GenericName=GitHub offline
Comment=Installa in automatico il tuo GitHub di casa (Forgejo + pagine locali + sincronizzazione)
Exec=github-di-casa-installa
Icon=folder-remote
Terminal=false
Categories=Development;Utility;
Keywords=github;git;forgejo;offline;casa;
StartupNotify=true
DESKTOP

{
  printf '%s\n' "Package: github-di-casa"
  printf '%s\n' "Version: ${VER}"
  printf '%s\n' "Section: utils"
  printf '%s\n' "Priority: optional"
  printf '%s\n' "Architecture: all"
  printf '%s\n' "Depends: python3 (>= 3.8), python3-tk, git, curl"
  printf '%s\n' "Installed-Size: $(du -sk "$PKG" | cut -f1)"
  printf '%s\n' "Maintainer: Danilo D'Auria <danilodauria.site@gmail.com>"
  printf '%s\n' "Homepage: https://github.com/danilodauria/github-di-casa"
  printf '%s\n' "Description: Il GitHub di casa: installa e configura tutto in automatico"
  printf '%s\n' " Installa Forgejo (il GitHub di casa), le pagine web locali del sito e dei"
  printf '%s\n' " progetti (porta 8080), il pulsante di sincronizzazione con GitHub e il"
  printf '%s\n' " controllo automatico ogni 30 minuti. Funziona anche senza Internet."
} > "$PKG/DEBIAN/control"

dpkg-deb --root-owner-group --build "$PKG"
mv "${PKG}.deb" GitHubDiCasa-Linux.deb
echo "Creato: GitHubDiCasa-Linux.deb"
