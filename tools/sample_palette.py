#!/usr/bin/env python3
"""Échantillonne la palette de l'image source par classes de pixels (médianes).

Usage: python3 tools/sample_palette.py chemin/vers/image.png
Affiche les valeurs HEX et le nombre de pixels utilisés par classe.
Stdlib + Pillow requis (uniquement pour cet outil, pas pour build.py).
"""
import sys
from statistics import median
from PIL import Image


def hexc(rgb):
    return "#{:02X}{:02X}{:02X}".format(*(int(round(c)) for c in rgb))


def med(pixels):
    return tuple(median(p[i] for p in pixels) for i in range(3))


CLASSES = {
    # nom: (prédicat sur (r, g, b), description)
    "paper_light": (lambda r, g, b: max(r, g, b) > 225 and max(r, g, b) - min(r, g, b) < 25,
                    "papier, zones claires peu saturées"),
    "paper_shadow": (lambda r, g, b: 185 < (r + g + b) / 3 <= 215 and max(r, g, b) - min(r, g, b) < 25,
                     "ombres du papier"),
    "ink_black": (lambda r, g, b: (r + g + b) / 3 < 35 and max(r, g, b) - min(r, g, b) < 20,
                  "encre noire"),
    "dragon_anthracite": (lambda r, g, b: 35 <= (r + g + b) / 3 < 75 and max(r, g, b) - min(r, g, b) < 20,
                          "corps du dragon"),
    "ink_grey": (lambda r, g, b: 95 <= (r + g + b) / 3 < 160 and max(r, g, b) - min(r, g, b) < 20,
                 "lavis d'encre, fumée"),
    "red_deep": (lambda r, g, b: 90 <= r < 170 and g < 30 and b < 40,
                 "ombres du rouge"),
    "red_accent": (lambda r, g, b: r >= 170 and r < 235 and g < 60 and b < 60,
                   "volutes rouges"),
    "red_bright": (lambda r, g, b: r >= 235 and 60 <= g <= 140 and b < 120,
                   "flamme centrale"),
    "seal_brick": (lambda r, g, b: 150 <= r < 215 and 25 <= g < 70 and 20 <= b < 60,
                   "sceaux (rouge brique)"),
}


def sample(path):
    img = Image.open(path).convert("RGB")
    img.thumbnail((1200, 1200))
    data = list(img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata())
    out = {}
    for name, (pred, desc) in CLASSES.items():
        pix = [(r, g, b) for (r, g, b) in data if pred(r, g, b)]
        if len(pix) < 200:
            out[name] = {"hex": None, "count": len(pix), "desc": desc}
            continue
        out[name] = {"hex": hexc(med(pix)), "count": len(pix), "desc": desc}
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    for name, info in sample(sys.argv[1]).items():
        print(f"{name:20s} {str(info['hex']):9s} pixels={info['count']:7d}  ({info['desc']})")
