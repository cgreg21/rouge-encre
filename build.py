#!/usr/bin/env python3
"""Génère les CSS du thème Rouge Encre à partir de palette.json.

Python 3 uniquement (aucune dépendance externe).

Usage:
  python3 build.py --variant light     # variante claire seulement
  python3 build.py --variant dark      # variante sombre seulement
  python3 build.py --variant all       # les deux (défaut)
  python3 build.py --check             # contrastes seulement, n'écrit rien

Le build échoue (code 1) si un couple texte/fond ou non-texte n'atteint pas
le seuil WCAG déclaré dans palette.json. Ne rien générer en cas d'échec.

La base GNOME Shell (gnome-shell-light.css / gnome-shell-dark.css) est extraite
du gresource installé. Emplacement : variable GNOME_SHELL_THEME_GRESOURCE, sinon
chaque dossier de XDG_DATA_DIRS (défaut /usr/local/share:/usr/share).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent
PALETTE = ROOT / "palette.json"
OUT = ROOT  # les fichiers sont écrits à côté de build.py


# --------------------------------------------------------------------------
# Couleurs
# --------------------------------------------------------------------------

def parse_color(value):
    """'#RRGGBB' ou 'rgba(r, g, b, a)' -> (r, g, b, a) avec r,g,b dans 0..255."""
    value = value.strip()
    if value.startswith("#"):
        h = value[1:]
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 1.0)
    m = re.fullmatch(r"rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([\d.]+)\s*\)", value)
    if not m:
        raise ValueError(f"couleur non reconnue : {value!r}")
    return (int(m[1]), int(m[2]), int(m[3]), float(m[4]))


def to_css(rgba):
    r, g, b, a = rgba
    if a >= 1.0:
        return "#{:02X}{:02X}{:02X}".format(r, g, b)
    return f"rgba({r}, {g}, {b}, {a:g})"


def blend(fg, bg):
    """Compose fg (éventuellement translucide) sur bg opaque."""
    fr, fgc, fb, fa = fg
    br, bgc, bb, _ = bg
    return (
        round(fr * fa + br * (1 - fa)),
        round(fgc * fa + bgc * (1 - fa)),
        round(fb * fa + bb * (1 - fa)),
        1.0,
    )


def luminance(rgba):
    def lin(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgba[:3]
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# --------------------------------------------------------------------------
# Résolution des rôles
# --------------------------------------------------------------------------

def resolve_roles(palette, variant):
    """Retourne {rôle: valeur CSS} pour une variante, translucidité appliquée."""
    roles = dict(palette[variant])
    for role, alpha in palette.get("transparency", {}).get(variant, {}).items():
        if role.startswith("_"):
            continue
        r, g, b, _ = parse_color(roles[role])
        roles[role] = f"rgba({r}, {g}, {b}, {alpha:g})"
    return roles


def resolve_value(roles, value):
    """Une valeur de mapping est un nom de rôle ou une couleur littérale."""
    if value in roles:
        return roles[value]
    return value


def opaque_color(roles, name, opaque_roles):
    """Couleur opaque effective d'un rôle.

    Une surface translucide est composée sur le fond opaque 'bg' de la même
    variante : c'est le cas le plus défavorable sans fond d'écran connu.
    """
    if "_over_" in name:
        base_name, over = name.split("_over_")
        return blend(parse_color(roles[base_name]), opaque_color(roles, over, opaque_roles))
    c = parse_color(roles[name])
    if c[3] < 1.0:
        return blend(c, parse_color(opaque_roles["bg"]))
    return c


# --------------------------------------------------------------------------
# Contrastes
# --------------------------------------------------------------------------

def run_checks(palette, variant, roles):
    """Retourne (lignes, nb_échecs)."""
    lines = []
    failures = 0
    groups = [
        ("texte", palette["contrast_checks"]),
        ("non-texte", palette["non_text_checks"]),
    ]
    for label, checks in groups:
        for fg_name, bg_name, minimum, note in checks:
            if fg_name not in roles and "_over_" not in fg_name:
                lines.append(f"[{variant}] ERREUR rôle inconnu {fg_name}")
                failures += 1
                continue
            try:
                bg = opaque_color(roles, bg_name, palette[variant])
                fg = opaque_color(roles, fg_name, palette[variant])
            except KeyError as err:
                lines.append(f"[{variant}] ERREUR rôle inconnu {err}")
                failures += 1
                continue
            ratio = contrast(fg, bg)
            ok = ratio >= minimum
            if not ok:
                failures += 1
            status = "OK  " if ok else "ÉCHEC"
            lines.append(
                f"[{variant}] {status} {ratio:5.2f}:1 (min {minimum}) "
                f"{fg_name} sur {bg_name} — {note}"
            )
    if variant == "dark":
        # Verre de l'écran de connexion : pire cas, un fond d'écran entièrement blanc
        r, g, b, _ = parse_color(palette["dark"]["bg"])
        glass = blend((r, g, b, palette["glass"]["opacity"]), parse_color("#FFFFFF"))
        ratio = contrast(parse_color(palette["dark"]["text"]), glass)
        ok = ratio >= 4.5
        failures += not ok
        lines.append(f"[{variant}] {'OK  ' if ok else 'ÉCHEC'} {ratio:5.2f}:1 (min 4.5) "
                     "text sur verre — écran de connexion, fond blanc")
    # Date et heure translucides : grand texte, 3:1 sur le fond de la variante
    bg = parse_color(palette[variant]["bg"])
    ratio = contrast(blend(parse_color(clock_color(palette, variant)), bg), bg)
    ok = ratio >= 3.0
    failures += not ok
    lines.append(f"[{variant}] {'OK  ' if ok else 'ÉCHEC'} {ratio:5.2f}:1 (min 3.0) "
                 "date et heure translucides — écran de connexion")
    return lines, failures


# --------------------------------------------------------------------------
# Génération GTK 4 / libadwaita
# --------------------------------------------------------------------------

# GTK 4 / libadwaita : l'accent suit la couleur d'accentuation GNOME. Les rôles d'accent pointent vers les
# couleurs que libadwaita calcule à partir du réglage système, au lieu d'une couleur fixe.
GTK4_ACCENT_VARS = ("accent_bg_color", "accent_fg_color", "accent_color")
GTK4_ACCENT_ROLES = {
    "accent": "@accent_bg_color",
    "accent_text": "@accent_fg_color",
    "accent_color": "@accent_color",
    "accent_pressed": "shade(@accent_bg_color, 0.8)",
    "accent_soft": "alpha(@accent_bg_color, 0.12)",
    "accent_glow": "alpha(@accent_bg_color, 0.22)",
    "focus_ring": "alpha(@accent_bg_color, 0.45)",
}

# GNOME Shell : l'accent est la variable -st-accent-color, fournie par le Shell selon le réglage système.
SHELL_ACCENT_ROLES = {
    "accent": "-st-accent-color",
    "accent_text": "-st-accent-fg-color",
    "accent_color": "-st-accent-color",
    "accent_pressed": "st-darken(-st-accent-color, 20%)",
    "accent_soft": "st-transparentize(-st-accent-color, 0.88)",
    "accent_glow": "st-transparentize(-st-accent-color, 0.78)",
    "focus_ring": "st-transparentize(-st-accent-color, 0.55)",
}


def define_block(palette, roles, variant):
    """Bloc @define-color : variables libadwaita + variables Rouge Encre."""
    lines = []
    for var, role in palette["libadwaita"].items():
        if var.startswith("_") or var in GTK4_ACCENT_VARS:
            continue
        lines.append(f"@define-color {var} {resolve_value(roles, role)};")
    lines.append(f"@define-color rouge_soft {roles['accent_soft']};")
    lines.append(f"@define-color rouge_glow {roles['accent_glow']};")
    lines.append(f"@define-color rouge_focus_ring {roles['focus_ring']};")
    lines.append(f"@define-color rouge_pressed {roles['accent_pressed']};")
    lines.extend(dot_defines(roles))
    return "\n".join(lines)


def dot_defines(roles):
    """Couleurs des boutons de fenêtre en points : fermer = accent, réduire = ocre, agrandir = sauge."""
    return [
        f"@define-color rouge_dot_close {roles['accent']};",
        f"@define-color rouge_dot_minimize {roles['dot_minimize']};",
        f"@define-color rouge_dot_maximize {roles['success']};",
    ]


GTK4_WIDGETS = """\
/* ---- Rouge Encre : styles de widgets (GTK 4 / libadwaita) ----
   Les couleurs viennent uniquement des variables définies au-dessus.
   Un sélecteur absent de la version de libadwaita est simplement ignoré. */

