#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Erzeugt den Fritzing-Schaltplan tapgrid.fzz (inkl. eingebetteter Bauteile) und eine SVG-Übersicht.

Alle Bauteile (Pi-GPIO-Leiste, RC522, LEDs, Widerstände, Transistor, Summer, Display-Versorgung) sind als
eigene Fritzing-Teile in der .fzz eingebettet, damit die Datei ohne Zusatz-Bibliotheken öffnet.
Breadboard- und Schaltplanansicht enthalten verdrahtete Leitungen; die Leiterplattenansicht zeigt Luftlinien.
"""
import os
import shutil
import subprocess
import sys
import zipfile
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from zeit import i18n   # noqa: E402

DPI = 90  # Fritzing-Szene: 90 px pro Zoll

PI_PINS = ["3V3", "5V", "GPIO2 SDA", "5V", "GPIO3 SCL", "GND", "GPIO4", "GPIO14 TXD", "GND", "GPIO15 RXD",
           "GPIO17", "GPIO18", "GPIO27", "GND", "GPIO22", "GPIO23", "3V3", "GPIO24", "GPIO10 MOSI", "GND",
           "GPIO9 MISO", "GPIO25", "GPIO11 SCLK", "GPIO8 CE0", "GND", "GPIO7 CE1", "ID_SD", "ID_SC", "GPIO5", "GND",
           "GPIO6", "GPIO12", "GPIO13", "GND", "GPIO19", "GPIO16", "GPIO26", "GPIO20", "GND", "GPIO21"]

# Bauteile: id, Titel, Label, Pins, Farbe
TEILE = {
    "pi":   ("ZE_RPi4_GPIO", "Raspberry Pi 4 – GPIO-Leiste", "Pi", [f"{i+1} {n}" for i, n in enumerate(PI_PINS)], "#1b7f3a"),
    "rfid": ("ZE_RC522", "RFID-Leser RC522 (13,56 MHz)", "RFID", ["SDA", "SCK", "MOSI", "MISO", "IRQ", "GND", "RST", "3.3V"], "#1f4fa8"),
    "disp": ("ZE_DSI_Power", "Waveshare 4.3\" DSI – Versorgung", "LCD", ["5V", "GND"], "#333333"),
    "r1":   ("ZE_Resistor", "Widerstand", "R", ["1", "2"], "#c8a165"),
    "led":  ("ZE_LED", "LED 5 mm", "LED", ["Anode +", "Kathode −"], "#d33"),
    "q":    ("ZE_NPN", "NPN-Transistor BC547 (E-B-C)", "Q", ["E", "B", "C"], "#222"),
    "bz":   ("ZE_Buzzer", "Aktiver Summer 5 V", "BZ", ["+", "−"], "#111"),
    "lcd":  ("ZE_LCD1602_I2C", "LCD 1602 mit I²C-Adapter (optional, Client)", "LCD", ["GND", "VCC", "SDA", "SCL"], "#2a5d8f"),
    "rtc":  ("ZE_DS3231", "RTC DS3231 (Server)", "RTC", ["VCC", "GND", "SDA", "SCL"], "#6b2fa3"),
    "tft":  ("ZE_ST7789", "Farbdisplay ST7789 1,69\" SPI (optional, statt LCD 1602)", "TFT",
             ["GND", "VCC", "SCL", "SDA", "RES", "DC", "CS", "BLK"], "#0e4d64"),
}

# Instanzen: name -> (teil, titel, Eigenschaftstext, bb_pos, sch_pos, pcb_pos)
INSTANZEN = {
    "Pi1":   ("pi", "Raspberry Pi 4", "", (40, 40), (40, 40), (40, 40)),
    "RFID1": ("rfid", "RC522", "", (420, 40), (520, 60), (300, 40)),
    "LCD1":  ("disp", "DSI-Display", "Bandkabel an DSI-Port", (420, 220), (520, 0), (300, 200)),
    "R1":    ("r1", "R1 330 Ω", "330 Ω", (420, 300), (430, 250), (300, 260)),
    "R2":    ("r1", "R2 330 Ω", "330 Ω", (420, 350), (430, 300), (300, 300)),
    "LED1":  ("led", "LED1 grün", "grün", (540, 300), (560, 250), (380, 260)),
    "LED2":  ("led", "LED2 rot", "rot", (540, 350), (560, 300), (380, 300)),
    "R3":    ("r1", "R3 1 kΩ", "1 kΩ", (420, 400), (430, 360), (300, 340)),
    "Q1":    ("q", "Q1 BC547", "BC547", (540, 400), (560, 360), (380, 340)),
    "BZ1":   ("bz", "BZ1 Summer", "aktiv 5 V", (660, 400), (690, 360), (460, 340)),
    "LCD2":  ("lcd", "LCD 1602 I2C (optional)", "Adresse 0x27/0x3F", (620, 40), (720, 60), (460, 40)),
    "RTC1":  ("rtc", "DS3231 RTC (Server)", "I2C 0x68", (620, 170), (720, 180), (460, 200)),
    "TFT1":  ("tft", "ST7789 Farbdisplay (optional)", "240 × 280, SPI0 CE1", (780, 40), (900, 60), (560, 40)),
}

# Verbindungen: (Instanz, Pin-Index) – (Instanz, Pin-Index), Farbe, Signal
P = lambda n: n - 1  # noqa: E731  physische Pinnummer -> Index
NETZE = [
    (("Pi1", P(17)), ("RFID1", 7), "#ff7f00", "3,3 V"),
    (("Pi1", P(20)), ("RFID1", 5), "#000000", "GND"),
    (("Pi1", P(19)), ("RFID1", 2), "#2c7be5", "MOSI"),
    (("Pi1", P(21)), ("RFID1", 3), "#8e44ad", "MISO"),
    (("Pi1", P(23)), ("RFID1", 1), "#f1c40f", "SCK"),
    (("Pi1", P(24)), ("RFID1", 0), "#16a085", "SDA/CS"),
    (("Pi1", P(22)), ("RFID1", 6), "#7f8c8d", "RST"),
    (("Pi1", P(2)), ("LCD1", 0), "#e00000", "5 V Display"),
    (("Pi1", P(6)), ("LCD1", 1), "#000000", "GND Display"),
    (("Pi1", P(16)), ("R1", 0), "#27ae60", "GPIO23 LED grün"),
    (("R1", 1), ("LED1", 0), "#27ae60", ""),
    (("LED1", 1), ("Pi1", P(25)), "#000000", "GND"),
    (("Pi1", P(18)), ("R2", 0), "#c0392b", "GPIO24 LED rot"),
    (("R2", 1), ("LED2", 0), "#c0392b", ""),
    (("LED2", 1), ("Pi1", P(30)), "#000000", "GND"),
    (("Pi1", P(12)), ("R3", 0), "#d35400", "GPIO18 Summer"),
    (("R3", 1), ("Q1", 1), "#d35400", ""),
    (("Q1", 0), ("Pi1", P(14)), "#000000", "GND"),
    (("Q1", 2), ("BZ1", 1), "#555555", ""),
    (("BZ1", 0), ("Pi1", P(4)), "#e00000", "5 V"),
    # optional: LCD 1602 (I2C) – vor allem für Client-Terminals ohne Touch-Display
    (("LCD2", 1), ("Pi1", P(4)), "#e00000", "5 V LCD"),
    (("LCD2", 0), ("Pi1", P(39)), "#000000", "GND LCD"),
    (("LCD2", 2), ("Pi1", P(3)), "#1abc9c", "SDA"),
    (("LCD2", 3), ("Pi1", P(5)), "#2980b9", "SCL"),
    # Server: DS3231 Echtzeituhr (I2C, 3,3 V)
    (("RTC1", 0), ("Pi1", P(1)), "#ff7f00", "3,3 V RTC"),
    (("RTC1", 1), ("Pi1", P(9)), "#000000", "GND RTC"),
    (("RTC1", 2), ("Pi1", P(3)), "#1abc9c", "SDA"),
    (("RTC1", 3), ("Pi1", P(5)), "#2980b9", "SCL"),
    # optional: Farbdisplay ST7789 statt LCD 1602 – teilt SPI0 mit dem RC522, eigenes CS (CE1)
    (("TFT1", 0), ("Pi1", P(34)), "#000000", "GND TFT"),
    (("TFT1", 1), ("Pi1", P(1)), "#ff7f00", "3,3 V TFT"),
    (("TFT1", 2), ("Pi1", P(23)), "#f1c40f", "SCK"),
    (("TFT1", 3), ("Pi1", P(19)), "#2c7be5", "MOSI"),
    (("TFT1", 4), ("Pi1", P(15)), "#95a5a6", "GPIO22 RES"),
    (("TFT1", 5), ("Pi1", P(13)), "#e67e22", "GPIO27 DC"),
    (("TFT1", 6), ("Pi1", P(26)), "#0e4d64", "CE1"),
    (("TFT1", 7), ("Pi1", P(33)), "#f39c12", "GPIO13 BLK"),
]

FONT = "Droid Sans, DejaVu Sans, Arial"


# ------------------------------------------------------------------ SVGs der Bauteile (Einheiten: 1/1000 Zoll)
def bb_svg(key):
    """Breadboard: Pins senkrecht im 0,1"-Raster an der linken Kante (Pi: 2×20-Leiste)."""
    mid, titel, label, pins, farbe = TEILE[key]
    teile = []
    if key == "pi":
        w, h = 1700, 2300
        teile.append(f'<rect x="0" y="0" width="{w}" height="{h}" rx="60" fill="{farbe}"/>')
        teile.append(f'<rect x="760" y="80" width="230" height="2040" fill="#222"/>')
        pos = []
        for i in range(40):
            col, row = i % 2, i // 2
            x, y = 825 + col * 100, 150 + row * 100
            pos.append((x, y))
            teile.append(f'<rect id="connector{i}pin" x="{x-25}" y="{y-25}" width="50" height="50" fill="#d4af37"/>')
            name = PI_PINS[i]
            if col == 0:
                teile.append(f'<text x="{x-70}" y="{y+22}" font-size="62" text-anchor="end" fill="#fff" font-family="{FONT}">{escape(name)} {i+1}</text>')
            else:
                teile.append(f'<text x="{x+70}" y="{y+22}" font-size="62" fill="#fff" font-family="{FONT}">{i+1} {escape(name)}</text>')
        teile.append(f'<text x="{w/2}" y="{h-60}" font-size="90" text-anchor="middle" fill="#fff" font-family="{FONT}">Raspberry Pi 4 – GPIO</text>')
    else:
        n = len(pins)
        breite = {"rfid": 1600, "disp": 1400, "lcd": 1300, "rtc": 1300, "tft": 1500}.get(key, 700)
        w, h = breite, max(400, n * 100 + 200)
        teile.append(f'<rect x="0" y="0" width="{w}" height="{h}" rx="40" fill="{farbe}"/>')
        pos = []
        for i, name in enumerate(pins):
            x, y = 100, 150 + i * 100
            pos.append((x, y))
            teile.append(f'<rect id="connector{i}pin" x="{x-25}" y="{y-25}" width="50" height="50" fill="#d4af37"/>')
            teile.append(f'<text x="{x+60}" y="{y+22}" font-size="62" fill="#fff" font-family="{FONT}">{escape(name)}</text>')
        teile.append(f'<text x="{w-40}" y="{h-50}" font-size="70" text-anchor="end" fill="#fff" font-family="{FONT}">{escape(label)}</text>')
    svg = (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="{w/1000}in" '
           f'height="{h/1000}in" viewBox="0 0 {w} {h}"><g id="breadboard">{"".join(teile)}</g></svg>')
    return svg, [(x / 1000, y / 1000) for x, y in pos], (w, h)


