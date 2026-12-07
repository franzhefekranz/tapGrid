#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Schaltplan-Übersicht des ESP32-Terminals als SVG/PNG, je Sprache (Texte aus i18n/texte.csv, esp.*).

    python3 esp32_uebersicht.py      # -> esp32_uebersicht.svg/.png (Deutsch), esp32_uebersicht_en.svg/.png …
"""
import os
import shutil
import subprocess
import sys
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from zeit import i18n   # noqa: E402

# (Bauteil-Anschluss, ESP32-Pin, Farbe) – Text der Pin-Spalte kann ein i18n-Schlüssel sein
VERBINDUNGEN = [
    ("RC522 3.3V", "esp.rc522_33", "#ff7f00"), ("RC522 GND", "GND", "#000000"),
    ("RC522 SDA (CS)", "GPIO5", "#16a085"), ("RC522 SCK", "GPIO18", "#f1c40f"),
    ("RC522 MOSI", "GPIO23", "#2c7be5"), ("RC522 MISO", "GPIO19", "#8e44ad"),
    ("RC522 RST", "GPIO27", "#7f8c8d"), ("RC522 IRQ", "esp.irq", "#cccccc"),
    ("LCD VCC", "esp.lcd_vcc", "#e00000"), ("LCD GND", "GND", "#000000"),
    ("LCD SDA / SCL", "esp.lcd_i2c", "#1abc9c"),
    ("plan.led_gruen", "esp.led_gruen", "#27ae60"), ("plan.led_rot", "esp.led_rot", "#c0392b"),
    ("plan.summer", "esp.summer", "#d35400"),
    ("esp.tft", "esp.tft_x", "#0e4d64"), ("ST7789 VCC / GND", "3V3 / GND", "#ff7f00"),
    ("ST7789 SCL / SDA", "esp.tft_spi", "#f1c40f"), ("ST7789 CS / DC", "GPIO13 / GPIO4", "#0e4d64"),
    ("ST7789 RES / BLK", "GPIO16 / GPIO17", "#e67e22"),
]
PINS = [("3V3", "#ff7f00"), ("GND", "#000"), ("VIN 5V", "#e00000"), ("GPIO5", "#16a085"), ("GPIO18", "#f1c40f"),
        ("GPIO19", "#8e44ad"), ("GPIO23", "#2c7be5"), ("GPIO27", "#7f8c8d"), ("GPIO21 SDA", "#1abc9c"),
        ("GPIO22 SCL", "#1abc9c"), ("GPIO25", "#27ae60"), ("GPIO26", "#c0392b"), ("GPIO33", "#d35400"),
        ("GPIO13 TFT CS", "#0e4d64"), ("GPIO4 TFT DC", "#0e4d64"), ("GPIO16 TFT RES", "#e67e22"),
        ("GPIO17 TFT BLK", "#e67e22")]


def uebersicht(sprache="de", datei="esp32_uebersicht.svg"):
    """Übersichtsbild des ESP32-Terminals (Module, Leitungen, Pinbelegung) in einer Sprache als SVG schreiben."""
    T = lambda k: i18n.t(k, sprache)   # noqa: E731
    W, H = 1160, 760
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
         'font-family="DejaVu Sans, Arial" font-size="13">', '<rect width="100%" height="100%" fill="#fff"/>',
         f'<text x="20" y="32" font-size="20" font-weight="bold">{escape(T("esp.titel"))}</text>',
         f'<text x="20" y="52" fill="#555">{escape(T("esp.untertitel"))}</text>']
    x0, y0 = 60, 90
    o.append(f'<rect x="{x0}" y="{y0}" width="250" height="{len(PINS) * 28 + 50}" rx="8" fill="#eef3fb" '
             'stroke="#1f5fbf" stroke-width="2"/>')
    o.append(f'<text x="{x0 + 125}" y="{y0 + 24}" text-anchor="middle" font-weight="bold">{escape(T("esp.board"))}</text>')
    for i, (name, farbe) in enumerate(PINS):
        cy = y0 + 52 + i * 28
        o.append(f'<circle cx="{x0 + 40}" cy="{cy}" r="8" fill="{farbe}" stroke="#333"/>')
        o.append(f'<text x="{x0 + 58}" y="{cy + 4}">{escape(name)}</text>')
    tx, ty = 360, 90
    o.append(f'<text x="{tx}" y="{ty}" font-size="15" font-weight="bold">{escape(T("esp.verdrahtung"))}</text>')
    for i, (a, b, f) in enumerate(VERBINDUNGEN):
        yy = ty + 28 + i * 26
        b = T(b) if b.startswith("esp.") else b
        a = T(a) if a.startswith(("plan.", "esp.")) else a
        o.append(f'<rect x="{tx}" y="{yy - 11}" width="14" height="14" fill="{f}"/>')
        o.append(f'<text x="{tx + 22}" y="{yy}" font-weight="bold">{escape(a)}</text>')
        o.append(f'<text x="{tx + 178}" y="{yy}">{escape(b)}</text>')
    for i in range(3):
        o.append(f'<text x="60" y="{H - 70 + i * 22}" fill="#555" font-size="12.5">• {escape(T(f"esp.h{i + 1}"))}</text>')
    o.append("</svg>")
    with open(datei, "w", encoding="utf-8") as fh:
        fh.write("\n".join(o))
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-o", datei.replace(".svg", ".png"), datei], check=True)


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    for code in i18n.sprachen():
        uebersicht(code, "esp32_uebersicht.svg" if code == i18n.QUELLE else f"esp32_uebersicht_{code}.svg")
    print("esp32_uebersicht*.svg erzeugt")