/* En-tête : liseré rouge de 2 px sous la barre */


/* Flou derrière les surfaces translucides (GTK 4 uniquement ; valeur dans palette.json) */
headerbar,
popover contents {
  backdrop-filter: blur(@@BLUR@@px);
}

/* Boutons suggérés et destructifs */
button.suggested-action {
  background-image: none;
  background-color: @accent_bg_color;
  color: @accent_fg_color;
}
button.suggested-action:active {
  background-color: @rouge_pressed;
}
button.destructive-action:active {
  background-color: @rouge_pressed;
}

/* Focus : halo discret, pas d'effet lourd */
button:focus-visible {
  box-shadow: 0 0 0 2px @rouge_focus_ring;
}
entry:focus-within {
  border-color: @accent_bg_color;
  box-shadow: 0 0 0 1px @rouge_focus_ring;
}

/* Interrupteurs, cases, curseurs et progression */
switch:checked {
  background-color: @accent_bg_color;
}
check:checked,
radio:checked {
  background-color: @accent_bg_color;
  border-color: @accent_bg_color;
  color: @accent_fg_color;
}
scale highlight {
  background-color: @accent_bg_color;
}
progressbar progress {
  background-color: @accent_bg_color;
}

/* Liens et onglets sélectionnés */
link {
  color: @accent_color;
}
tabbar tab:checked {
  color: @accent_color;
}

