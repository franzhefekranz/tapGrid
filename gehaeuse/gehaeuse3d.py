#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""3D-Druck-Gehäuse für das tapGrid-Terminal (OpenSCAD), mit Schnappverschluss.

Gleiche Maße, Ausschnitte und Gravuren wie das Lasergehäuse (gehaeuse.py): Die Löcher und Gravuren
werden aus dessen Teilen übernommen (als Bild gerendert und in Polygone umgewandelt), damit beide
Fassungen immer zusammenpassen.

Aufbau:
  Gehäuse  – Front mit vier Wänden aus einem Stück, gedruckt mit der Front nach unten;
             Gravur 0,6 mm vertieft, innen Rahmen für Display bzw. RC522.
  Deckel   – Rückwand mit umlaufendem Kragen, der ins Gehäuse greift; links und rechts je zwei
             federnde Rastzungen, die in Fenster der Seitenwände einschnappen (lösen: Rastnase
             durch das Fenster mit einem kleinen Schraubendreher eindrücken).

  python3 gehaeuse3d.py                         # alle Varianten und Sprachen -> 3d/*.scad
  openscad -D 'teil="gehaeuse"' -o x.stl 3d/tapgrid3d_lcd_de.scad
"""
import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))
import gehaeuse as g   # noqa: E402
from zeit import i18n  # noqa: E402

PX_MM = 20                 # Auflösung beim Umwandeln der 2D-Teile in Polygone

# --- Druckparameter (mm) -------------------------------------------------------------
WAND = 2.0                 # Wandstärke Gehäuse und Deckel
RADIUS = 3.0               # Außenradius der Kanten
GRAVUR_TIEFE = 0.6
GRAVUR_LINIE = 0.8         # Linienbreite der Gravur (Laser: 0,4) – druckbar mit 0,4er-Düse
KRAGEN_HOEHE = 12.0        # wie weit der Deckel ins Gehäuse greift
KRAGEN_DICKE = 1.5
SPIEL = 0.2                # Luft zwischen Kragen und Gehäusewand je Seite
RAST_BREITE = 8.0          # Breite einer Rastzunge
RAST_SCHLITZ = 1.0         # Schlitz links/rechts der Zunge
RAST_NASE = 1.0            # wie weit die Nase nach außen steht
RAST_NASE_HOEHE = 2.0      # Höhe der Nase (Rampe zum Einführen)
RAHMEN_HOEHE = 2.5         # Rahmen innen an der Front für Display / RC522
RAHMEN_WAND = 1.6
LEISTEN_HOEHE = 4.0        # ESP32-Halteleisten auf dem Deckel


def _rendern(svg_text, w, h):
    """SVG (in mm) als Graustufenbild mit PX_MM rendern."""
    with tempfile.TemporaryDirectory() as tmp:
        s, p = Path(tmp, "t.svg"), Path(tmp, "t.png")
        s.write_text(svg_text, encoding="utf-8")
        subprocess.run(["rsvg-convert", "-w", str(int(round(w * PX_MM))), "-h", str(int(round(h * PX_MM))),
                        "-b", "white", str(s), "-o", str(p)], check=True)
        bild = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
    return bild


def _polygone(bild, w, h, spiegeln=False):
    """Dunkle Flächen -> Liste von Konturen in mm (y nach oben, Ursprung unten links)."""
    maske = (bild < 235).astype(np.uint8) * 255
    konturen, _ = cv2.findContours(maske, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    sx, sy = w / bild.shape[1], h / bild.shape[0]
    out = []
    for k in konturen:
        if cv2.contourArea(k) < 2:
            continue
        k = cv2.approxPolyDP(k, 0.5, True)[:, 0, :]
        if len(k) < 3:
            continue
        pts = []
        for x, y in k:
            mx = (x + 0.5) * sx
            pts.append((w - mx if spiegeln else mx, h - (y + 0.5) * sy))
        out.append(pts)
    return out


def _svg_kopf(w, h):
    """SVG-Kopf in Millimetern mit weißem Hintergrund (für das Rendern in ein Graustufenbild)."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" viewBox="0 0 {w} {h}">'
            f'<rect x="0" y="0" width="{w}" height="{h}" fill="white"/>')


