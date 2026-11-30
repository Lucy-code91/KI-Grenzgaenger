"""Erzeugt favicon-48.png und apple-touch-icon.png (für Google-Suchergebnisse und Startbildschirm) aus dem Logo.

    python design/build_favicons.py

Zeichnet das Logo aus grenzgaenger/static/favicon.svg mit Pillow nach (kein SVG-Renderer nötig).
"""
from pathlib import Path

from PIL import Image, ImageDraw

STATIC = Path(__file__).resolve().parent.parent / "grenzgaenger" / "static"
NAVY, WEISS, CYAN = "#0f1c2e", "#ffffff", "#2ee6e6"


def zeichnen(groesse: int, rund: bool = True) -> Image.Image:
    f = 8  # vierfach überabtasten, dann verkleinern = glatte Kanten
    s = groesse * f / 32
    img = Image.new("RGBA", (groesse * f, groesse * f), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, groesse * f - 1, groesse * f - 1], radius=8 * s if rund else 0, fill=NAVY)
    b = round(2.4 * s)

    def linie(punkte, farbe):
        pts = [(x * s, y * s) for x, y in punkte]
        d.line(pts, fill=farbe, width=b, joint="curve")
        for x, y in pts[:: max(1, len(pts) - 1)]:
            d.ellipse([x - b / 2, y - b / 2, x + b / 2, y + b / 2], fill=farbe)

    for seg in [[(16, 5), (16, 9)], [(16, 13), (16, 19)], [(16, 23), (16, 27)], [(6, 16), (20, 16)]]:
        linie(seg, WEISS)
    linie([(21, 11), (26, 16), (21, 21)], CYAN)
    return img.resize((groesse, groesse), Image.LANCZOS)


if __name__ == "__main__":
    zeichnen(48).save(STATIC / "favicon-48.png")
    zeichnen(180, rund=False).save(STATIC / "apple-touch-icon.png")  # iOS rundet selbst ab
    print("favicon-48.png und apple-touch-icon.png erzeugt")