/* Listes et menus : sélection légère, bordures de la palette */
row:selected {
  background-color: @rouge_soft;
}
popover.menu contents {
  border: 1px solid @unfocused_borders;
}

/* Boutons de fenêtre en points (libadwaita). Le bouton reste transparent ; c'est l'icône
   interne, de taille fixe, qui porte le cercle. Le bouton la centre quelle que soit la hauteur
   de l'en-tête (valign ne se règle pas en CSS). */
windowcontrols > button {
  min-width: 0;
  min-height: 0;
  padding: 0;
  margin: 0 4px;
  border: none;
  border-radius: 999px;
  box-shadow: none;
  background: none;
  background-image: none;
  color: transparent;
}
windowcontrols > button > image {
  -gtk-icon-size: 13px;
  min-width: 13px;
  min-height: 13px;
  margin: 0;
  padding: 0;
  border-radius: 999px;
  color: transparent;
}
windowcontrols > button.close > image {
  background-color: @rouge_dot_close;
}
windowcontrols > button.minimize > image {
  background-color: @rouge_dot_minimize;
}
windowcontrols > button.maximize > image {
  background-color: @rouge_dot_maximize;
}
windowcontrols > button:hover > image {
  opacity: 0.8;
}
windowcontrols > button:backdrop > image {
  opacity: 0.5;
}

/* Barres de défilement : curseur discret */
scrollbar slider {
  background-color: @shade_color;
}
"""


def gtk4_file(palette, roles, variant):
    """Un fichier par variante. Pas de @media : GTK ignore prefers-color-scheme
    dans un CSS utilisateur (vérifié avec GTK 4.24). Le choix se fait par lien
    symbolique, voir scripts/rouge-encre-scheme."""
    roles = {**roles, **GTK4_ACCENT_ROLES}
    defines = define_block(palette, roles, variant)
    tag = "claire" if variant == "light" else "sombre"
    head = (
        f"/* Rouge Encre — variante {tag} GTK 4 / libadwaita, généré par build.py. */\n"
    )
    widgets = GTK4_WIDGETS.replace("@@BLUR@@", str(palette["blur_px"]["gtk4"]))
    return head + defines + "\n\n" + widgets


# --------------------------------------------------------------------------
# Génération GTK 3
# --------------------------------------------------------------------------

GTK3_EXTRA = {
    "bg_color": "bg",
    "fg_color": "text",
    "base_color": "surface",
    "text_color": "text",
    "selected_bg_color": "accent",
    "selected_fg_color": "accent_text",
    "tooltip_bg_color": "surface_raised",
    "tooltip_fg_color": "text",
}

GTK3_WIDGETS = """\
/* ---- Rouge Encre : styles de widgets (GTK 3, applications legacy) ---- */



button.suggested-action {
  background-image: none;
  background-color: @theme_selected_bg_color;
  color: @theme_selected_fg_color;
}
button.suggested-action:active {
  background-color: @rouge_pressed;
}

entry:focus {
  border-color: @theme_selected_bg_color;
  box-shadow: 0 0 0 1px @rouge_focus_ring;
}

/* Boutons de fenêtre en points (GTK 3) : même principe, l'icône porte le cercle */
headerbar button.titlebutton {
  min-width: 0;
  min-height: 0;
  padding: 0;
  margin: 0 4px;
  border: none;
  border-radius: 999px;
  box-shadow: none;
  background: none;
  background-image: none;
  color: transparent;
}
headerbar button.titlebutton image {
  min-width: 13px;
  min-height: 13px;
  margin: 0;
  padding: 0;
  border-radius: 999px;
  color: transparent;
}
headerbar button.titlebutton.close image {
  background-color: @rouge_dot_close;
}
headerbar button.titlebutton.minimize image {
  background-color: @rouge_dot_minimize;
}
headerbar button.titlebutton.maximize image {
  background-color: @rouge_dot_maximize;
}
headerbar button.titlebutton:hover image {
  opacity: 0.8;
}

check:checked,
radio:checked {
  background-color: @theme_selected_bg_color;
  border-color: @theme_selected_bg_color;
  color: @theme_selected_fg_color;
}
scale highlight,
progressbar progress {
  background-color: @theme_selected_bg_color;
}
"""


def gtk3_surfaces_block(palette, variant):
    """Surfaces GTK 3 opaques : sans fond défini, elles deviennent transparentes
    et laissent voir la fenêtre derrière (fond blanc dans Firefox, par exemple).
    Couleurs brutes de palette.json, sans rôles translucides."""
    raw = palette[variant]
    return f"""
