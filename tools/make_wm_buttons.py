#!/usr/bin/env python3
"""Génère les boutons de fenêtre en points de couleur pour un thème Mutter (metacity-1).

Usage: python3 tools/make_wm_buttons.py SOURCE_METACITY_DIR DEST_METACITY_DIR

- Copie tout le dossier metacity-1 source (XML, cadres, autres boutons) dans DEST.
- Remplace seulement les PNG close, minimize, maximize et unmaximize par des points.
- Couleurs issues de palette.json (variante claire) : fermer = accent, réduire = ocre,
  agrandir = sauge. Les états suivent les noms de fichiers : normal, prelight, pressed,
  unfocused (estompé).
Pillow requis (outil de génération uniquement).
"""
import json
import re
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
PALETTE = json.loads((ROOT / "palette.json").read_text(encoding="utf-8"))["light"]

BUTTON_COLORS = {
    "close": PALETTE["accent"],
    "minimize": PALETTE["dot_minimize"],
    "maximize": PALETTE["success"],
    "unmaximize": PALETTE["success"],
}
SIZE = 20          # taille des PNG Metacity d'origine
DOT = 12           # diamètre du point
SCALE = 8          # sur-échantillonnage pour un bord lisse


def hex_to_rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def shade(rgb, amount):
    """amount > 0 éclaircit vers le blanc, amount < 0 fonce vers le noir."""
    if amount >= 0:
        return tuple(round(c + (255 - c) * amount) for c in rgb)
    return tuple(round(c * (1 + amount)) for c in rgb)


def state_colour(base_hex, filename):
    rgb = hex_to_rgb(base_hex)
    alpha = 255
    if "unfocused" in filename:
        alpha = 120
    if "prelight" in filename:
        rgb = shade(rgb, 0.18)
    elif "pressed" in filename:
        rgb = shade(rgb, -0.22)
    return rgb + (alpha,)


def make_dot(rgba):
    big = SIZE * SCALE
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    margin = (SIZE - DOT) / 2 * SCALE
    draw.ellipse([margin, margin, big - margin, big - margin], fill=rgba)
    return img.resize((SIZE, SIZE), Image.LANCZOS)


# Les opérations de dessin étiraient l'image à la taille du rectangle du bouton (object_width /
# object_height), d'où des points ovales. On fixe la taille à SIZE et on centre dans le rectangle.
DRAW_OP = re.compile(
    r'(<image filename="(?:close|minimize|maximize|unmaximize)_[^"]+\.png")'
    r'\s+x="0"\s+y="2"\s+width="object_width"\s+height="object_height"'
)


def patch_draw_ops(dest):
    total = 0
    for xml in sorted(dest.glob("metacity-theme*.xml")):
        text, count = DRAW_OP.subn(
            rf'\1 x="(object_width - {SIZE}) / 2" y="(object_height - {SIZE}) / 2" width="{SIZE}" height="{SIZE}"',
            xml.read_text(encoding="utf-8"),
        )
        xml.write_text(text, encoding="utf-8")
        total += count
    print(f"{total} opérations de dessin de boutons centrées ({SIZE} px)")


def main(src, dest):
    src, dest = Path(src), Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src, dest)
    patch_draw_ops(dest)
    replaced = 0
    for png in sorted(dest.glob("*.png")):
        name = png.stem
        button = name.split("_")[0]
        if button not in BUTTON_COLORS:
            continue
        rgba = state_colour(BUTTON_COLORS[button], name)
        make_dot(rgba).save(png)
        replaced += 1
    print(f"{replaced} PNG de boutons remplacés dans {dest}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
