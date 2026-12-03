#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Wandelt das Taxis-Instruments-Logo (PNG, zwei Grautöne) in Vektorflächen für die Lasergravur um.

Ergebnis: taxis_logo.svg mit zwei Gruppen
  id="dunkel" – „T“ und „AXIS“        (normale Gravurleistung)
  id="hell"   – „i“ und „NSTRUMENTS“  (geringere Leistung -> hellerer Ton auf dem Holz)
gehaeuse.py bettet diese Datei ein. Nur nötig, wenn sich das Logo ändert (braucht python3-opencv).

  python3 logo_vektorisieren.py ../docs/taxis_instruments_logo.png
"""
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

FAKTOR = 6          # vor dem Nachzeichnen hochskalieren -> glattere Kanten
GENAUIGKEIT = 0.9   # Toleranz der Linienvereinfachung in Pixeln (hochskaliert)


def masken(pfad):
    im = Image.open(pfad).convert("RGBA")
    w, h = im.size
    im = im.resize((w * FAKTOR, h * FAKTOR), Image.LANCZOS)
    a = np.array(im).astype(float)
    alpha = a[:, :, 3]
    hell = a[:, :, :3].mean(axis=2)
    sichtbar = alpha > 110
    dunkel = sichtbar & (hell < 115)
    hellgrau = sichtbar & (hell >= 115) & (hell < 235)
    return dunkel, hellgrau, (w, h)


def pfade(maske):
    m = (maske * 255).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))   # Einzelpixel entfernen
    konturen, _ = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    d = []
    for k in konturen:
        if cv2.contourArea(k) < 4 * FAKTOR * FAKTOR:
            continue
        k = cv2.approxPolyDP(k, GENAUIGKEIT, True)
        pts = [(p[0][0] / FAKTOR, p[0][1] / FAKTOR) for p in k]
        if len(pts) < 3:
            continue
        d.append("M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in pts) + " Z")
    return " ".join(d)


def main():
    quelle = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).parent.parent / "docs" / "taxis_instruments_logo.png")
    dunkel, hell, (w, h) = masken(quelle)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">\n'
           f'  <path id="dunkel" fill-rule="evenodd" fill="#333333" d="{pfade(dunkel)}"/>\n'
           f'  <path id="hell" fill-rule="evenodd" fill="#bbbbbb" d="{pfade(hell)}"/>\n</svg>\n')
    ziel = Path(__file__).parent / "taxis_logo.svg"
    ziel.write_text(svg, encoding="utf-8")
    print(f"{ziel}: {w}×{h}, {svg.count('M')} Teilflächen")


if __name__ == "__main__":
    main()