/* ---- Rouge Encre : surfaces opaques (GTK 3) ---- */
window,
.background {{
  background-color: {raw['bg']};
  color: {raw['text']};
}}
headerbar,
toolbar,
menubar,
statusbar,
infobar {{
  background-color: {raw['header']};
  color: {raw['text']};
  border-color: {raw['border']};
}}
.sidebar,
list.sidebar,
.sidebar list {{
  background-color: {raw['sidebar']};
}}
notebook,
frame,
entry,
list,
.view,
treeview,
textview {{
  background-color: {raw['surface']};
  color: {raw['text']};
}}
"""


def gtk3_window_block(palette, variant):
    """Fenêtres GTK 3 en décorations côté client (Firefox) : coins arrondis et ombre.

    Le fond transparent autour de la fenêtre (marge) laisse place à l'ombre ;
    en plein écran ou maximisée, la fenêtre reprend les bords droits sans marge.
    """
    raw = palette[variant]
    return f"""
/* ---- Rouge Encre : coins arrondis et ombre des fenêtres (GTK 3) ---- */
decoration {{
  border-radius: 12px;
  margin: 10px;
  box-shadow: 0 2px 10px {raw['shadow']};
}}
window.maximized decoration,
window.fullscreen decoration,
window.tiled decoration {{
  border-radius: 0;
  margin: 0;
  box-shadow: none;
}}
"""


def gtk3_popup_block(palette, variant):
    """Menus et infobulles GTK 3 : fond opaque (couleurs brutes de palette.json).

    Une fenêtre popup n'a pas de fond d'écran derrière elle pour compléter une
    couleur translucide : sans fond opaque, le menu apparaît transparent.
    Les rôles translucides ne sont donc pas utilisés ici.
    """
    raw = palette[variant]
    menu_bg = raw["surface_raised"]
    menu_fg = raw["text"]
    border = raw["border"] if "border" in raw else raw["surface_raised"]
    return f"""
/* ---- Rouge Encre : menus et infobulles opaques (GTK 3) ---- */
menu,
.menu,
.popup,
window.popup,
window.tooltip,
tooltip.background {{
  background-color: {menu_bg};
  color: {menu_fg};
  border: 1px solid {border};
}}
menu menuitem,
.menu menuitem,
menuitem {{
  background-color: {menu_bg};
  color: {menu_fg};
}}
menu menuitem:hover,
menuitem:hover {{
  background-color: @rouge_soft;
  color: {menu_fg};
}}
"""


def gtk3_file(palette, roles, variant):
    lines = []
    for var, role in palette["libadwaita"].items():
        if var.startswith("_") or not var.startswith("theme_"):
            continue
        lines.append(f"@define-color {var} {resolve_value(roles, role)};")
    for var, role in GTK3_EXTRA.items():
        lines.append(f"@define-color {var} {resolve_value(roles, role)};")
    lines.append(f"@define-color rouge_soft {roles['accent_soft']};")
    lines.append(f"@define-color rouge_glow {roles['accent_glow']};")
    lines.append(f"@define-color rouge_focus_ring {roles['focus_ring']};")
    lines.append(f"@define-color rouge_pressed {roles['accent_pressed']};")
    lines.extend(dot_defines(roles))
    tag = "claire" if variant == "light" else "sombre"
    head = (
        f"/* Rouge Encre — variante {tag} GTK 3, généré par build.py. */\n"
    )
    return (head + "\n".join(lines) + "\n\n" + GTK3_WIDGETS
            + gtk3_surfaces_block(palette, variant) + gtk3_popup_block(palette, variant)
            + gtk3_window_block(palette, variant))


# --------------------------------------------------------------------------
# GNOME Shell
# --------------------------------------------------------------------------

SHELL_OVERRIDES = """\
/* ===================================================================
   Rouge Encre — surcharges GNOME Shell (@@TAG@@)
   Ajoutées à la base GNOME @@SHELL_VERSION@@ extraite du gresource.
   =================================================================== */

stage {
  color: @@text@@;
}

/* Barre supérieure : encre et papier, liseré rouge */
#panel {
  background-color: @@header@@;
  color: @@text@@;
  border-bottom: 2px solid @@accent@@;
  box-shadow: none;
}
.panel-button {
  color: @@text@@;
}
.panel-button:hover,
.panel-button:active,
.panel-button:focus {
  color: @@text@@;
  background-color: @@shade@@;
}

/* Menu système et menus contextuels */
.popup-menu-content {
  background-color: @@surface_raised@@;
  color: @@text@@;
  border: 1px solid @@border@@;
  border-radius: 12px;
  box-shadow: 0 2px 8px @@shadow@@;
}
.popup-menu-item:hover,
.popup-menu-item:focus,
.popup-menu-item:active {
  background-color: @@accent_soft@@;
  color: @@text@@;
}

/* Vue d'ensemble */
.dash-background {
  background-color: @@sidebar@@;
  border-radius: 16px;
}
.workspace-thumbnail {
  border-radius: 12px;
}
.search-entry {
  background-color: @@surface@@;
  color: @@text@@;
  border: 1px solid @@border_control@@;
}
.search-entry:focus {
  border-color: @@accent@@;
  box-shadow: 0 0 0 1px @@focus_ring@@;
}

