#!/usr/bin/env bash
# install.sh : installe Rouge Encre (GTK 3, GTK 4 / libadwaita, GNOME Shell).
#
#   ./install.sh              installe, sauvegarde l'existant avant d'écrire
#   ./install.sh --watch      idem + service utilisateur qui suit color-scheme
#   ./install.sh --uninstall  désinstalle et restaure les sauvegardes
#   --yes                     pas de confirmation interactive
#
# Chemins : XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME, XDG_BIN_HOME.
# Sauvegardes : $XDG_STATE_HOME/rouge-encre/backup/<horodatage>/
# Journal     : $XDG_STATE_HOME/rouge-encre/manifest.txt
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/rouge-encre"
BIN_DIR="${XDG_BIN_HOME:-$HOME/.local/bin}"
DATA_DIR="$DATA_HOME/rouge-encre"
THEMES_DIR="$DATA_HOME/themes"
UNIT_DIR="$CONFIG_DIR/systemd/user"
MANIFEST="$STATE_DIR/manifest.txt"
STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_DIR="$STATE_DIR/backup/$STAMP"

MODE=install
WATCH=0
ASSUME_YES=0
for arg in "$@"; do
  case "$arg" in
    --uninstall) MODE=uninstall ;;
    --watch) WATCH=1 ;;
    --yes|-y) ASSUME_YES=1 ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "option inconnue : $arg" >&2; exit 1 ;;
  esac
done

confirm() {
  [[ "$ASSUME_YES" == 1 ]] && return 0
  read -r -p "$1 [o/N] " reply
  [[ "$reply" =~ ^[oOyY]$ ]]
}

# Déplace un élément existant dans la sauvegarde et le consigne dans le journal.
backup_existing() {
  local path="$1"
  if [[ -L "$path" ]]; then
    printf 'link\t%s\t%s\n' "$path" "$(readlink "$path")" >> "$MANIFEST_NEW"
    rm -f "$path"
  elif [[ -e "$path" ]]; then
    local dest="$BACKUP_DIR$path"
    mkdir -p "$(dirname "$dest")"
    mv "$path" "$dest"
    printf 'restore\t%s\t%s\n' "$path" "$dest" >> "$MANIFEST_NEW"
    echo "  sauvegardé : $path -> $dest"
  fi
}

# Consigne un élément créé par nous, pour qu'il soit retiré à la désinstallation.
record_created() {
  printf 'remove\t%s\n' "$1" >> "$MANIFEST_NEW"
}

# Crée un thème GTK complet (index.theme + gtk-3.0 + gtk-4.0), sélectionnable comme G-OS.
# $1 = nom du thème, $2 = suffixe des fichiers sources ("" clair, "-dark" sombre).
install_gtk_theme() {
  local name="$1" suffix="$2" dir="$THEMES_DIR/$1"
  install -D -m 644 "$REPO/gtk-3.0/gtk${suffix}.css" "$dir/gtk-3.0/gtk.css"
  install -D -m 644 "$REPO/gtk-4.0/gtk${suffix}.css" "$dir/gtk-4.0/gtk.css"
  mkdir -p "$dir"
  cat > "$dir/index.theme" <<EOF
[Desktop Entry]
Type=X-GNOME-Metatheme
Name=$name
Comment=Rouge Encre : thème GTK 3 et GTK 4 (généré par install.sh)
Encoding=UTF-8

[X-GNOME-Metatheme]
GtkTheme=$name
EOF
  record_created "$dir"
  echo "  $dir (gtk-3.0, gtk-4.0)"
}

check_build() {
  local missing=0
  for f in gtk-3.0/gtk.css gtk-3.0/gtk-dark.css gtk-4.0/gtk.css gtk-4.0/gtk-dark.css \
           gnome-shell/gnome-shell.css gnome-shell/dark/gnome-shell.css scripts/rouge-encre-scheme; do
    [[ -f "$REPO/$f" ]] || { echo "fichier manquant : $f (lancer python3 build.py)" >&2; missing=1; }
  done
  [[ "$missing" == 0 ]] || exit 1
}

