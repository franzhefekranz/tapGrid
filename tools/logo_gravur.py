#!/usr/bin/env python3
"""Vektorisiert das tapGrid-Logo (Bildmarke + Name, ohne Unterzeile) für die Gehäusegravur.

Quelle: docs/tapgrid_logo.png  ->  gehaeuse/tapgrid_logo_gravur.svg
Eine einzige Fläche (fill-rule evenodd), damit der Laser Löcher in Buchstaben (a, p, d, …) frei lässt.
Nur neu ausführen, wenn sich das Logo ändert.
"""
from pathlib import Path

import cv2
import numpy as np

BASIS = Path(__file__).resolve().parent.parent
QUELLE = BASIS / "docs" / "tapgrid_logo.png"
ZIEL = BASIS / "gehaeuse" / "tapgrid_logo_gravur.svg"
UNTERZEILE_AB = 515      # px: darunter steht „OPEN SOURCE RFID TIME TRACKING“ – wird weggelassen
SKALA = 4                # hochrechnen für glattere Konturen


def main():
    """Logo freistellen (dunkle oder farbige Pixel), glätten, Konturen mit Löchern finden und als eine SVG-Fläche in
    Millimetern schreiben.

    """
    bild = cv2.imread(str(QUELLE))
    bild = bild[:UNTERZEILE_AB]
    bild = cv2.resize(bild, None, fx=SKALA, fy=SKALA, interpolation=cv2.INTER_CUBIC)
    a = bild.astype(int)
    maske = ((a.min(2) < 170) | ((a.max(2) - a.min(2)) > 60)).astype(np.uint8) * 255
    maske = cv2.GaussianBlur(maske, (5, 5), 0)
    _, maske = cv2.threshold(maske, 127, 255, cv2.THRESH_BINARY)
    konturen, _ = cv2.findContours(maske, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    ys, xs = np.where(maske > 0)
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    teile = []
    for k in konturen:
        if cv2.contourArea(k) < 4 * SKALA * SKALA:
            continue
        k = cv2.approxPolyDP(k, 0.6 * SKALA / 2, True)[:, 0, :]
        pkt = [((x - x0) / SKALA, (y - y0) / SKALA) for x, y in k]
        teile.append("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pkt) + "Z")
    b, h = (x1 - x0) / SKALA, (y1 - y0) / SKALA
    ZIEL.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {b:.1f} {h:.1f}" width="{b:.1f}" height="{h:.1f}">\n'
        f'<!-- tapGrid-Logo für die Lasergravur, erzeugt von tools/logo_gravur.py -->\n'
        f'<path id="logo" fill="#000" fill-rule="evenodd" d="{" ".join(teile)}"/>\n</svg>\n',
        encoding="utf-8")
    print(f"{ZIEL.relative_to(BASIS)}: {len(teile)} Konturen, {b:.0f}×{h:.0f}")


if __name__ == "__main__":
    main()