/* Notifications */
.notification-banner {
  background-color: @@surface_raised@@;
  color: @@text@@;
  border: 1px solid @@border@@;
  border-radius: 12px;
}

/* Calendrier et curseurs de réglage rapide */
.quick-toggle:checked {
  background-color: @@accent@@;
  color: @@accent_text@@;
}
.slider {
  color: @@accent@@;
}

/* Boîtes de dialogue (déconnexion, confirmations) */
.modal-dialog {
  background-color: @@surface_raised@@;
  color: @@text@@;
  border: 1px solid @@border@@;
  border-radius: 16px;
  box-shadow: 0 4px 16px @@shadow@@;
}

/* Écran de verrouillage : toujours opaque, pour ne pas laisser voir le bureau */
#lockDialogGroup {
  background-color: @@bg_opaque@@;
}
.unlock-dialog {
  background-color: @@surface_raised_opaque@@;
  color: @@text@@;
}
"""

# Écran de connexion (GDM) : ajouté à la variante sombre du Shell.
GDM_OVERRIDES = """
/* Écran de connexion (GDM) */
#panel.login-screen {
  background-color: @@header_opaque@@;
  border-bottom: none;
  box-shadow: inset 0 -2px 0 0 @@accent@@;
}
.login-dialog {
  color: @@text@@;
}
/* Panneaux encre : les textes restent lisibles sur n'importe quel fond d'écran */
.login-dialog .login-dialog-prompt-layout {
  background-color: @@header_opaque@@;
  border: 1px solid @@border@@;
  border-radius: 18px;
  padding: 24px 12px 12px 12px;
}
.login-dialog-logo-bin {
  background-color: @@header_opaque@@;
  border-radius: 6px;
  /* le logo ignore les marges intérieures : le panneau déborde par une ombre pleine */
  box-shadow: 0 0 0 12px @@header_opaque@@;
}
.login-dialog-banner-view .login-dialog-banner {
  background-color: @@header_opaque@@;
  border-radius: 12px;
  padding: 12px;
}
.login-dialog-auth-menu-button-indicator {
  background-color: @@header_opaque@@ !important;
  border-radius: 12px;
  padding: 6px 12px;
}
.login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item {
  color: @@text@@;
  background-color: @@surface_opaque@@;
  border: 1px solid @@border@@;
  border-radius: 12px;
}
.login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:hover,
.login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:focus,
.login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:selected {
  color: @@text@@;
  background-color: @@surface_raised_opaque@@;
  border-color: @@accent@@;
  box-shadow: none !important;
}
.login-dialog .user-widget .user-widget-label {
  color: @@text@@;
}
.login-dialog .user-widget .user-icon {
  color: @@text@@;
  background-color: @@surface_raised_opaque@@;
}
.login-dialog .user-widget.vertical .user-icon {
  border: 2px solid @@accent@@;
}
.login-dialog .login-dialog-prompt-entry {
  color: @@text@@;
  background-color: @@surface_opaque@@;
  border: 1px solid @@border_control@@;
}
.login-dialog .login-dialog-prompt-entry:focus {
  color: @@text@@;
  background-color: @@surface_opaque@@;
  border-color: @@accent@@;
  box-shadow: 0 0 0 1px @@focus_ring@@ !important;
}
.login-dialog-not-listed-button {
  color: @@text_secondary@@;
  background-color: @@header_opaque@@;
}
.login-dialog-not-listed-button:hover,
.login-dialog-not-listed-button:focus {
  color: @@text@@;
  background-color: @@surface_raised_opaque@@;
}
.login-dialog-button.a11y-button,
.login-dialog-button.cancel-button,
.login-dialog-button.login-dialog-auth-menu-button {
  color: @@text@@;
  background-color: @@surface_raised_opaque@@;
}
.login-dialog-button.a11y-button:hover,
.login-dialog-button.a11y-button:focus,
.login-dialog-button.cancel-button:hover,
.login-dialog-button.cancel-button:focus,
.login-dialog-button.login-dialog-auth-menu-button:hover,
.login-dialog-button.login-dialog-auth-menu-button:focus {
  background-color: @@border@@;
}
.login-dialog-message,
.login-dialog-message-hint,
.login-dialog-banner-view .login-dialog-banner {
  color: @@text_secondary@@;
}
.login-dialog .caps-lock-warning-label,
.login-dialog .login-dialog-message-warning {
  color: @@danger_ink@@;
}
"""

# Disposition de type macOS : ces règles ne s'appliquent que si gdm/extension est active (elle pose
# la classe). Le verre est une image floutée fournie par l'extension ; la couleur de fond sert de repli.
GDM_MACOS = """
/* Écran de connexion : disposition de type macOS (gdm/extension) */
.login-dialog {
  -rouge-encre-verre: @@glass@@;
  -rouge-encre-flou: @@glass_blur@@;
}
#panel.login-screen.rouge-encre-macos {
  background-color: transparent;
  box-shadow: none;
}
#panel.login-screen.rouge-encre-macos .panel-button {
  color: @@text@@;
}
#panel.login-screen.rouge-encre-macos.rouge-encre-sur-clair .panel-button {
  color: @@light_text@@;
}