def loecher_svg(teil):
    """Löcher eines Teils schwarz auf weiß – wird gerendert und in Polygone für OpenSCAD umgewandelt."""
    o = [_svg_kopf(teil.w, teil.h), '<g fill="black" stroke="none">']
    for l in teil.loecher:
        if l[0] == "kreis":
            o.append(f'<circle cx="{l[1]:.3f}" cy="{l[2]:.3f}" r="{l[3]:.3f}"/>')
        elif l[0] == "rechteck":
            o.append(f'<path d="{g.rrect_path(*l[1:6])}"/>')
        elif l[0] == "schluessel":
            o.append(f'<path d="{g.schluessel_path(l[1], l[2], 0.0)}"/>')
    o.append("</g></svg>")
    return "".join(o)


def gravur_svg(teil):
    """Gravuren eines Teils als schwarze Linien (alle Laserebenen gleich tief)."""
    o = [_svg_kopf(teil.w, teil.h), f'<g stroke="black" stroke-width="{GRAVUR_LINIE}" fill="none">']
    for e in teil.gravur:   # Farben der Laserebenen spielen keine Rolle: alles wird gleich tief graviert
        o.append(re.sub(r'(fill|stroke)="#[0-9a-fA-F]{6}"', r'\1="black"', e))
    o.append("</g></svg>")
    return "".join(o)


def scad_polygone(name, konturen):
    """OpenSCAD-Modul ``name()`` mit einem ``polygon`` aus allen Konturen (Löcher als eigene Pfade)."""
    zeilen = [f"module {name}() {{"]
    if konturen:
        punkte, pfade, n = [], [], 0
        for k in konturen:
            punkte += k
            pfade.append(list(range(n, n + len(k))))
            n += len(k)
        zeilen.append("  polygon(points=[" + ",".join(f"[{x:.3f},{y:.3f}]" for x, y in punkte) + "],")
        zeilen.append("          paths=[" + ",".join("[" + ",".join(map(str, p)) + "]" for p in pfade) + "]);")
    zeilen.append("}")
    return "\n".join(zeilen)