do_install() {
  check_build
  echo "Rouge Encre : installation depuis $REPO"
  echo "Contrôle des contrastes :"
  python3 -I "$REPO/build.py" --check | grep -v ' OK ' | sed 's/^/  /'

  if [[ -e "$CONFIG_DIR/gtk-4.0/gtk.css" && ! -L "$CONFIG_DIR/gtk-4.0/gtk.css" ]]; then
    echo "Attention : $CONFIG_DIR/gtk-4.0/gtk.css existe et sera sauvegardé."
    echo "           Il peut être géré par un autre outil (par ex. une synchronisation de thème)."
  fi
  confirm "Continuer ?" || { echo "annulé."; exit 1; }

  mkdir -p "$STATE_DIR" "$BACKUP_DIR"
  MANIFEST_NEW="$(mktemp)"
  trap 'rm -f "$MANIFEST_NEW"' EXIT

  echo "Fichiers de variantes GTK :"
  for f in gtk-3.0/gtk.css gtk-3.0/gtk-dark.css gtk-4.0/gtk.css gtk-4.0/gtk-dark.css; do
    local_target="$DATA_DIR/$f"
    backup_existing "$local_target"
    install -D -m 644 "$REPO/$f" "$local_target"
    record_created "$local_target"
    echo "  $local_target"
  done

  echo "Thèmes GNOME Shell :"
  backup_existing "$THEMES_DIR/RougeEncre"
  install -D -m 644 "$REPO/gnome-shell/gnome-shell.css" "$THEMES_DIR/RougeEncre/gnome-shell/gnome-shell.css"
  record_created "$THEMES_DIR/RougeEncre"
  backup_existing "$THEMES_DIR/RougeEncre-Dark"
  install -D -m 644 "$REPO/gnome-shell/dark/gnome-shell.css" "$THEMES_DIR/RougeEncre-Dark/gnome-shell/gnome-shell.css"
  record_created "$THEMES_DIR/RougeEncre-Dark"
  echo "  $THEMES_DIR/RougeEncre et $THEMES_DIR/RougeEncre-Dark"

  echo "Thèmes GTK sélectionnables (Apparence / Tweaks) :"
  install_gtk_theme RougeEncre ""
  install_gtk_theme RougeEncre-Dark "-dark"

  echo "Commande de bascule :"
  install -D -m 755 "$REPO/scripts/rouge-encre-scheme" "$BIN_DIR/rouge-encre-scheme"
  record_created "$BIN_DIR/rouge-encre-scheme"
  echo "  $BIN_DIR/rouge-encre-scheme"

  echo "Liens GTK 3 et GTK 4 (variante selon le réglage actuel) :"
  for gtk in gtk-3.0 gtk-4.0; do
    backup_existing "$CONFIG_DIR/$gtk/gtk.css"
    record_created "$CONFIG_DIR/$gtk/gtk.css"
  done
  local variant=light
  if command -v gsettings >/dev/null && gsettings get org.gnome.desktop.interface color-scheme 2>/dev/null | grep -q prefer-dark; then
    variant=dark
  fi
  # rouge-encre-scheme pose les liens selon la variante demandée.
  XDG_DATA_HOME="$DATA_HOME" XDG_CONFIG_HOME="$CONFIG_DIR" "$BIN_DIR/rouge-encre-scheme" "$variant"

  if [[ "$WATCH" == 1 ]]; then
    mkdir -p "$UNIT_DIR"
    unit="$UNIT_DIR/rouge-encre-scheme.service"
    cat > "$unit" <<EOF
[Unit]
Description=Rouge Encre : suit color-scheme et bascule GTK et GNOME Shell
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart=$BIN_DIR/rouge-encre-scheme watch
Restart=on-failure

[Install]
WantedBy=graphical-session.target
EOF
    record_created "$unit"
    systemctl --user daemon-reload
    systemctl --user enable --now rouge-encre-scheme.service
    echo "Service utilisateur activé : rouge-encre-scheme.service"
  fi

  cat "$MANIFEST_NEW" >> "$MANIFEST"
  rm -f "$MANIFEST_NEW"
  trap - EXIT

  cat <<EOF

Installation terminée. Étapes suivantes :
  1. Activer l'extension « User Themes » (extensions.gnome.org ou gestionnaire d'extensions),
     puis choisir RougeEncre ou RougeEncre-Dark dans Extensions > User Themes.
  2. Bascule manuelle : rouge-encre-scheme light | dark   (état : rouge-encre-scheme status)
  3. Bascule automatique : relancer avec --watch, ou lancer  rouge-encre-scheme watch.
  4. Les applications GTK déjà ouvertes peuvent devoir être relancées (non vérifié ici).
  Désinstallation : $REPO/install.sh --uninstall
EOF
}

do_uninstall() {
  [[ -f "$MANIFEST" ]] || { echo "aucune installation Rouge Encre trouvée ($MANIFEST)."; exit 0; }
  echo "Désinstallation : les éléments créés seront retirés et les sauvegardes restaurées."
  confirm "Continuer ?" || { echo "annulé."; exit 1; }

  if [[ -f "$UNIT_DIR/rouge-encre-scheme.service" ]]; then
    systemctl --user disable --now rouge-encre-scheme.service 2>/dev/null || true
  fi

  # Traitement dans l'ordre inverse de l'installation.
  tac "$MANIFEST" | while IFS=$'\t' read -r kind a b; do
    case "$kind" in
      remove)
        if [[ -e "$a" || -L "$a" ]]; then rm -rf "$a"; echo "  retiré : $a"; fi ;;
      link)
        # Ancien lien : le restaurer tel quel.
        if [[ -L "$a" ]]; then rm -f "$a"; fi
        ln -sfn "$b" "$a"; echo "  lien restauré : $a -> $b" ;;
      restore)
        if [[ -e "$b" || -L "$b" ]]; then
          rm -rf "$a"
          mkdir -p "$(dirname "$a")"
          mv "$b" "$a"
          echo "  restauré : $a"
        fi ;;
    esac
  done
  rm -f "$MANIFEST"
  echo "Désinstallation terminée. Les sauvegardes restent dans $STATE_DIR/backup/ pour contrôle."
}

case "$MODE" in
  install) do_install ;;
  uninstall) do_uninstall ;;
esac