/* Horloge */
.rouge-encre-horloge {
  color: @@clock_dark@@;
}
.rouge-encre-horloge.rouge-encre-sur-clair {
  color: @@clock_light@@;
}
.rouge-encre-horloge-date {
  font-size: 24px;
  font-weight: 600;
}
.rouge-encre-horloge-heure {
  font-size: 112px;
  font-weight: 700;
  font-feature-settings: "tnum";
}

/* Identité et mot de passe : sans panneau, posés sur le fond */
.login-dialog.rouge-encre-macos .login-dialog-prompt-layout {
  width: 26em;
  background-color: transparent;
  border: none;
  padding: 0;
}
.login-dialog.rouge-encre-macos .login-dialog-input-well {
  margin: 0;
}
.login-dialog.rouge-encre-macos .user-widget.vertical {
  spacing: 10px;
}
.login-dialog.rouge-encre-macos .user-widget.vertical .user-icon {
  icon-size: 96px;
  color: @@text@@;
  background-color: @@glass@@;
  border: 2px solid rgba(255, 255, 255, 0.35);
}
.login-dialog.rouge-encre-macos .user-widget.vertical .user-icon StIcon {
  padding: 20px;
  border-radius: 999px;
}
.login-dialog.rouge-encre-macos .user-widget.vertical .user-widget-label {
  color: @@text@@;
  font-size: 17px;
  font-weight: 700;
  margin-bottom: 4px;
  text-shadow: 0 0 6px @@halo_dark@@;
}
.login-dialog.rouge-encre-macos.rouge-encre-sur-clair .user-widget.vertical .user-widget-label {
  color: @@light_text@@;
  text-shadow: 0 0 6px @@halo_light@@;
}
.login-dialog.rouge-encre-macos .login-dialog-prompt-entry {
  color: @@text@@;
  background-color: @@header_opaque@@;
  border: 1px solid rgba(255, 255, 255, 0.22);
  border-radius: 999px;
  padding: 7px 14px;
}
.login-dialog.rouge-encre-macos .login-dialog-prompt-entry StLabel.hint-text {
  color: @@text@@;
}
.login-dialog.rouge-encre-macos .login-dialog-prompt-entry:focus {
  border-color: @@accent@@;
  box-shadow: 0 0 0 2px @@focus_ring@@ !important;
}
.login-dialog.rouge-encre-macos .login-dialog-message {
  margin-top: 4px;
  font-weight: 600;
  color: @@text@@;
  text-shadow: 0 0 6px @@halo_dark@@;
}
.login-dialog.rouge-encre-macos.rouge-encre-sur-clair .login-dialog-message {
  color: @@light_text@@;
  text-shadow: 0 0 6px @@halo_light@@;
}
.login-dialog.rouge-encre-macos .caps-lock-warning-label,
.login-dialog.rouge-encre-macos .login-dialog-message-warning {
  color: @@danger_ink@@;
}
.login-dialog.rouge-encre-macos.rouge-encre-sur-clair .caps-lock-warning-label,
.login-dialog.rouge-encre-macos.rouge-encre-sur-clair .login-dialog-message-warning {
  color: @@light_accent_pressed@@;
}

/* Choix de l'utilisateur : avatars côte à côte */
.login-dialog.rouge-encre-macos .login-dialog-user-selection-box {
  padding-top: 0;
  padding-bottom: 0;
}
.login-dialog.rouge-encre-macos .login-dialog-user-list-view {
  width: 60em;
}
.login-dialog.rouge-encre-macos .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item {
  background-color: transparent;
  border: none;
  border-radius: 20px;
  padding: 12px 18px 0 18px;
}
.login-dialog.rouge-encre-macos .login-dialog-user-list-view .user-widget.vertical .user-widget-label {
  min-width: 9em;
}
.login-dialog.rouge-encre-macos .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:hover,
.login-dialog.rouge-encre-macos .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:focus,
.login-dialog.rouge-encre-macos .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:selected {
  background-color: transparent;
}
.login-dialog.rouge-encre-macos .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:hover .user-icon,
.login-dialog.rouge-encre-macos .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:focus .user-icon,
.login-dialog.rouge-encre-macos .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:selected .user-icon {
  border-color: @@accent@@;
}