def erzeugen(variante, sprache):
    """``.scad``-Datei einer Variante in einer Sprache schreiben: Gehäuse, Deckel mit Rasthaken, Löcher und Gravuren
    aus dem Lasergehäuse.

    """
    g.SPRACHE["code"] = sprache
    teile, info = g.bauen(variante)
    t = {x.name: x for x in teile}
    front, rueck = t["Front"], t["Rückwand"]
    W, H, D = info["W"], info["H"], info["D"]
    front_loch = _polygone(_rendern(loecher_svg(front), W, H), W, H)
    front_grav = _polygone(_rendern(gravur_svg(front), W, H), W, H)
    rueck_loch = _polygone(_rendern(loecher_svg(rueck), W, H), W, H, spiegeln=True)

    # Rahmen innen an der Front (Lage aus dem Lasergehäuse, y nach oben umgerechnet)
    rahmen = []
    for (cx, cy, w, h) in getattr(front, "gravur_hinten", []):
        name = "rfid" if abs(w - (g.RC522_W + 2 * g.RFID_RAHMEN_RAND)) < 0.01 else "display"
        if name == "display" and not (variante == "dsi" or info.get("tft")):
            continue
        ir, hh = 0.0, RAHMEN_HOEHE
        if name == "rfid":
            iw, ih = g.RC522_W, g.RC522_H
        elif info.get("tft"):       # Farbdisplay: Rahmen um das Glas, Ecken gerundet, so hoch wie das Glas dick
            iw, ih = g.TFT_GLAS_W + g.TFT_SPIEL, g.TFT_GLAS_H + g.TFT_SPIEL
            ir, hh = g.TFT_GLAS_R + g.TFT_SPIEL / 2, g.TFT_GLAS_D
        else:
            iw, ih = g.DISP_W + g.DISP_SPIEL, g.DISP_H + g.DISP_SPIEL
        rahmen.append((cx, H - cy, iw, ih, ir, hh))
    # Farbdisplay: vier Pfosten an den Platinenlöchern (so hoch wie das Glas), M2-Schrauben von vorne
    pfosten = []
    if info.get("tft"):
        tft_cy = g.TFT_OBEN + g.TFT_PLATINE_H / 2
        pfosten = [(W / 2 + sx * g.TFT_LOCH_X / 2, H - (tft_cy + sy * g.TFT_LOCH_Y / 2))
                   for sx in (-1, 1) for sy in (-1, 1)]
    leisten = []
    if variante.replace("_tft", "") in ("esp32", "c3"):
        for (cx, cy, w, h) in rueck.gravur_hinten:          # U aus drei Leisten, unten offen
            x, y = W - cx, H - cy
            L = g.ESP_LEISTE
            B = w - 2 * L
            leisten += [(x - B / 2 - L / 2, y, L, h), (x + B / 2 + L / 2, y, L, h), (x, y + h / 2 - L / 2, w, L)]
    texte = {k: i18n.t("gehaeuse." + k, sprache) for k in ("karte", "ok", "fehler")}

    zeilen = [
        f"// tapGrid-Terminal, 3D-Druck-Gehäuse mit Schnappverschluss – Variante {variante}, Gravur {sprache}",
        f"// Erzeugt von gehaeuse/gehaeuse3d.py aus dem Lasergehäuse – nicht von Hand ändern.",
        f"// Gravurtexte: {texte['karte']} / {texte['ok']} / {texte['fehler']}",
        "// teil = \"gehaeuse\" (Front nach unten drucken) | \"deckel\" | \"blende\" | \"beide\" (Ansicht, auseinandergezogen)",
        'teil = "beide";',
        "$fn = 40;",
        f"W = {W}; H = {H}; D = {D};",
        f"wand = {WAND}; r = {RADIUS}; gravur = {GRAVUR_TIEFE};",
        f"kragen_h = {KRAGEN_HOEHE}; kragen_d = {KRAGEN_DICKE}; spiel = {SPIEL};",
        f"rast_b = {RAST_BREITE}; rast_schlitz = {RAST_SCHLITZ}; nase = {RAST_NASE}; nase_h = {RAST_NASE_HOEHE};",
        f"rahmen_h = {RAHMEN_HOEHE}; rahmen_w = {RAHMEN_WAND}; leisten_h = {LEISTEN_HOEHE};",
        "rast_y = [H * 0.3, H * 0.7];          // Lage der Rastzungen links und rechts",
        "// Kabelzuführung unten: Öffnung im Boden vor dem Kragen, verschraubte Blende (M3, Mutter innen)",
        f"oeff_w = {g.KABEL_OEFFNUNG_W}; oeff_h = {g.KABEL_OEFFNUNG_H};",
        f"blende_w = {g.BLENDE_W}; blende_h = {g.BLENDE_H}; schraube_x = {g.BLENDE_SCHRAUBE_X}; schraube_d = {g.BLENDE_SCHRAUBE_D};",
        "schlitze = [" + ", ".join(f"[{dx}, {b}]" for dx, b in g.BLENDE_SCHLITZE) + "];   // [Versatz, Breite]",
        "zk = (wand + kragen_h + D - wand) / 2;  // Mitte der Öffnung in der Tiefe",
        "",
        scad_polygone("front_loecher", front_loch),
        scad_polygone("front_gravur", front_grav),
        scad_polygone("rueck_loecher", rueck_loch),
        "",
        "module rbox(w, h, d, rr) {   // Quader mit runden senkrechten Kanten, Ecke unten links im Ursprung",
        "  rr2 = max(rr, 0.01);",
        "  hull() for (x = [rr2, w - rr2], y = [rr2, h - rr2]) translate([x, y, 0]) cylinder(r = rr2, h = d);",
        "}",
        "",
        "module rahmen(cx, cy, iw, ih, z0, hh, ir = 0) {",
        "  translate([cx - iw / 2 - rahmen_w, cy - ih / 2 - rahmen_w, z0]) difference() {",
        "    cube([iw + 2 * rahmen_w, ih + 2 * rahmen_w, hh]);",
        "    translate([rahmen_w, rahmen_w, -1]) if (ir > 0) hull() for (x = [ir, iw - ir], y = [ir, ih - ir])",
        "      translate([x, y, 0]) cylinder(r = ir, h = hh + 2); else cube([iw, ih, hh + 2]);",
        "  }",
        "}",
        "",
        "// Fenster für die Rastnasen in den Seitenwänden (Lage passend zum Deckel)",
        "module rast_fenster() {",
        "  z_fang = wand + kragen_h - nase_h;           // Fangkante der Nase",
        "  for (y = rast_y, x = [-1, W - wand - 1])",
        "    translate([x, y - (rast_b + 1) / 2, z_fang - 0.15]) cube([wand + 2, rast_b + 1, nase_h + 0.45]);",
        "}",
        "",
        "module gehaeuse() {   // zusammengebaut: Front oben (z = D), offen nach unten, steht auf dem Deckel",
        "  difference() {",
        "    union() {",
        "      difference() {",
        "        translate([0, 0, wand]) rbox(W, H, D - wand, r);",
        "        translate([wand, wand, wand - 1]) rbox(W - 2 * wand, H - 2 * wand, D - 2 * wand + 1, r - wand);",
        "      }",
    ]
    for (cx, cy, iw, ih, ir, hh) in rahmen:
        zeilen.append(f"      rahmen({cx:.3f}, {cy:.3f}, {iw:.3f}, {ih:.3f}, D - wand - {hh}, {hh} + 0.01, {ir:.2f});")
    for (px, py) in pfosten:     # Pfosten für die Displayplatine (Ø 5 mm, so hoch wie das Glas)
        zeilen.append(f"      translate([{px:.3f}, {py:.3f}, D - wand - {g.TFT_GLAS_D}]) "
                      f"cylinder(d = 5, h = {g.TFT_GLAS_D} + 0.01, $fn = 24);")
    zeilen += ["    }"]
    for (px, py) in pfosten:     # M2-Bohrung durch Front und Pfosten
        zeilen.append(f"    translate([{px:.3f}, {py:.3f}, D - wand - {g.TFT_GLAS_D} - 1]) "
                      f"cylinder(d = {g.TFT_LOCH_D}, h = wand + {g.TFT_GLAS_D} + 2, $fn = 16);")
    zeilen += [
        "    translate([0, 0, D - wand - 1]) linear_extrude(wand + 2) front_loecher();",
        "    translate([0, 0, D - gravur]) linear_extrude(gravur + 1) front_gravur();",
        "    rast_fenster();",
        "    // Kabelöffnung und Schraublöcher der Blende im Boden",
        "    translate([W / 2 - oeff_w / 2, -1, zk - oeff_h / 2]) cube([oeff_w, wand + 2, oeff_h]);",
        "    for (sx = [-1, 1]) translate([W / 2 + sx * schraube_x, -1, zk]) rotate([-90, 0, 0]) cylinder(d = schraube_d, h = wand + 2);",
        "    // Lüftung oben und unten (hinter dem Kragen)",
        "    for (x = [W / 2 - 42 : 6 : W / 2 + 42], z = [wand + kragen_h + 4 : 6 : D - wand - 4], y = [-1, H - wand - 1])",
        "      if ((round((x - W / 2) / 6) + round(z / 6)) % 2 == 0 &&",
        "          !(y < 0 && abs(x - W / 2) < blende_w / 2 + 3 && abs(z - zk) < blende_h / 2 + 3))",
        "        translate([x, y, z]) rotate([-90, 0, 0]) cylinder(d = 3, h = wand + 2);",
        "  }",
        "}",
        "",
        "module nase(links) {   // Keil: unten (Fangkante) volle Höhe, nach oben (Einführseite) auslaufend",
        "  hull() {",
        "    translate([links ? -nase : -0.05, 0, 0]) cube([nase + 0.05, rast_b - 1, 0.01]);",
        "    translate([links ? -0.01 : -0.05, 0, nase_h]) cube([0.06, rast_b - 1, 0.01]);",
        "  }",
        "}",
        "",
        "module deckel() {   // Außenseite unten (z = 0), Kragen nach oben",
        "  aw = W - 2 * wand - 2 * spiel; ah = H - 2 * wand - 2 * spiel;   // Außenmaß Kragen",
        "  x0 = wand + spiel; y0 = wand + spiel;",
        "  difference() {",
        "    union() {",
        "      rbox(W, H, wand, r);",
        "      translate([x0, y0, wand - 0.01]) difference() {",
        "        rbox(aw, ah, kragen_h + 0.01, r - wand);",
        "        translate([kragen_d, kragen_d, -1]) rbox(aw - 2 * kragen_d, ah - 2 * kragen_d, kragen_h + 2, 0.5);",
        "      }",
        "      for (y = rast_y) {",
        "        translate([x0, y - (rast_b - 1) / 2, wand + kragen_h - nase_h]) nase(true);",
        "        translate([x0 + aw, y - (rast_b - 1) / 2, wand + kragen_h - nase_h]) nase(false);",
        "      }",
    ]
    for (x, y, w, h) in leisten:
        zeilen.append(f"      translate([{x - w / 2:.3f}, {y - h / 2:.3f}, wand - 0.01]) cube([{w:.3f}, {h:.3f}, leisten_h]);")
    zeilen += [
        "    }",
        "    translate([0, 0, -1]) linear_extrude(wand + 2) rueck_loecher();",
        "    // Schlitze neben jeder Rastzunge: sie federt frei über (kragen_h - 1) mm",
        "    for (y = rast_y, x = [x0 - 1, x0 + aw - kragen_d - 1], s = [-1, 1])",
        "      translate([x, y + s * (rast_b / 2 + rast_schlitz / 2) - rast_schlitz / 2, wand + 1])",
        "        cube([kragen_d + 2, rast_schlitz, kragen_h + 1]);",
        "  }",
        "}",
        "",
        "module blende() {   // Kabelblende: Schlitze offen zur Kante, Kabel seitlich einlegen",
        "  linear_extrude(wand) difference() {",
        "    offset(r = 2) offset(delta = -2) square([blende_w, blende_h]);",
        "    for (s = schlitze) {",
        "      translate([blende_w / 2 + s[0] - s[1] / 2, -1]) square([s[1], blende_h / 2 + 1]);",
        "      translate([blende_w / 2 + s[0], blende_h / 2]) circle(d = s[1]);",
        "    }",
        "    for (sx = [-1, 1]) translate([blende_w / 2 + sx * schraube_x, blende_h / 2]) circle(d = schraube_d);",
        "  }",
        "}",
        "",
        'if (teil == "gehaeuse") translate([0, H, D]) rotate([180, 0, 0]) gehaeuse();   // Front aufs Druckbett',
        'else if (teil == "deckel") deckel();',
        'else if (teil == "blende") blende();',
        "else {",
        "  color(\"#d8d8d8\") translate([0, 0, 25]) gehaeuse();",
        "  color(\"#9ab\") deckel();",
        "  color(\"#9ab\") translate([W / 2 - blende_w / 2, -12, 25 + zk - blende_h / 2]) rotate([90, 0, 0]) mirror([0, 0, 1]) blende();",
        "}",
        "",
    ]
    return "\n".join(zeilen)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--variante", choices=g.VARIANTEN, action="append")
    ap.add_argument("--sprache", action="append")
    a = ap.parse_args()
    ziel = HIER / "3d"
    ziel.mkdir(exist_ok=True)
    for v in a.variante or g.VARIANTEN:
        for s in a.sprache or ["de", "en"]:
            datei = ziel / f"tapgrid3d_{v}_{s}.scad"
            datei.write_text(erzeugen(v, s), encoding="utf-8")
            print(datei.relative_to(HIER.parent), f"{datei.stat().st_size // 1024} KB")