def sch_svg(key):
    """Schaltplan: Kasten, Pins als 0,3"-Linien (Pi rechts, alle anderen links), Endpunkt = terminal."""
    mid, titel, label, pins, farbe = TEILE[key]
    n = len(pins)
    rechts = key == "pi"
    box_w = 1300 if key == "pi" else (1100 if key in ("rfid", "lcd", "rtc", "tft") else 700)
    h = n * 100 + 200
    w = box_w + 300
    bx = 0 if rechts else 300
    teile = [f'<rect x="{bx}" y="50" width="{box_w}" height="{h-100}" fill="#fff" stroke="#000" stroke-width="10"/>',
             f'<text x="{bx + box_w/2}" y="40" font-size="70" text-anchor="middle" font-family="{FONT}">{escape(titel)}</text>']
    pos = []
    for i, name in enumerate(pins):
        y = 150 + i * 100
        if rechts:
            x0, x1 = box_w, w
            teile.append(f'<text x="{box_w-30}" y="{y+22}" font-size="60" text-anchor="end" font-family="{FONT}">{escape(name)}</text>')
        else:
            x0, x1 = 0, 300
            teile.append(f'<text x="{330}" y="{y+22}" font-size="60" font-family="{FONT}">{escape(name)}</text>')
        teile.append(f'<line id="connector{i}pin" x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="#555" stroke-width="10"/>')
        tx = x1 - 10 if rechts else x0
        teile.append(f'<rect id="connector{i}terminal" x="{tx}" y="{y-5}" width="10" height="10" fill="none"/>')
        pos.append(((x1 if rechts else x0), y))
    svg = (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="{w/1000}in" '
           f'height="{(h+50)/1000}in" viewBox="0 0 {w} {h+50}"><g id="schematic">{"".join(teile)}</g></svg>')
    return svg, [(x / 1000, y / 1000) for x, y in pos], (w, h + 50)