/* Boutons de verre */
.login-dialog.rouge-encre-macos .login-dialog-not-listed-button {
  color: @@text@@;
  background-color: @@header_opaque@@;
  border: 1px solid rgba(255, 255, 255, 0.22);
  border-radius: 999px;
  padding: 0 10px;
}
.login-dialog.rouge-encre-macos .login-dialog-button.a11y-button,
.login-dialog.rouge-encre-macos .login-dialog-button.cancel-button,
.login-dialog.rouge-encre-macos .login-dialog-button.login-dialog-auth-menu-button,
.login-dialog.rouge-encre-macos .login-button {
  color: @@text@@;
  background-color: @@header_opaque@@;
  border: 1px solid rgba(255, 255, 255, 0.22);
}
.login-dialog.rouge-encre-macos .login-dialog-button.cancel-button {
  padding: 9px;
}
.login-dialog.rouge-encre-macos .login-dialog-not-listed-button:hover,
.login-dialog.rouge-encre-macos .login-dialog-not-listed-button:focus,
.login-dialog.rouge-encre-macos .login-dialog-button.a11y-button:hover,
.login-dialog.rouge-encre-macos .login-dialog-button.a11y-button:focus,
.login-dialog.rouge-encre-macos .login-dialog-button.cancel-button:hover,
.login-dialog.rouge-encre-macos .login-dialog-button.cancel-button:focus,
.login-dialog.rouge-encre-macos .login-dialog-button.login-dialog-auth-menu-button:hover,
.login-dialog.rouge-encre-macos .login-dialog-button.login-dialog-auth-menu-button:focus,
.login-dialog.rouge-encre-macos .login-button:hover,
.login-dialog.rouge-encre-macos .login-button:focus {
  border-color: @@accent@@;
}
.login-dialog.rouge-encre-macos .login-dialog-banner-view .login-dialog-banner {
  color: @@text@@;
  background-color: @@header_opaque@@;
  border: 1px solid rgba(255, 255, 255, 0.22);
}
"""

# Le chemin est relatif au CSS : « fond » est copié à côté de lui.
GDM_WALLPAPER = """
.login-dialog {
  background-image: url("fond");
  background-size: cover;
}
"""


def shell_base_path(variant):
    """Résout le gresource GNOME Shell via GNOME_SHELL_THEME_GRESOURCE ou XDG_DATA_DIRS."""
    override = os.environ.get("GNOME_SHELL_THEME_GRESOURCE")
    candidates = [Path(override)] if override else []
    dirs = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":")
    candidates += [Path(d) / "gnome-shell" / "gnome-shell-theme.gresource" for d in dirs if d]
    for c in candidates:
        if c.is_file():
            res = c
            break
    else:
        raise SystemExit("gnome-shell-theme.gresource introuvable (définir GNOME_SHELL_THEME_GRESOURCE)")
    name = "gnome-shell-light.css" if variant == "light" else "gnome-shell-dark.css"
    out = subprocess.run(
        ["gresource", "extract", str(res), f"/org/gnome/shell/theme/{name}"],
        check=True, capture_output=True,
    )
    return out.stdout.decode("utf-8")


def shell_version():
    try:
        out = subprocess.run(["gnome-shell", "--version"], check=True, capture_output=True, text=True)
        return out.stdout.strip().split()[-1]
    except (OSError, subprocess.CalledProcessError):
        return "inconnue"


def shell_file(palette, roles, variant, extra=""):
    base = shell_base_path(variant)
    tokens = {k: roles[k] for k in roles}
    # Versions opaques des surfaces translucides (écran de verrouillage)
    for k in palette.get("transparency", {}).get(variant, {}):
        tokens[f"{k}_opaque"] = palette[variant][k]
    # Jetons composés pour les surcharges
    tokens["accent_soft"] = roles["accent_soft"]
    tokens["focus_ring"] = roles["focus_ring"]
    # L'accent suit la couleur d'accentuation GNOME : les teintes en dérivent.
    tokens.update(SHELL_ACCENT_ROLES)
    tag = "variante claire" if variant == "light" else "variante sombre"
    overrides = (SHELL_OVERRIDES + extra).replace("@@TAG@@", tag).replace("@@SHELL_VERSION@@", shell_version())
    for key in sorted(tokens, key=len, reverse=True):
        overrides = overrides.replace(f"@@{key}@@", tokens[key])
    leftover = re.findall(r"@@\w+@@", overrides)
    if leftover:
        raise SystemExit(f"jetons non résolus dans les surcharges Shell : {sorted(set(leftover))}")
    head = (
        "/* Rouge Encre — GNOME Shell, généré par build.py. Base : gresource GNOME installé (GPL-2.0-or-later). */\n"
    )
    return head + base.rstrip() + "\n\n" + overrides


def copy_wallpaper(target):
    """Copie le fond d'écran actuel pour GDM, qui ne peut pas lire le dossier personnel."""
    try:
        uri = subprocess.run(["gsettings", "get", "org.gnome.desktop.background", "picture-uri-dark"],
                             check=True, capture_output=True, text=True).stdout.strip().strip("'")
    except (OSError, subprocess.CalledProcessError):
        uri = ""
    source = Path(unquote(urlparse(uri).path)) if uri.startswith("file://") else None
    if source is None or not source.is_file() or source.suffix == ".xml":
        target.unlink(missing_ok=True)
        print("  fond d'écran non copiable : l'écran de connexion garde un fond uni")
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    print(f"  écrit {target.relative_to(ROOT)} (copie de {source})")
    return True


