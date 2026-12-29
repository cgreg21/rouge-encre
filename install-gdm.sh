#!/usr/bin/env bash
# install-gdm.sh : applique Rouge Encre (sombre) à l'écran de connexion GDM.
#
#   sudo ./install-gdm.sh              installe
#   sudo ./install-gdm.sh --uninstall  revient au thème d'origine
#
# Aucun fichier de GNOME n'est modifié. DESTDIR=<dossier> : essai sans root.
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/gdm"
THEME=/usr/local/share/rouge-encre
UNIT=/etc/systemd/user/org.gnome.Shell@gdm.service.d
UUID=rouge-encre-gdm@local
EXT=/usr/local/share/gnome-shell/extensions/$UUID
DCONF=/etc/dconf/db/gdm.d
PROFIL=/etc/dconf/profile/gdm
MARQUE="# Ajouté par rouge-encre"
DEST="${DESTDIR:-}"

[[ -n "$DEST" || $EUID == 0 ]] || { echo "à lancer avec sudo" >&2; exit 1; }

maj_dconf() { if [[ -z "$DEST" ]]; then dconf update; fi; }

case "${1:-}" in
  "")
    [[ -s "$SRC/gnome-shell-dark.css" ]] || { echo "fichier manquant : $SRC/gnome-shell-dark.css (lancer python3 build.py)" >&2; exit 1; }
    for f in metadata.json extension.js; do
      [[ -s "$SRC/extension/$f" ]] || { echo "fichier manquant : $SRC/extension/$f" >&2; exit 1; }
    done
    install -d -m 755 "$DEST$THEME" "$DEST$THEME/gdm" "$DEST$UNIT" "$DEST$EXT" "$DEST$DCONF"
    install -m 644 "$SRC/gnome-shell-dark.css" "$DEST$THEME/gdm/gnome-shell-dark.css"
    rm -f "$DEST$THEME/gdm/fond"
    if [[ -f "$SRC/fond" ]]; then install -m 644 "$SRC/fond" "$DEST$THEME/gdm/fond"; fi
    printf '[Service]\nEnvironment=G_RESOURCE_OVERLAYS=/org/gnome/shell/theme=%s/gdm\n' "$THEME" \
      > "$DEST$UNIT/rouge-encre.conf"
    chmod 644 "$DEST$UNIT/rouge-encre.conf"
    # Disposition macOS : extension chargée par l'écran de connexion seulement
    install -m 644 "$SRC/extension/metadata.json" "$SRC/extension/extension.js" "$DEST$EXT/"
    printf "[org/gnome/shell]\nenabled-extensions=['%s']\n" "$UUID" > "$DEST$DCONF/90-rouge-encre"
    chmod 644 "$DEST$DCONF/90-rouge-encre"
    # Fedora lit gdm.d d'origine ; Arch et CachyOS non : il leur faut un profil dans /etc.
    if [[ ! -f "$DEST$PROFIL" ]]; then
      if ! grep -qx 'system-db:gdm' "$DEST/usr/share/dconf/profile/gdm" 2>/dev/null; then
        install -d -m 755 "$DEST$(dirname "$PROFIL")"
        printf '%s\nuser-db:user\nsystem-db:gdm\nfile-db:/usr/share/gdm/greeter-dconf-defaults\n' "$MARQUE" > "$DEST$PROFIL"
        chmod 644 "$DEST$PROFIL"
      fi
    elif ! grep -qx 'system-db:gdm' "$DEST$PROFIL"; then
      echo "Attention : ajouter la ligne « system-db:gdm » à $PROFIL, sinon la disposition ne s'affichera pas." >&2
    fi
    maj_dconf
    if [[ -z "$DEST" ]] && command -v restorecon >/dev/null; then
      restorecon -R "$THEME" "$UNIT" "$EXT" "$DCONF"
    fi
    echo "Installé. Visible au prochain démarrage." ;;
  --uninstall)
    rm -f "$DEST$UNIT/rouge-encre.conf" "$DEST$THEME/gdm/gnome-shell-dark.css" "$DEST$THEME/gdm/fond"
    rm -f "$DEST$EXT/metadata.json" "$DEST$EXT/extension.js" "$DEST$DCONF/90-rouge-encre"
    if grep -qxF "$MARQUE" "$DEST$PROFIL" 2>/dev/null; then rm -f "$DEST$PROFIL"; fi
    maj_dconf
    for d in "$UNIT" "$THEME/gdm" "$THEME" "$EXT"; do rmdir "$DEST$d" 2>/dev/null || true; done
    echo "Thème d'origine rétabli. Visible au prochain démarrage." ;;
  *) echo "option inconnue : $1" >&2; exit 1 ;;
esac
