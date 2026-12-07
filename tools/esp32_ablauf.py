#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Programmablaufplan (DIN 66001) der ESP32-Firmware als SVG/PNG, je Sprache.

    python3 tools/esp32_ablauf.py        # -> docs/anleitung/bilder/<sprache>/e_esp32_ablauf.png

Drei Spalten: ``setup()``, ``loop()`` und ``karteGelesen()`` aus ``client_esp32/tapgrid_esp32.ino``.
Symbole: Oval = Start/Ende, Rechteck = Verarbeitung, Rechteck mit doppelten Seitenlinien =
Unterprogramm, Raute = Verzweigung. Wird von ``tools/screenshots.py --nur-diagramme`` mit erzeugt;
bei Änderungen am Ablauf der Firmware hier nachziehen.
"""
import subprocess
import sys
from html import escape
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent

# Texte je Sprache (gehören nur zu diesem Bild)
TX = {
 "de": dict(titel="Programmablaufplan ESP32-Terminal (tapgrid_esp32.ino)", setup="setup()  – einmal nach dem Einschalten",
   loop="loop()  – etwa 50-mal pro Sekunde", karte="karteGelesen(uid)",
   start="Start", ende="Ende", zurueck="zurück",
   s1="Pins, LEDs, Summer", s2="Anzeige starten\n(LCD 1602 oder ST7789)", s3="RC522 initialisieren", s4="Flash-Puffer öffnen",
   s5="WLAN verbinden\n(bis 10 s warten)", s6="Uhrzeit per NTP\n(bis 5 s warten)", s7="ping()\nBegrüßung, Sprache",
   l1="LEDs und Summer\nweiterschalten", l2="Karte lesen", l3="neue Karte?\n(nicht dieselbe < 3 s)", l4="karteGelesen(uid)",
   l5="Meldung läuft?", l6="Seite weiterschalten\n(LCD alle 2,5 s)", l7="Ping fällig?\n60 s, offline 15 s", l8="ping()",
   l9="online und\nPuffer nicht leer?", l10="nachreichen()\ngepufferte Buchungen", l11="ruhe()\nUhr, Datum, Begrüßung",
   k1="POST /api/v1/stempeln\n{uid}", k2="HTTP 200?", k3="Status auswerten", k4="ok: Kommen/Gehen\ngesperrt: schon gebucht\nunbekannt/inaktiv: Fehler",
   k5="melden() + LED/Summer", k6="HTTP 400/401/403?", k7="Fehler anzeigen\n(Token, gesperrt)", k8="Uhrzeit gültig und\nPuffer frei?",
   k9="im Flash puffern\n„gespeichert“", k10="Fehler anzeigen", ja="ja", nein="nein",
   fuss="Kommen oder Gehen entscheidet der Server. Ohne Server speichert das Terminal nur „Karte X um Zeit Y“ (bis 300 Buchungen) und reicht sie nach."),
 "en": dict(titel="Program flowchart ESP32 terminal (tapgrid_esp32.ino)", setup="setup()  – once after power-on",
   loop="loop()  – about 50 times per second", karte="karteGelesen(uid)",
   start="Start", ende="End", zurueck="return",
   s1="Pins, LEDs, buzzer", s2="Start display\n(LCD 1602 or ST7789)", s3="Initialise RC522", s4="Open flash buffer",
   s5="Connect Wi-Fi\n(wait up to 10 s)", s6="Time via NTP\n(wait up to 5 s)", s7="ping()\ngreeting, language",
   l1="Advance LEDs\nand buzzer", l2="Read card", l3="New card?\n(not same one < 3 s)", l4="karteGelesen(uid)",
   l5="Message showing?", l6="Next page\n(LCD every 2.5 s)", l7="Ping due?\n60 s, offline 15 s", l8="ping()",
   l9="Online and\nbuffer not empty?", l10="nachreichen()\nsend buffered bookings", l11="ruhe()\nclock, date, greeting",
   k1="POST /api/v1/stempeln\n{uid}", k2="HTTP 200?", k3="Evaluate status", k4="ok: clock in/out\ngesperrt: already booked\nunbekannt/inaktiv: error",
   k5="melden() + LED/buzzer", k6="HTTP 400/401/403?", k7="Show error\n(token, blocked)", k8="Time valid and\nbuffer free?",
   k9="Store in flash\n“saved”", k10="Show error", ja="yes", nein="no",
   fuss="The server decides clock-in or clock-out. Without a server the terminal only stores “card X at time Y” (up to 300 bookings) and sends them later."),
}


def pap_svg(sprache="de"):
    """SVG des Ablaufplans in der Sprache (unbekannte Sprachen: Englisch)."""
    t = TX.get(sprache, TX["en"])
    o = []
    W, H = 1820, 1180
    BW, BH, DW, DH = 250, 62, 250, 84

    def texte(cx, cy, s, gr=17, fett=False):
        zl = s.split("\n")
        y0 = cy - (len(zl) - 1) * (gr + 3) / 2 + gr * 0.35
        for i, z in enumerate(zl):
            o.append(f'<text x="{cx}" y="{y0 + i * (gr + 3):.1f}" text-anchor="middle" font-size="{gr}"'
                     f'{" font-weight=\"bold\"" if fett else ""}>{escape(z)}</text>')

    def proz(cx, cy, s, unter=False, h=BH, w=BW):
        o.append(f'<rect x="{cx - w/2}" y="{cy - h/2}" width="{w}" height="{h}" fill="#eef3fb" stroke="#1f5fbf" stroke-width="2.5"/>')
        if unter:   # Unterprogramm: doppelte Seitenlinien
            for dx in (w/2 - 12, -w/2 + 12):
                o.append(f'<path d="M{cx + dx},{cy - h/2} V{cy + h/2}" stroke="#1f5fbf" stroke-width="2"/>')
        texte(cx, cy, s, 16)

    def ent(cx, cy, s):
        o.append(f'<path d="M{cx},{cy - DH/2} L{cx + DW/2},{cy} L{cx},{cy + DH/2} L{cx - DW/2},{cy} Z" fill="#fff8e6" stroke="#9a6700" stroke-width="2.5"/>')
        texte(cx, cy, s, 15)

    def term(cx, cy, s):
        bw = max(160, len(s) * 11 + 30)
        o.append(f'<rect x="{cx - bw/2}" y="{cy - 22}" width="{bw}" height="44" rx="22" fill="#eef7ee" stroke="#2e7d32" stroke-width="2.5"/>')
        texte(cx, cy, s, 16, True)

    def pfeil(pts, label=None, lpos=None):
        d = "M" + " L".join(f"{x},{y}" for x, y in pts)
        o.append(f'<path d="{d}" fill="none" stroke="#444" stroke-width="2" marker-end="url(#p)"/>')
        if label:
            x, y = lpos
            o.append(f'<text x="{x}" y="{y}" font-size="14" fill="#444" font-style="italic">{escape(label)}</text>')

    def linie(pts):
        d = "M" + " L".join(f"{x},{y}" for x, y in pts)
        o.append(f'<path d="{d}" fill="none" stroke="#444" stroke-width="2"/>')

    o += [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="DejaVu Sans, sans-serif">',
          '<defs><marker id="p" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#444"/></marker></defs>',
          f'<rect width="{W}" height="{H}" fill="white"/>',
          f'<text x="30" y="46" font-size="28" font-weight="bold">{escape(t["titel"])}</text>']

    # ---- Spalte 1: setup()
    x = 180
    o.append(f'<text x="30" y="100" font-size="19" font-weight="bold">{escape(t["setup"])}</text>')
    ys = [150, 240, 330, 420, 510, 600, 690, 780, 870]
    term(x, ys[0], t["start"])
    for i, k in enumerate(["s1", "s2", "s3", "s4", "s5", "s6", "s7"]):
        proz(x, ys[i + 1], t[k], unter=(k == "s7"))
    term(x, ys[8], t["ende"] + " → loop()")
    for a, b in zip(ys, ys[1:]):
        pfeil([(x, a + (22 if a == ys[0] else BH/2)), (x, b - (22 if b == ys[8] else BH/2))])

    # ---- Spalte 2: loop()
    x, xr = 640, 920
    o.append(f'<text x="{x + 120}" y="100" text-anchor="middle" font-size="19" font-weight="bold">{escape(t["loop"])}</text>')
    y = {"st": 150, "l1": 235, "l2": 320, "l3": 420, "l5": 560, "l7": 700, "l9": 850, "l11": 990, "en": 1080}
    term(x, y["st"], t["start"])
    proz(x, y["l1"], t["l1"]); proz(x, y["l2"], t["l2"])
    ent(x, y["l3"], t["l3"]); proz(xr, y["l3"], t["l4"], unter=True)
    ent(x, y["l5"], t["l5"]); proz(xr, y["l5"], t["l6"])
    ent(x, y["l7"], t["l7"]); proz(xr, y["l7"], t["l8"], unter=True)
    ent(x, y["l9"], t["l9"]); proz(xr, y["l9"], t["l10"], unter=True)
    proz(x, y["l11"], t["l11"], unter=True)
    term(x, y["en"], t["ende"])
    pfeil([(x, y["st"] + 22), (x, y["l1"] - BH/2)])
    pfeil([(x, y["l1"] + BH/2), (x, y["l2"] - BH/2)])
    pfeil([(x, y["l2"] + BH/2), (x, y["l3"] - DH/2)])
    # neue Karte? ja -> rechts, zurück unter die Raute
    pfeil([(x + DW/2, y["l3"]), (xr - BW/2, y["l3"])], t["ja"], (x + DW/2 + 6, y["l3"] - 8))
    m3 = y["l3"] + DH/2 + 28
    linie([(xr, y["l3"] + BH/2), (xr, m3), (x, m3)])
    pfeil([(x, y["l3"] + DH/2), (x, y["l5"] - DH/2)], t["nein"], (x + 8, y["l3"] + DH/2 + 18))
    # Meldung läuft? ja -> Seite weiterschalten -> Ende
    pfeil([(x + DW/2, y["l5"]), (xr - BW/2, y["l5"])], t["ja"], (x + DW/2 + 6, y["l5"] - 8))
    xe = xr + BW/2 + 40
    pfeil([(xr + BW/2, y["l5"]), (xe, y["l5"]), (xe, y["en"]), (x + 80, y["en"])])
    pfeil([(x, y["l5"] + DH/2), (x, y["l7"] - DH/2)], t["nein"], (x + 8, y["l5"] + DH/2 + 18))
    # Ping fällig?
    pfeil([(x + DW/2, y["l7"]), (xr - BW/2, y["l7"])], t["ja"], (x + DW/2 + 6, y["l7"] - 8))
    m7 = y["l7"] + DH/2 + 28
    linie([(xr, y["l7"] + BH/2), (xr, m7), (x, m7)])
    pfeil([(x, y["l7"] + DH/2), (x, y["l9"] - DH/2)], t["nein"], (x + 8, y["l7"] + DH/2 + 18))
    # online und Puffer?
    pfeil([(x + DW/2, y["l9"]), (xr - BW/2, y["l9"])], t["ja"], (x + DW/2 + 6, y["l9"] - 8))
    m9 = y["l9"] + DH/2 + 28
    linie([(xr, y["l9"] + BH/2), (xr, m9), (x, m9)])
    pfeil([(x, y["l9"] + DH/2), (x, y["l11"] - BH/2)], t["nein"], (x + 8, y["l9"] + DH/2 + 18))
    pfeil([(x, y["l11"] + BH/2), (x, y["en"] - 22)])

    # ---- Spalte 3: karteGelesen()
    x, xr = 1330, 1620
    o.append(f'<text x="{x + 100}" y="100" text-anchor="middle" font-size="19" font-weight="bold">{escape(t["karte"])}</text>')
    y = {"st": 150, "k1": 240, "k2": 345, "k3": 345, "k6": 520, "k8": 690, "k9": 820, "en": 1080}
    term(x, y["st"], t["start"])
    proz(x, y["k1"], t["k1"])
    ent(x, y["k2"], t["k2"])
    proz(xr, 345, t["k4"], h=86)
    proz(xr, 455, t["k5"], unter=True)
    ent(x, y["k6"], t["k6"]); proz(xr, y["k6"] + 110, t["k7"])
    ent(x, y["k8"], t["k8"])
    proz(x, y["k9"], t["k9"]); proz(xr, y["k8"] + 130, t["k10"])
    term(x, y["en"], t["zurueck"])
    pfeil([(x, y["st"] + 22), (x, y["k1"] - BH/2)])
    pfeil([(x, y["k1"] + BH/2), (x, y["k2"] - DH/2)])
    pfeil([(x + DW/2, y["k2"]), (xr - BW/2, y["k2"])], t["ja"], (x + DW/2 + 6, y["k2"] - 8))
    pfeil([(xr, 345 + 43), (xr, 455 - BH/2)])
    xe = xr + BW/2 + 30
    sammel = y["en"] - 60
    linie([(xr + BW/2, 455), (xe, 455), (xe, sammel)])
    pfeil([(x, y["k2"] + DH/2), (x, y["k6"] - DH/2)], t["nein"], (x + 8, y["k2"] + DH/2 + 18))
    pfeil([(x + DW/2, y["k6"]), (xr, y["k6"]), (xr, y["k6"] + 110 - BH/2)], t["ja"], (x + DW/2 + 6, y["k6"] - 8))
    linie([(xr + BW/2, y["k6"] + 110), (xe, y["k6"] + 110)])
    pfeil([(x, y["k6"] + DH/2), (x, y["k8"] - DH/2)], t["nein"], (x + 8, y["k6"] + DH/2 + 18))
    pfeil([(x, y["k8"] + DH/2), (x, y["k9"] - BH/2)], t["ja"], (x + 8, y["k8"] + DH/2 + 18))
    pfeil([(x + DW/2, y["k8"]), (xr, y["k8"]), (xr, y["k8"] + 130 - BH/2)], t["nein"], (x + DW/2 + 6, y["k8"] - 8))
    linie([(xr + BW/2, y["k8"] + 130), (xe, y["k8"] + 130)])
    linie([(x, y["k9"] + BH/2), (x, sammel)])
    linie([(xe, sammel), (x, sammel)])
    pfeil([(x, sammel), (x, y["en"] - 22)])

    o.append(f'<text x="30" y="{H - 30}" font-size="17" fill="#555">{escape(t["fuss"])}</text>')
    o.append('</svg>')
    return "\n".join(o)

def erzeugen(sprache, ziel: Path):
    """``e_esp32_ablauf.png`` in den Bilderordner einer Sprache schreiben (braucht rsvg-convert)."""
    ziel.mkdir(parents=True, exist_ok=True)
    svg = ziel / "e_esp32_ablauf.svg"
    svg.write_text(pap_svg(sprache), encoding="utf-8")
    subprocess.run(["rsvg-convert", "-o", str(ziel / "e_esp32_ablauf.png"), str(svg)], check=True)
    svg.unlink()


if __name__ == "__main__":
    for code in (sys.argv[1:] or ["de", "en"]):
        erzeugen(code, WURZEL / "docs" / "anleitung" / "bilder" / code)