def clock_color(palette, variant):
    """Couleur translucide de la date et de l'heure, pour un fond sombre ou clair."""
    r, g, b, _ = parse_color(palette[variant]["text"])
    return f"rgba({r}, {g}, {b}, {palette['glass']['clock_opacity']:g})"


def gdm_file(palette, roles, wallpaper):
    """Variante sombre pour GDM. Sa session n'a pas nos réglages : l'accent est celui de la palette."""
    glass = palette["glass"]
    r, g, b, _ = parse_color(palette["dark"]["bg"])
    lr, lg, lb, _ = parse_color(palette["light"]["bg"])
    macos = (GDM_MACOS.replace("@@halo_dark@@", f"rgba({r}, {g}, {b}, 0.8)")
             .replace("@@halo_light@@", f"rgba({lr}, {lg}, {lb}, 0.9)")
             .replace("@@clock_dark@@", clock_color(palette, "dark"))
             .replace("@@clock_light@@", clock_color(palette, "light"))
             .replace("@@glass_blur@@", f"{glass['blur_px']}px")
             .replace("@@glass@@", f"rgba({r}, {g}, {b}, {glass['opacity']:g})"))
    macos = re.sub(r"@@light_(\w+)@@", lambda m: palette["light"][m[1]], macos)
    extra = GDM_OVERRIDES + macos + (GDM_WALLPAPER if wallpaper else "")
    text = shell_file(palette, roles, "dark", extra)
    return (text.replace("-st-accent-color", palette["dark"]["accent"])
            .replace("-st-accent-fg-color", palette["dark"]["accent_text"]))


def check_shell_selectors(base_text, overrides_text):
    """Vérifie que chaque classe/ID de nos surcharges existe dans la base GNOME."""
    missing = set()
    for selector in re.findall(r"([^{}]+)\{", overrides_text):
        if selector.strip().startswith("/*") or "*/" in selector:
            selector = selector.split("*/")[-1]
        for token in re.findall(r"[.#][A-Za-z_][\w-]*", selector):
            if token not in base_text and not token.startswith(".rouge-encre-"):
                missing.add(token)
    return sorted(missing)


# --------------------------------------------------------------------------
# Écriture
# --------------------------------------------------------------------------

def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"  écrit {path.relative_to(ROOT)} ({text.count(chr(10)) + 1} lignes)")


def build_variant(palette, variant, selector_warnings):
    roles = resolve_roles(palette, variant)
    if variant == "light":
        write(OUT / "gtk-4.0" / "gtk.css", gtk4_file(palette, roles, "light"))
        write(OUT / "gtk-3.0" / "gtk.css", gtk3_file(palette, roles, "light"))
        shell_out = OUT / "gnome-shell" / "gnome-shell.css"
    else:
        write(OUT / "gtk-4.0" / "gtk-dark.css", gtk4_file(palette, roles, "dark"))
        write(OUT / "gtk-3.0" / "gtk-dark.css", gtk3_file(palette, roles, "dark"))
        shell_out = OUT / "gnome-shell" / "dark" / "gnome-shell.css"
    outputs = [(shell_out, shell_file(palette, roles, variant))]
    if variant == "dark":
        wallpaper = copy_wallpaper(OUT / "gdm" / "fond")
        outputs.append((OUT / "gdm" / "gnome-shell-dark.css", gdm_file(palette, roles, wallpaper)))
    base = shell_base_path(variant)
    for path, text in outputs:
        missing = check_shell_selectors(base, text.split("Rouge Encre — surcharges", 1)[-1])
        selector_warnings.extend(f"[{variant}] sélecteur absent de la base Shell : {m}" for m in missing)
        if text.count("{") != text.count("}"):
            raise SystemExit(f"[{path.name}] accolades déséquilibrées dans le CSS Shell")
        write(path, text)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--variant", choices=["light", "dark", "all"], default="all")
    parser.add_argument("--check", action="store_true", help="contrastes seulement")
    args = parser.parse_args()

    palette = json.loads(PALETTE.read_text(encoding="utf-8"))
    variants = ["light", "dark"] if args.variant == "all" else [args.variant]

    total_failures = 0
    print("Contrastes WCAG :")
    for variant in variants:
        lines, failures = run_checks(palette, variant, resolve_roles(palette, variant))
        for line in lines:
            print("  " + line)
        total_failures += failures
    if total_failures:
        print(f"\n{total_failures} échec(s) de contraste : rien n'a été généré.")
        return 1
    print("  tous les contrastes atteignent le seuil.")
    if args.check:
        return 0

    selector_warnings = []
    print("\nGénération :")
    for variant in variants:
        build_variant(palette, variant, selector_warnings)
    if selector_warnings:
        print("\nAvertissements (sélecteurs Shell non trouvés dans la base) :")
        for w in selector_warnings:
            print("  " + w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
