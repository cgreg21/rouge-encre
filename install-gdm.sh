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
DEST="${DESTDIR:-}"

[[ -n "$DEST" || $EUID == 0 ]] || { echo "à lancer avec sudo" >&2; exit 1; }

case "${1:-}" in
  "")
    [[ -s "$SRC/gnome-shell-dark.css" ]] || { echo "fichier manquant : $SRC/gnome-shell-dark.css (lancer python3 build.py)" >&2; exit 1; }
    install -d -m 755 "$DEST$THEME" "$DEST$THEME/gdm" "$DEST$UNIT"
    install -m 644 "$SRC/gnome-shell-dark.css" "$DEST$THEME/gdm/gnome-shell-dark.css"
    rm -f "$DEST$THEME/gdm/fond"
    if [[ -f "$SRC/fond" ]]; then install -m 644 "$SRC/fond" "$DEST$THEME/gdm/fond"; fi
    printf '[Service]\nEnvironment=G_RESOURCE_OVERLAYS=/org/gnome/shell/theme=%s/gdm\n' "$THEME" \
      > "$DEST$UNIT/rouge-encre.conf"
    chmod 644 "$DEST$UNIT/rouge-encre.conf"
    if [[ -z "$DEST" ]] && command -v restorecon >/dev/null; then restorecon -R "$THEME" "$UNIT"; fi
    echo "Installé. Visible au prochain démarrage." ;;
  --uninstall)
    rm -f "$DEST$UNIT/rouge-encre.conf" "$DEST$THEME/gdm/gnome-shell-dark.css" "$DEST$THEME/gdm/fond"
    for d in "$UNIT" "$THEME/gdm" "$THEME"; do rmdir "$DEST$d" 2>/dev/null || true; done
    echo "Thème d'origine rétabli. Visible au prochain démarrage." ;;
  *) echo "option inconnue : $1" >&2; exit 1 ;;
esac
