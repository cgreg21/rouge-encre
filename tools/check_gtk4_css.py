#!/usr/bin/env python3
"""Valide les CSS GTK 4 : erreurs de parsing et résolution des variables libadwaita.

Usage: python3 tools/check_gtk4_css.py gtk-4.0/gtk.css [gtk-4.0/gtk-dark.css ...]

Nécessite GTK 4 et PyGObject, et un affichage (ou un backend disponible).
Pour chaque fichier : charge le CSS dans GTK, compte les erreurs de parsing,
puis lit la couleur résolue de quelques variables clés depuis un bouton.
"""
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402

KEY_VARS = ["accent_bg_color", "accent_fg_color", "window_bg_color", "view_bg_color", "headerbar_bg_color"]


def to_hex(rgba):
    return "#{:02X}{:02X}{:02X}".format(round(rgba.red * 255), round(rgba.green * 255), round(rgba.blue * 255))


def main(paths):
    if not Gtk.init_check():
        print("Aucun affichage disponible : impossible de valider le CSS GTK 4.")
        return 2

    failures = 0
    window = Gtk.Window()
    button = Gtk.Button(label="test")
    window.set_child(button)
    context = button.get_style_context()

    for path in paths:
        errors = []
        provider = Gtk.CssProvider()
        provider.connect("parsing-error", lambda _p, _s, err: errors.append(err.message))
        provider.load_from_path(path)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider, 800  # USER, comme ~/.config/gtk-4.0/gtk.css
        )
        print(f"== {path}")
        if errors:
            failures += len(errors)
            for e in errors:
                print(f"   ERREUR parsing : {e}")
        else:
            print("   parsing : aucune erreur")
        for var in KEY_VARS:
            ok, rgba = context.lookup_color(var)
            value = to_hex(rgba) if ok else "non défini"
            print(f"   @{var:22s} = {value}")
        Gtk.StyleContext.remove_provider_for_display(Gdk.Display.get_default(), provider)
    return 1 if failures else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