def pcb_svg(key):
    """Leiterplatten-Grafik eines Bauteils (Lötpads in 0,1-Zoll-Raster) für die eingebettete Fritzing-Teiledatei."""
    mid, titel, label, pins, farbe = TEILE[key]
    n = len(pins)
    if key == "pi":
        coords = [(100 + (i % 2) * 100, 100 + (i // 2) * 100) for i in range(n)]
        w, h = 300, 2100
    else:
        coords = [(100, 100 + i * 100) for i in range(n)]
        w, h = 200, n * 100 + 100
    pads = "".join(f'<circle id="connector{i}pad" cx="{x}" cy="{y}" r="30" fill="none" stroke="#F7BD13" stroke-width="20"/>'
                   for i, (x, y) in enumerate(coords))
    silk = f'<rect x="10" y="10" width="{w-20}" height="{h-20}" fill="none" stroke="#000" stroke-width="10"/>'
    svg = (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="{w/1000}in" '
           f'height="{h/1000}in" viewBox="0 0 {w} {h}"><g id="silkscreen">{silk}</g>'
           f'<g id="copper1"><g id="copper0">{pads}</g></g></svg>')
    return svg


def fzp(key):
    """Fritzing-Teilebeschreibung (``.fzp``, XML) eines Bauteils mit allen Anschlüssen und Verweisen auf die drei
    Ansichten.

    """
    mid, titel, label, pins, farbe = TEILE[key]
    fn = mid.lower()
    con = []
    for i, name in enumerate(pins):
        con.append(f'''  <connector id="connector{i}" name="{escape(name)}" type="male">
   <description>{escape(name)}</description>
   <views>
    <breadboardView><p layer="breadboard" svgId="connector{i}pin"/></breadboardView>
    <schematicView><p layer="schematic" svgId="connector{i}pin" terminalId="connector{i}terminal"/></schematicView>
    <pcbView><p layer="copper0" svgId="connector{i}pad"/><p layer="copper1" svgId="connector{i}pad"/></pcbView>
   </views>
  </connector>''')
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<module fritzingVersion="0.9.6" moduleId="{mid}_ModuleID">
 <version>1</version>
 <title>{escape(titel)}</title>
 <label>{escape(label)}</label>
 <date>2026-12-02</date>
 <author>tapGrid</author>
 <tags><tag>tapGrid</tag></tags>
 <properties><property name="family">tapGrid {escape(label)}</property></properties>
 <description>{escape(titel)}</description>
 <views>
  <iconView><layers image="breadboard/{fn}_breadboard.svg"><layer layerId="icon"/></layers></iconView>
  <breadboardView><layers image="breadboard/{fn}_breadboard.svg"><layer layerId="breadboard"/></layers></breadboardView>
  <schematicView><layers image="schematic/{fn}_schematic.svg"><layer layerId="schematic"/></layers></schematicView>
  <pcbView><layers image="pcb/{fn}_pcb.svg"><layer layerId="copper0"/><layer layerId="silkscreen"/><layer layerId="copper1"/></layers></pcbView>
 </views>
 <connectors>
{chr(10).join(con)}
 </connectors>
</module>
'''


# ------------------------------------------------------------------ .fz (Sketch)
def bauen():
    """Alle Bauteile, Instanzen und Leitungen erzeugen und ``tapgrid.fzz`` (ZIP mit Sketch und Teiledateien) schreiben.

    """
    bb, sch = {}, {}
    dateien = {}
    for key, (mid, *_r) in TEILE.items():
        fn = mid.lower()
        s, pos, _ = bb_svg(key)
        dateien[f"svg.breadboard.{fn}_breadboard.svg"] = s
        bb[key] = pos
        s2, pos2, _ = sch_svg(key)
        dateien[f"svg.schematic.{fn}_schematic.svg"] = s2
        sch[key] = pos2
        dateien[f"svg.pcb.{fn}_pcb.svg"] = pcb_svg(key)
        dateien[f"svg.icon.{fn}_breadboard.svg"] = s
        dateien[f"part.{fn}.fzp"] = fzp(key)

    idx = {name: 1000 + i for i, name in enumerate(INSTANZEN)}
    verbindungen = {name: {} for name in INSTANZEN}   # name -> pin -> [(wire_idx, layer)]
    drahte = []
    widx = 5000

    def pin_xy(name, pin, ansicht):
        """Lage eines Anschlusses in der Breadboard- (``bb``) oder Schaltplanansicht in Fritzing-Koordinaten."""
        key, _t, _p, bbp, schp, _pcb = INSTANZEN[name]
        if ansicht == "bb":
            px, py = bb[key][pin]
            return bbp[0] + px * DPI, bbp[1] + py * DPI
        px, py = sch[key][pin]
        return schp[0] + px * DPI, schp[1] + py * DPI

    for (a, ap), (b, bp), farbe, signal in NETZE:
        for ansicht, layer, flags, plyr, mils in (("bb", "breadboardWire", 64, "breadboard", "22.2222"),
                                                  ("sch", "schematicTrace", 128, "schematic", "9.7222")):
            x1, y1 = pin_xy(a, ap, ansicht)
            x2, y2 = pin_xy(b, bp, ansicht)
            col = farbe if ansicht == "bb" else "#404040"
            view = "breadboardView" if ansicht == "bb" else "schematicView"
            drahte.append(f'''  <instance moduleIdRef="WireModuleID" modelIndex="{widx}" path=":/resources/parts/core/wire.fzp">
   <title>Wire{widx}</title>
   <views>
    <{view} layer="{layer}">
     <geometry z="{'3.5' if ansicht == 'bb' else '5.5'}" x="{x1:.3f}" y="{y1:.3f}" x1="0" y1="0" x2="{x2-x1:.3f}" y2="{y2-y1:.3f}" wireFlags="{flags}"/>
     <wireExtras mils="{mils}" color="{col}" opacity="1" banded="0"/>
     <connectors>
      <connector connectorId="connector0" layer="{layer}"><geometry x="0" y="0"/><connects><connect connectorId="connector{ap}" modelIndex="{idx[a]}" layer="{plyr}"/></connects></connector>
      <connector connectorId="connector1" layer="{layer}"><geometry x="{x2-x1:.3f}" y="{y2-y1:.3f}"/><connects><connect connectorId="connector{bp}" modelIndex="{idx[b]}" layer="{plyr}"/></connects></connector>
     </connectors>
    </{view}>
   </views>
  </instance>''')
            verbindungen[a].setdefault((ap, plyr), []).append((widx, "connector0", layer))
            verbindungen[b].setdefault((bp, plyr), []).append((widx, "connector1", layer))
            widx += 1

    instanzen = []
    for name, (key, titel, eig, bbp, schp, pcbp) in INSTANZEN.items():
        mid = TEILE[key][0]
        fn = mid.lower()

        def conns(plyr):
            out = []
            for (pin, lyr), lst in sorted(verbindungen[name].items()):
                if lyr != plyr:
                    continue
                c = "".join(f'<connect connectorId="{cid}" modelIndex="{w}" layer="{wl}"/>' for w, cid, wl in lst)
                out.append(f'<connector connectorId="connector{pin}" layer="{plyr}"><geometry x="0" y="0"/><connects>{c}</connects></connector>')
            return "<connectors>" + "".join(out) + "</connectors>"

        instanzen.append(f'''  <instance moduleIdRef="{mid}_ModuleID" modelIndex="{idx[name]}" path="part.{fn}.fzp">
   <property name="Hinweis" value="{escape(eig)}"/>
   <title>{escape(titel)}</title>
   <views>
    <breadboardView layer="breadboard"><geometry z="2.5" x="{bbp[0]}" y="{bbp[1]}"/>{conns("breadboard")}</breadboardView>
    <schematicView layer="schematic"><geometry z="2.5" x="{schp[0]}" y="{schp[1]}"/>{conns("schematic")}</schematicView>
    <pcbView layer="copper0"><geometry z="1.5" x="{pcbp[0]}" y="{pcbp[1]}"/></pcbView>
   </views>
  </instance>''')

    fz = f'''<?xml version="1.0" encoding="UTF-8"?>
<module fritzingVersion="0.9.6">
 <title>tapGrid-Terminal</title>
 <views>
  <view name="breadboardView" backgroundColor="#ffffff" gridSize="0.1in" showGrid="1" alignToGrid="1" viewFromBelow="0"/>
  <view name="schematicView" backgroundColor="#ffffff" gridSize="0.1in" showGrid="1" alignToGrid="1" viewFromBelow="0"/>
  <view name="pcbView" backgroundColor="#333333" gridSize="0.05in" showGrid="1" alignToGrid="1" viewFromBelow="0"/>
 </views>
 <instances>
{chr(10).join(instanzen)}
{chr(10).join(drahte)}
 </instances>
 <programs/>
</module>
'''
    dateien["tapgrid.fz"] = fz
    with zipfile.ZipFile("tapgrid.fzz", "w", zipfile.ZIP_DEFLATED) as z:
        for n, inhalt in dateien.items():
            z.writestr(n, inhalt)
    return bb, sch


# ------------------------------------------------------------------ Übersichts-Schaltplan (SVG, druckbar)
def uebersicht(sprache="de", datei="schaltplan_uebersicht.svg"):
    """Gut lesbarer Schaltplan als SVG (unabhängig von Fritzing), Beschriftung aus i18n/texte.csv."""
    T = lambda k: i18n.t("plan." + k, sprache)   # noqa: E731
    W, H = 1160, 855
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
         f'font-family="DejaVu Sans, Arial" font-size="13">',
         '<rect width="100%" height="100%" fill="#fff"/>',
         f'<text x="20" y="32" font-size="20" font-weight="bold">{escape(T("titel"))}</text>',
         f'<text x="20" y="52" fill="#555">{escape(T("untertitel"))}</text>']
    # Pi-Leiste
    x0, y0 = 60, 90
    o.append(f'<rect x="{x0}" y="{y0}" width="300" height="{20*26+30}" fill="#f2f8f3" stroke="#1b7f3a" stroke-width="2" rx="6"/>')
    o.append(f'<text x="{x0+150}" y="{y0+20}" text-anchor="middle" font-weight="bold">{escape(T("leiste"))}</text>')
    benutzt = {}
    for (a, ap), (b, bp), farbe, sig in NETZE:
        for n, p in ((a, ap), (b, bp)):
            if n == "Pi1":
                benutzt[p] = farbe
    pinpos = {}
    for i in range(40):
        col, row = i % 2, i // 2
        cx = x0 + 135 + col * 30
        cy = y0 + 40 + row * 26
        pinpos[i] = (cx, cy)
        f = benutzt.get(i, "#ccc")
        o.append(f'<circle cx="{cx}" cy="{cy}" r="8" fill="{f}" stroke="#333"/>')
        o.append(f'<text x="{cx}" y="{cy+4}" font-size="8" text-anchor="middle" fill="#fff">{i+1}</text>')
        name = PI_PINS[i]
        if col == 0:
            o.append(f'<text x="{cx-14}" y="{cy+4}" text-anchor="end" font-size="11" fill="{"#000" if i in benutzt else "#999"}">{escape(name)}</text>')
        else:
            o.append(f'<text x="{cx+14}" y="{cy+4}" font-size="11" fill="{"#000" if i in benutzt else "#999"}">{escape(name)}</text>')
    # Tabelle rechts
    tx, ty = 470, 90
    o.append(f'<text x="{tx}" y="{ty}" font-size="15" font-weight="bold">{escape(T("verdrahtung"))}</text>')
    zeilen = [
        ("RC522 3.3V", "Pin 17 (3,3 V)", "#ff7f00"), ("RC522 GND", "Pin 20 (GND)", "#000"),
        ("RC522 SDA (CS)", "Pin 24 (GPIO8 CE0)", "#16a085"), ("RC522 SCK", "Pin 23 (GPIO11 SCLK)", "#f1c40f"),
        ("RC522 MOSI", "Pin 19 (GPIO10 MOSI)", "#2c7be5"), ("RC522 MISO", "Pin 21 (GPIO9 MISO)", "#8e44ad"),
        ("RC522 RST", "Pin 22 (GPIO25)", "#7f8c8d"), ("RC522 IRQ", T("irq"), "#ccc"),
        ("Display 5V / GND", T("display"), "#e00000"),
        (T("led_gruen"), T("led_gruen_x"), "#27ae60"),
        (T("led_rot"), T("led_rot_x"), "#c0392b"),
        (T("summer"), T("summer_x"), "#d35400"),
        ("", T("summer_x2"), "#555"),
        (T("lcd"), T("lcd_x"), "#1abc9c"),
        (T("rtc"), T("rtc_x"), "#6b2fa3"),
        (T("tft"), T("tft_x"), "#0e4d64"),
        ("", T("tft_x2"), "#0e4d64"),
        ("", T("tft_x3"), "#e67e22"),
    ]
    zeilen = [(a, b.replace("Pin ", T("pin") + " ") if sprache != "de" else b, f) for a, b, f in zeilen]
    for i, (a, b, f) in enumerate(zeilen):
        yy = ty + 26 + i * 24
        o.append(f'<rect x="{tx}" y="{yy-11}" width="14" height="14" fill="{f}"/>')
        o.append(f'<text x="{tx+22}" y="{yy}" font-weight="bold">{escape(a)}</text>')
        o.append(f'<text x="{tx+160}" y="{yy}">{escape(b)}</text>')
    # Kleinschaltungen
    sx, sy = 470, 565
    o.append(f'<text x="{sx}" y="{sy}" font-size="15" font-weight="bold">{escape(T("led_treiber"))}</text>')
    o.append(f'<g stroke="#000" stroke-width="2" fill="none">'
             f'<line x1="{sx}" y1="{sy+30}" x2="{sx+40}" y2="{sy+30}"/><rect x="{sx+40}" y="{sy+22}" width="50" height="16"/>'
             f'<line x1="{sx+90}" y1="{sy+30}" x2="{sx+130}" y2="{sy+30}"/>'
             f'<path d="M{sx+130},{sy+18} L{sx+130},{sy+42} L{sx+150},{sy+30} Z" fill="#c0392b"/>'
             f'<line x1="{sx+150}" y1="{sy+18}" x2="{sx+150}" y2="{sy+42}"/><line x1="{sx+150}" y1="{sy+30}" x2="{sx+190}" y2="{sy+30}"/>'
             f'<line x1="{sx+190}" y1="{sy+22}" x2="{sx+190}" y2="{sy+38}"/></g>')
    o.append(f'<text x="{sx}" y="{sy+22}" font-size="11">GPIO</text><text x="{sx+45}" y="{sy+56}" font-size="11">330 Ω</text>'
             f'<text x="{sx+198}" y="{sy+34}" font-size="11">GND</text>')
    bx, by = 760, 565
    o.append(f'<text x="{bx}" y="{by}" font-size="15" font-weight="bold">{escape(T("summer_treiber"))}</text>')
    o.append(f'<g stroke="#000" stroke-width="2" fill="none">'
             f'<line x1="{bx}" y1="{by+80}" x2="{bx+30}" y2="{by+80}"/><rect x="{bx+30}" y="{by+72}" width="44" height="16"/>'
             f'<line x1="{bx+74}" y1="{by+80}" x2="{bx+110}" y2="{by+80}"/><line x1="{bx+110}" y1="{by+62}" x2="{bx+110}" y2="{by+98}"/>'
             f'<line x1="{bx+110}" y1="{by+72}" x2="{bx+135}" y2="{by+55}"/><line x1="{bx+110}" y1="{by+88}" x2="{bx+135}" y2="{by+105}"/>'
             f'<path d="M{bx+128},{by+96} L{bx+135},{by+105} L{bx+124},{by+104}" />'
             f'<line x1="{bx+135}" y1="{by+55}" x2="{bx+135}" y2="{by+45}"/><rect x="{bx+120}" y="{by+20}" width="30" height="25"/>'
             f'<line x1="{bx+135}" y1="{by+20}" x2="{bx+135}" y2="{by+8}"/><line x1="{bx+135}" y1="{by+105}" x2="{bx+135}" y2="{by+125}"/>'
             f'<line x1="{bx+125}" y1="{by+125}" x2="{bx+145}" y2="{by+125}"/></g>')
    o.append(f'<text x="{bx}" y="{by+72}" font-size="11">GPIO18</text><text x="{bx+32}" y="{by+104}" font-size="11">1 kΩ</text>'
             f'<text x="{bx+156}" y="{by+38}" font-size="11">{escape(T("summer_aktiv"))}</text><text x="{bx+142}" y="{by+12}" font-size="11">+5 V</text>'
             f'<text x="{bx+142}" y="{by+85}" font-size="11">BC547</text><text x="{bx+152}" y="{by+129}" font-size="11">GND</text>')
    for i, hinweis in enumerate(T(f"h{n}") for n in range(1, 6)):
        o.append(f'<text x="60" y="{745 + i * 19}" fill="#555" font-size="12.5">• {escape(hinweis)}</text>')
    o.append('</svg>')
    with open(datei, "w", encoding="utf-8") as f:
        f.write("\n".join(o))
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-o", datei.replace(".svg", ".png"), datei], check=True)


if __name__ == "__main__":
    bauen()
    for code in i18n.sprachen():
        uebersicht(code, "schaltplan_uebersicht.svg" if code == i18n.QUELLE else f"schaltplan_uebersicht_{code}.svg")
    print("tapgrid.fzz und schaltplan_uebersicht*.svg erzeugt")
