#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Maßzeichnung: Lage des RC522 in den Gehäusen (Blick von vorne auf die Front).

Die Maße kommen direkt aus gehaeuse.py (gleiche Werte wie Laserzuschnitt und 3D-Druck).

    python3 gehaeuse/rc522_masse.py --sprache de --out rc522_masse.svg
    python3 gehaeuse/rc522_masse.py --tabelle          # Maße als Text
"""
import argparse
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))
sys.path.insert(0, str(HIER.parent))
import gehaeuse as g  # noqa: E402
from zeit import i18n  # noqa: E402

PLATINE_W, PLATINE_H = 60.0, 39.5        # RC522-Platine
VARIANTEN = (("dsi", "gehaeuse.masse_dsi"), ("lcd", "gehaeuse.masse_lcd"), ("tft", "gehaeuse.masse_tft"))


def masse(variante: str, material: float = 2.0) -> dict:
    """Lage von RFID-Rahmen und Platine in mm, gemessen von der Außenkante (oben links, Blick von vorne)."""
    g.T = material
    try:
        teile, info = g.bauen(variante)
    finally:
        g.T = 2.0
    front = next(t for t in teile if t.name == "Front")
    W, H = info["W"], info["H"]                     # schon mit Materialstärke (Außenmaß)
    cx, cy, rw, rh = [e for e in front.gravur_hinten if abs(e[2] - (g.RC522_W + 2 * g.RFID_RAHMEN_RAND)) < 0.01][0]
    return {
        "W": W, "H": H, "cx": cx, "cy": cy,
        "rahmen": (cx - rw / 2, cy - rh / 2, rw, rh),                       # x, y, Breite, Höhe
        "platine": (cx - PLATINE_W / 2, cy - PLATINE_H / 2, PLATINE_W, PLATINE_H),
        "oben": cy - PLATINE_H / 2, "unten": H - (cy + PLATINE_H / 2),
        "links": cx - PLATINE_W / 2, "rechts": W - (cx + PLATINE_W / 2),
    }


def _zahl(x, sprache):
    """Zahl mit höchstens einer Nachkommastelle, im Deutschen mit Komma."""
    s = f"{x:.1f}".rstrip("0").rstrip(".")
    return s.replace(".", ",") if sprache == "de" else s


def zeichnung(sprache: str = "de", material: float = 2.0) -> str:
    """SVG-Maßzeichnung aller Varianten nebeneinander: Front von vorne, RC522-Umriss, Antennenmitte und Abstände zu
    den Außenkanten.

    material: Materialstärke in mm (2 mm Sperrholz, für 3D-Druck die Wandstärke).
    """
    t = lambda k, **kw: i18n.t(k, sprache, **kw)   # noqa: E731
    z = lambda x: _zahl(x, sprache)                # noqa: E731
    S = 3.2                                        # px pro mm
    rand_l, rand_o, luecke = 90, 70, 190
    teile_svg, x0 = [], rand_l
    hoehe = 0
    for variante, titel in VARIANTEN:
        m = masse(variante, material)
        W, H = m["W"], m["H"]
        X = lambda mm: x0 + mm * S                  # noqa: E731
        Y = lambda mm: rand_o + mm * S              # noqa: E731
        o = []
        o.append(f'<text x="{X(W / 2)}" y="{rand_o - 38}" class="titel" text-anchor="middle">{t(titel)}</text>')
        o.append(f'<text x="{X(W / 2)}" y="{rand_o - 18}" class="klein" text-anchor="middle">'
                 f'{t("gehaeuse.masse_aussen", w=z(W), h=z(H))}</text>')
        o.append(f'<rect x="{X(0)}" y="{Y(0)}" width="{W * S}" height="{H * S}" rx="4" class="front"/>')
        # Display-Fenster bzw. LCD-Ausschnitt als Orientierung
        dd = material - 2.0
        if variante == "dsi":
            fw, fh = g.AKTIV_W + 2 * g.FENSTER_RAND, g.AKTIV_H + 2 * g.FENSTER_RAND
            fcx, fcy = W / 2, g.DISP_OBEN + g.DISP_H / 2 + dd
            fr = 3.0
        elif variante == "tft":
            # Platine des Farbdisplays (gestrichelt, hinter dem Rahmen) mit Maßen ab Oberkante
            tw, th = g.TFT_PLATINE_W, g.TFT_PLATINE_H
            tx, ty = W / 2 - tw / 2, g.TFT_OBEN + dd
            o.append(f'<rect x="{X(tx)}" y="{Y(ty)}" width="{tw * S}" height="{th * S}" rx="2" class="tft"/>')
            for i in range(8):     # Anschlussleiste unten
                o.append(f'<circle cx="{X(W / 2 + (i - 3.5) * 2.54)}" cy="{Y(ty + th - 2.2)}" r="2.6" class="pin"/>')
            for sx in (-1, 1):     # Befestigungslöcher M2
                for sy in (-1, 1):
                    o.append(f'<circle cx="{X(W / 2 + sx * g.TFT_LOCH_X / 2)}" cy="{Y(ty + th / 2 + sy * g.TFT_LOCH_Y / 2)}" '
                             f'r="{g.TFT_LOCH_D / 2 * S}" class="tft_loch"/>')
            o.append(f'<path d="M{X(tx)},{Y(ty)} H{X(-6)} M{X(tx)},{Y(ty + th)} H{X(-6)}" class="hilfe"/>')
            for y1, y2, txt in ((0, ty, z(ty)), (ty, ty + th, z(th))):
                o.append(f'<path d="M{X(-4)},{Y(y1)} V{Y(y2)}" class="masslinie"/>')
                for yy in (y1, y2):
                    o.append(f'<path d="M{X(-4) - 5},{Y(yy)} h10" class="masslinie"/>')
                o.append(f'<text x="{X(-4) - 8}" y="{(Y(y1) + Y(y2)) / 2 + 5}" class="mass" '
                         f'text-anchor="end">{txt}</text>')
            for i, zeile in enumerate(t("gehaeuse.masse_tft_platine", w=z(tw), h=z(th)).split(", ")):
                o.append(f'<text x="{X(tx + tw) + 8}" y="{Y(ty + th / 2) + i * 17}" class="klein">{zeile}</text>')
            fw, fh = g.TFT_AKTIV_W + 2 * g.TFT_FENSTER_RAND, g.TFT_AKTIV_H + 2 * g.TFT_FENSTER_RAND
            fcx, fcy = W / 2, ty + th / 2 + g.TFT_GLAS_DY
            fr = g.TFT_AKTIV_R + g.TFT_FENSTER_RAND
        else:
            fw, fh = g.LCD_RAHMEN_W, g.LCD_RAHMEN_H
            fcx, fcy = W / 2, g.LCD_OBEN + 18.0 + dd
            fr = 0.8
        o.append(f'<rect x="{X(fcx - fw / 2)}" y="{Y(fcy - fh / 2)}" width="{fw * S}" height="{fh * S}" rx="{fr * S}" class="fenster"/>')
        rx, ry, rw, rh = m["rahmen"]
        o.append(f'<rect x="{X(rx)}" y="{Y(ry)}" width="{rw * S}" height="{rh * S}" class="rahmen"/>')
        px, py, pw, ph = m["platine"]
        o.append(f'<rect x="{X(px)}" y="{Y(py)}" width="{pw * S}" height="{ph * S}" rx="3" class="platine"/>')
        # Antenne (Spule) links, Chip und Stiftleiste rechts – so liegt die Spule hinter dem Kartensymbol
        o.append(f'<rect x="{X(px + 4)}" y="{Y(py + 4)}" width="{38 * S}" height="{(ph - 8) * S}" rx="8" class="spule"/>')
        o.append(f'<text x="{X(px + 23)}" y="{Y(py + 11)}" class="spule_t" text-anchor="middle">'
                 f'{t("gehaeuse.masse_antenne")}</text>')
        for i in range(8):
            o.append(f'<circle cx="{X(px + pw - 2.6)}" cy="{Y(py + 5.9 + i * 2.54)}" r="3" class="pin"/>')
        o.append(f'<text x="{X(px + pw + 1.5)}" y="{Y(m["cy"]) + 5}" class="klein">{t("gehaeuse.masse_stiftleiste")}</text>')
        # Mitte
        cxp, cyp = X(m["cx"]), Y(m["cy"])
        o.append(f'<path d="M{cxp - 9},{cyp} h18 M{cxp},{cyp - 9} v18" class="mitte"/>')
        # LEDs als Orientierung
        for dx in (-g.LED_ABSTAND / 2, g.LED_ABSTAND / 2):
            o.append(f'<circle cx="{X(W / 2 + dx)}" cy="{Y(H - g.LED_VON_UNTEN - (material - 2.0))}" r="{2.5 * S}" class="led"/>')

        def mass_v(x, y1, y2, txt):            # senkrechte Maßlinie (mm-Werte)
            o.append(f'<path d="M{X(x)},{Y(y1)} V{Y(y2)}" class="masslinie"/>')
            for yy in (y1, y2):
                o.append(f'<path d="M{X(x) - 5},{Y(yy)} h10" class="masslinie"/>')
            o.append(f'<text x="{X(x) + 7}" y="{(Y(y1) + Y(y2)) / 2 + 5}" class="mass">{txt}</text>')

        def mass_h(y, x1, x2, txt, unten=False):
            o.append(f'<path d="M{X(x1)},{Y(y)} H{X(x2)}" class="masslinie"/>')
            for xx in (x1, x2):
                o.append(f'<path d="M{X(xx)},{Y(y) - 5} v10" class="masslinie"/>')
            o.append(f'<text x="{(X(x1) + X(x2)) / 2}" y="{Y(y) + (19 if unten else -7)}" class="mass" '
                     f'text-anchor="middle">{txt}</text>')

        # Hilfslinien von der Platine zu den Maßketten
        o.append(f'<path d="M{X(px + pw)},{Y(py)} H{X(W + 9)} M{X(px + pw)},{Y(py + ph)} H{X(W + 9)}" class="hilfe"/>')
        mass_v(W + 7, 0, py, z(m["oben"]))
        mass_v(W + 7, py, py + ph, z(ph))
        mass_v(W + 7, py + ph, H, z(m["unten"]))
        my = py - 9                             # über dem RFID-Rahmen, frei von den LEDs
        mass_h(my, 0, px, z(m["links"]))
        mass_h(my, px, px + pw, z(pw))
        mass_h(my, px + pw, W, z(m["rechts"]))
        o.append(f'<path d="M{X(px)},{Y(my)} V{Y(py)} M{X(px + pw)},{Y(my)} V{Y(py)}" class="hilfe"/>')
        o.append(f'<text x="{X(W / 2)}" y="{Y(H) + 26}" class="klein" text-anchor="middle">'
                 f'{t("gehaeuse.masse_mitte", x=z(m["cx"]), y=z(m["cy"]))}</text>')
        teile_svg += o
        x0 += W * S + luecke
        hoehe = max(hoehe, rand_o + H * S + 40)
    breite = x0 - luecke + 70
    fuss = rand_o + hoehe - 30
    teile_svg.append(f'<text x="{rand_l}" y="{hoehe + 16}" class="klein">{t("gehaeuse.masse_hinweis1")}</text>')
    teile_svg.append(f'<text x="{rand_l}" y="{hoehe + 36}" class="klein">{t("gehaeuse.masse_hinweis2")}</text>')
    stil = """
      text { font-family: 'DejaVu Sans', Arial, sans-serif; fill: #1f2937 }
      .titel { font-size: 19px; font-weight: bold }
      .klein { font-size: 13px; fill: #4b5563 }
      .mass { font-size: 14px; font-weight: bold; fill: #b91c1c }
      .front { fill: #f3e7d3; stroke: #8b6b3d; stroke-width: 2 }
      .rahmen { fill: #e7d3b0; stroke: #8b6b3d; stroke-width: 1.2; stroke-dasharray: 5 3 }
      .platine { fill: #1d4ed8; fill-opacity: .82; stroke: #1e3a8a; stroke-width: 1.5 }
      .spule { fill: none; stroke: #fbbf24; stroke-width: 2.4 }
      .spule_t { font-size: 13px; fill: #fff; font-weight: bold }
      .pin { fill: #fbbf24; stroke: #92400e }
      .tft_loch { fill: #fff; stroke: #0e4d64; stroke-width: 1.5 }
      .mitte { stroke: #fff; stroke-width: 2 }
      .led { fill: #d1d5db; stroke: #6b7280 }
      .tft { fill: #0f766e; fill-opacity: .25; stroke: #0f766e; stroke-width: 1.5; stroke-dasharray: 6 3 }
      .fenster { fill: #374151; fill-opacity: .18; stroke: #6b7280; stroke-width: 1 }
      .masslinie { stroke: #b91c1c; stroke-width: 1.3; fill: none }
      .hilfe { stroke: #b91c1c; stroke-width: .8; stroke-dasharray: 3 3; fill: none }
    """
    del fuss
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{breite:.0f}" height="{hoehe + 50:.0f}" '
            f'viewBox="0 0 {breite:.0f} {hoehe + 50:.0f}"><style>{stil}</style>'
            f'<rect width="100%" height="100%" fill="#fff"/>' + "".join(teile_svg) + "</svg>")


def main():
    """Kommandozeile: Zeichnung als SVG schreiben oder mit ``--tabelle`` die Maße als Text ausgeben."""
    ap = argparse.ArgumentParser(description="Maßzeichnung RC522 im Gehäuse")
    ap.add_argument("--sprache", default="de")
    ap.add_argument("--material", type=float, default=2.0)
    ap.add_argument("--out", default=None)
    ap.add_argument("--tabelle", action="store_true")
    a = ap.parse_args()
    if a.tabelle:
        for mat in (2.0, 3.0):
            for v in g.VARIANTEN:
                m = masse(v, mat)
                print(f"{v:9} {mat:.0f} mm: außen {m['W']:.0f}×{m['H']:.0f}  Platine oben {m['oben']:.1f}  "
                      f"unten {m['unten']:.1f}  links {m['links']:.1f}  rechts {m['rechts']:.1f}  "
                      f"Mitte {m['cx']:.1f}/{m['cy']:.1f}  Rahmen {m['rahmen'][2]:.1f}×{m['rahmen'][3]:.1f} "
                      f"ab oben {m['rahmen'][1]:.1f} links {m['rahmen'][0]:.1f}")
        return
    Path(a.out or f"rc522_masse_{a.sprache}.svg").write_text(zeichnung(a.sprache, a.material), encoding="utf-8")


if __name__ == "__main__":
    main()
