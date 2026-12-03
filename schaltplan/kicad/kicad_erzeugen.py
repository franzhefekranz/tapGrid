#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""KiCad-Schaltpläne für tapGrid erzeugen (KiCad 8/9, eigenes Symbol-Library „tapgrid“).

  tapgrid_pi        Raspberry Pi: RC522, LEDs, Summer, optional LCD 1602 und DS3231 (Server)
  tapgrid_esp32     ESP32 DevKit: RC522, LCD 1602 über Pegelwandler, LEDs, Summer
  tapgrid_esp32c3   ESP32-C3 Super Mini: wie ESP32

Verbindungen laufen über Netzlabels (gleicher Name = verbunden). Die Pinbelegung ist dieselbe wie in
der Einrichtungsanleitung (Kapitel 3 und 12) und in config.ini bzw. config.h.

  python3 schaltplan/kicad/kicad_erzeugen.py
  kicad-cli sch erc schaltplan/kicad/tapgrid_pi.kicad_sch
"""
import json
import uuid
from pathlib import Path

HIER = Path(__file__).resolve().parent
LIB = "tapgrid"
NS = uuid.UUID("6f1c2a52-7d0e-4b1e-9b8a-74a9c0e1d001")
G = 2.54
FONT = '(effects (font (size 1.27 1.27)))'
FONT_HIDE = '(effects (font (size 1.27 1.27)) hide)'


def uid(*teile):
    return str(uuid.uuid5(NS, "/".join(map(str, teile))))


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def f(x):
    return f"{x:.2f}".rstrip("0").rstrip(".") if abs(x) > 1e-9 else "0"


# ------------------------------------------------------------------ Symbole
class Symbol:
    """Bibliothekssymbol: Grafik und Pins (y nach oben, wie in KiCad-Bibliotheken)."""

    def __init__(self, name, ref, grafik, pins, namen_zeigen=True, nummern_zeigen=True, beschreibung=""):
        self.name, self.ref, self.grafik, self.pins = name, ref, grafik, pins   # pins: (nr, name, x, y, winkel, laenge)
        self.namen_zeigen, self.nummern_zeigen, self.beschreibung = namen_zeigen, nummern_zeigen, beschreibung

    def sexpr(self, mit_lib=True):
        n = f"{LIB}:{self.name}" if mit_lib else self.name
        o = [f"(symbol {q(n)}"]
        if not self.nummern_zeigen:
            o.append("(pin_numbers hide)")
        o.append("(pin_names (offset 1.016)" + ("" if self.namen_zeigen else " hide") + ")")
        o.append("(exclude_from_sim no) (in_bom yes) (on_board yes)")
        o.append(f'(property "Reference" {q(self.ref)} (at 0 0 0) {FONT})')
        o.append(f'(property "Value" {q(self.name)} (at 0 0 0) {FONT})')
        o.append(f'(property "Footprint" "" (at 0 0 0) {FONT_HIDE})')
        o.append(f'(property "Datasheet" "" (at 0 0 0) {FONT_HIDE})')
        o.append(f'(property "Description" {q(self.beschreibung)} (at 0 0 0) {FONT_HIDE})')
        o.append(f'(symbol {q(self.name + "_0_1")} {" ".join(self.grafik)})')
        pins = []
        for nr, name, x, y, w, l in self.pins:
            pins.append(f'(pin passive line (at {f(x)} {f(y)} {w}) (length {f(l)}) '
                        f'(name {q(name)} {FONT}) (number {q(nr)} {FONT}))')
        o.append(f'(symbol {q(self.name + "_1_1")} {" ".join(pins)})')
        o.append(")")
        return " ".join(o)


def rechteck(x1, y1, x2, y2, fuellung="background"):
    return (f"(rectangle (start {f(x1)} {f(y1)}) (end {f(x2)} {f(y2)}) "
            f"(stroke (width 0.254) (type default)) (fill (type {fuellung})))")


def linie(*pts, breite=0.254, fuellung="none"):
    p = " ".join(f"(xy {f(x)} {f(y)})" for x, y in pts)
    return f"(polyline (pts {p}) (stroke (width {breite}) (type default)) (fill (type {fuellung})))"


def kreis(x, y, r):
    return f"(circle (center {f(x)} {f(y)}) (radius {f(r)}) (stroke (width 0.254) (type default)) (fill (type none)))"


def modul(name, ref, links, rechts=(), breite=20.32, beschreibung=""):
    """Kasten mit Pins links (Winkel 0) und rechts (Winkel 180); Pins im 2,54-mm-Raster."""
    n = max(len(links), len(rechts), 1)
    oben = (n - 1) * G / 2
    hb = breite / 2
    pins = []
    for i, (nr, nm) in enumerate(links):
        pins.append((nr, nm, -hb - G, oben - i * G, 0, G))
    for i, (nr, nm) in enumerate(rechts):
        pins.append((nr, nm, hb + G, oben - i * G, 180, G))
    return Symbol(name, ref, [rechteck(-hb, oben + G, hb, -oben - G)], pins, beschreibung=beschreibung)


PI_PINS = ["3V3", "5V", "GPIO2/SDA", "5V", "GPIO3/SCL", "GND", "GPIO4", "GPIO14/TXD", "GND", "GPIO15/RXD",
           "GPIO17", "GPIO18", "GPIO27", "GND", "GPIO22", "GPIO23", "3V3", "GPIO24", "GPIO10/MOSI", "GND",
           "GPIO9/MISO", "GPIO25", "GPIO11/SCLK", "GPIO8/CE0", "GND", "GPIO7/CE1", "ID_SD", "ID_SC", "GPIO5",
           "GND", "GPIO6", "GPIO12", "GPIO13", "GND", "GPIO19", "GPIO16", "GPIO26", "GPIO20", "GND", "GPIO21"]


def symbole():
    s = {}
    s["RaspberryPi_GPIO"] = modul("RaspberryPi_GPIO", "J",
                                  [(str(i), PI_PINS[i - 1]) for i in range(1, 41, 2)],
                                  [(str(i), PI_PINS[i - 1]) for i in range(2, 41, 2)], breite=30.48,
                                  beschreibung="Raspberry Pi 4/5, 40-polige Stiftleiste (physische Pin-Nummern)")
    s["RC522"] = modul("RC522", "U", [("1", "SDA"), ("2", "SCK"), ("3", "MOSI"), ("4", "MISO"), ("5", "IRQ"),
                                      ("6", "GND"), ("7", "RST"), ("8", "3.3V")],
                       beschreibung="RFID-Modul MFRC522, 13,56 MHz, nur 3,3 V")
    s["LCD1602_I2C"] = modul("LCD1602_I2C", "U", [("1", "GND"), ("2", "VCC"), ("3", "SDA"), ("4", "SCL")],
                             beschreibung="LCD 1602 mit I2C-Adapter PCF8574, Adresse 0x27 oder 0x3F")
    s["DS3231"] = modul("DS3231", "U", [("1", "VCC"), ("2", "GND"), ("3", "SDA"), ("4", "SCL")],
                        beschreibung="RTC-Modul DS3231 (z. B. ZS-042), Adresse 0x68")
    s["Pegelwandler_I2C"] = modul("Pegelwandler_I2C", "U", [("1", "LV"), ("2", "LV1"), ("3", "LV2"), ("4", "GND")],
                                  [("5", "HV"), ("6", "HV1"), ("7", "HV2"), ("8", "GND")], breite=15.24,
                                  beschreibung="bidirektionaler Pegelwandler 3,3/5 V (BSS138), 2 Kanäle")
    s["ESP32_DevKit"] = modul("ESP32_DevKit", "U",
                              [("3V3", "3V3"), ("GND", "GND"), ("VIN", "VIN (5V)"), ("27", "GPIO27"),
                               ("25", "GPIO25"), ("26", "GPIO26"), ("33", "GPIO33")],
                              [("5", "GPIO5"), ("18", "GPIO18"), ("19", "GPIO19"), ("23", "GPIO23"),
                               ("21", "GPIO21"), ("22", "GPIO22"), ("GND2", "GND")], breite=22.86,
                              beschreibung="ESP32 DevKit (ESP32-WROOM-32), nur die benutzten Pins")
    s["ESP32C3_SuperMini"] = modul("ESP32C3_SuperMini", "U",
                                   [("5V", "5V"), ("GND", "GND"), ("3V3", "3V3"), ("4", "GPIO4"), ("3", "GPIO3"),
                                    ("2", "GPIO2"), ("1", "GPIO1"), ("0", "GPIO0")],
                                   [("5", "GPIO5"), ("6", "GPIO6"), ("7", "GPIO7"), ("8", "GPIO8"), ("9", "GPIO9"),
                                    ("10", "GPIO10"), ("20", "GPIO20"), ("21", "GPIO21")], breite=22.86,
                                   beschreibung="ESP32-C3 Super Mini (Pinreihenfolge wie auf dem Board)")
    s["R"] = Symbol("R", "R", [rechteck(-1.016, -2.54, 1.016, 2.54, "none")],
                    [("1", "~", 0, 3.81, 270, 1.27), ("2", "~", 0, -3.81, 90, 1.27)], False, False, "Widerstand")
    s["LED"] = Symbol("LED", "D", [linie((-1.27, 1.27), (1.27, 1.27), (0, -1.27), (-1.27, 1.27), fuellung="none"),
                                   linie((-1.27, -1.27), (1.27, -1.27)),
                                   linie((1.778, 0.254), (3.048, 1.524)), linie((1.778, -0.762), (3.048, 0.508))],
                      [("1", "A", 0, 3.81, 270, 2.54), ("2", "K", 0, -3.81, 90, 2.54)], False, True,
                      "Leuchtdiode, Anode oben")
    s["D"] = Symbol("D", "D", [linie((-1.27, -1.27), (1.27, -1.27), (0, 1.27), (-1.27, -1.27)),
                               linie((-1.27, 1.27), (1.27, 1.27))],
                    [("1", "K", 0, 3.81, 270, 2.54), ("2", "A", 0, -3.81, 90, 2.54)], False, True,
                    "Diode, Kathode oben")
    s["NPN"] = Symbol("NPN", "Q", [kreis(1.27, 0, 3.302), linie((0, 1.905), (0, -1.905), breite=0.508),
                                   linie((-2.54, 0), (0, 0)), linie((0, 0.635), (2.54, 2.54)),
                                   linie((0, -0.635), (2.54, -2.54)),
                                   linie((1.524, -2.286), (2.54, -2.54), (2.032, -1.524), (1.524, -2.286), fuellung="outline")],
                      [("1", "B", -5.08, 0, 0, 2.54), ("2", "C", 2.54, 5.08, 270, 2.54),
                       ("3", "E", 2.54, -5.08, 90, 2.54)], True, True, "NPN-Transistor (BC547, S8050)")
    s["Summer"] = Symbol("Summer", "BZ", [kreis(0, 0, 2.54), linie((-0.762, 0.762), (0.762, 0.762)),
                                          linie((0, 1.524), (0, 0))],
                         [("1", "+", 0, 5.08, 270, 2.54), ("2", "-", 0, -5.08, 90, 2.54)], False, True,
                         "Summer 5 V (aktiv)")
    return s


# ------------------------------------------------------------------ Schaltplan
class Plan:
    def __init__(self, name, titel, symbole_):
        self.name, self.titel, self.sym = name, titel, symbole_
        self.root = uid(name, "root")
        self.teile, self.benutzt, self.zaehler = [], set(), {}

    def _pin_pos(self, sym, x, y, nr):
        for p in sym.pins:
            if p[0] == nr:
                return x + p[2], y - p[3], p[4]
        raise KeyError(f"{sym.name}: Pin {nr}")

    def setzen(self, symname, x, y, wert=None, ref=None):
        sym = self.sym[symname]
        self.benutzt.add(symname)
        if ref is None:
            self.zaehler[sym.ref] = self.zaehler.get(sym.ref, 0) + 1
            ref = f"{sym.ref}{self.zaehler[sym.ref]}"
        ys = [p[3] for p in sym.pins] or [0]
        oben, unten = y - max(ys) - 2.54, y - min(ys) + 2.54
        if len(sym.pins) > 3:     # Module: Beschriftung über dem Kasten
            rpos, vpos = f"(at {f(x)} {f(oben - 2.54)} 0)", f"(at {f(x)} {f(oben)} 0)"
        else:
            rpos, vpos = f"(at {f(x + 3.81)} {f(y - 1.27)} 0)", f"(at {f(x + 3.81)} {f(y + 1.27)} 0)"
        just = "" if len(sym.pins) > 3 else " (justify left)"
        pins = " ".join(f'(pin {q(p[0])} (uuid {uid(self.name, ref, "pin", p[0])}))' for p in sym.pins)
        self.teile.append(
            f'(symbol (lib_id {q(LIB + ":" + symname)}) (at {f(x)} {f(y)} 0) (unit 1) '
            f'(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid {uid(self.name, ref)}) '
            f'(property "Reference" {q(ref)} {rpos} (effects (font (size 1.27 1.27)){just})) '
            f'(property "Value" {q(wert or symname)} {vpos} (effects (font (size 1.27 1.27)){just})) '
            f'(property "Footprint" "" (at {f(x)} {f(y)} 0) {FONT_HIDE}) '
            f'(property "Datasheet" "" (at {f(x)} {f(y)} 0) {FONT_HIDE}) '
            f'{pins} (instances (project {q(self.name)} (path "/{self.root}" (reference {q(ref)}) (unit 1)))))')
        return (sym, x, y, ref)

    def draht(self, a, b):
        self.teile.append(f'(wire (pts (xy {f(a[0])} {f(a[1])}) (xy {f(b[0])} {f(b[1])})) '
                          f'(stroke (width 0) (type default)) (uuid {uid(self.name, "w", a, b)}))')

    def pin(self, teil, nr):
        sym, x, y, _ = teil
        return self._pin_pos(sym, x, y, nr)

    def label(self, teil, nr, netz, stub=2.54):
        """Kurzer Draht vom Pin nach außen, am Ende das Netzlabel."""
        px, py, w = self.pin(teil, nr)
        dx, dy, lw = {0: (-stub, 0, 180), 180: (stub, 0, 0), 90: (0, stub, 270), 270: (0, -stub, 90)}[w]
        ex, ey = px + dx, py + dy
        self.draht((px, py), (ex, ey))
        just = {0: "left bottom", 180: "right bottom", 90: "left bottom", 270: "right bottom"}[lw]
        self.teile.append(f'(label {q(netz)} (at {f(ex)} {f(ey)} {lw}) (fields_autoplaced yes) '
                          f'(effects (font (size 1.27 1.27)) (justify {just})) (uuid {uid(self.name, "l", teil[3], nr)}))')

    def frei(self, teil, nr):
        px, py, _ = self.pin(teil, nr)
        self.teile.append(f'(no_connect (at {f(px)} {f(py)}) (uuid {uid(self.name, "nc", teil[3], nr)}))')

    def verbinden(self, a, na, b, nb):
        pa, pb = self.pin(a, na), self.pin(b, nb)
        self.draht(pa[:2], pb[:2])

    def text(self, t, x, y, groesse=1.5):
        self.teile.append(f'(text {q(t)} (exclude_from_sim no) (at {f(x)} {f(y)} 0) '
                          f'(effects (font (size {groesse} {groesse})) (justify left top)) (uuid {uid(self.name, "t", t[:40], x, y)}))')

    def speichern(self, kommentare=()):
        lib = " ".join(self.sym[n].sexpr() for n in sorted(self.benutzt))
        kom = " ".join(f"(comment {i + 1} {q(c)})" for i, c in enumerate(kommentare))
        inhalt = (f'(kicad_sch (version 20231120) (generator "tapgrid") (generator_version "8.0") '
                  f'(uuid {self.root}) (paper "A3") '
                  f'(title_block (title {q(self.titel)}) (company "Taxis Instruments") (rev "1") {kom}) '
                  f'(lib_symbols {lib}) ' + " ".join(self.teile) +
                  ' (sheet_instances (path "/" (page "1"))))\n')
        (HIER / f"{self.name}.kicad_sch").write_text(_formatieren(inhalt), encoding="utf-8")
        pro = {"meta": {"filename": f"{self.name}.kicad_pro", "version": 1},
               "sheets": [[self.root, "Root"]], "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []}}
        (HIER / f"{self.name}.kicad_pro").write_text(json.dumps(pro, indent=2) + "\n", encoding="utf-8")


def _formatieren(s):
    """S-Ausdruck einrücken (eine Klammerebene je Zeile ab Tiefe 1), damit Diffs lesbar bleiben."""
    out, tiefe, i, in_str = [], 0, 0, False
    zeile = []
    while i < len(s):
        c = s[i]
        if in_str:
            zeile.append(c)
            if c == "\\":
                zeile.append(s[i + 1])
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            zeile.append(c)
        elif c == "(" and tiefe <= 2 and zeile and "".join(zeile).strip():
            out.append("".join(zeile).rstrip())
            zeile = ["\t" * tiefe, c]
            tiefe += 1
        elif c == "(":
            zeile.append(c)
            tiefe += 1
        elif c == ")":
            zeile.append(c)
            tiefe -= 1
        else:
            zeile.append(c)
        i += 1
    out.append("".join(zeile).rstrip())
    return "\n".join(x for x in out if x.strip()) + "\n"


# ------------------------------------------------------------------ Gemeinsame Bausteine
def leds_und_summer(p, x0, y0, netze):
    """LED grün/rot mit 330 Ω, Summer über NPN; netze: (LED_GN, LED_RT, SUMMER)."""
    for i, (netz, farbe) in enumerate(((netze[0], "grün"), (netze[1], "rot"))):
        x = x0 + i * 15.24
        r = p.setzen("R", x, y0, "330 Ω")
        d = p.setzen("LED", x, y0 + 10.16, f"LED {farbe}")
        p.label(r, "1", netz)
        p.verbinden(r, "2", d, "1")
        p.label(d, "2", "GND")
    xs = x0 + 38.1
    r = p.setzen("R", xs, y0, "1 kΩ")
    q_ = p.setzen("NPN", xs + 7.62, y0 + 15.24, "BC547 / S8050")
    bz = p.setzen("Summer", xs + 10.16, y0 - 2.54, "Summer 5 V")
    d = p.setzen("D", xs + 20.32, y0 - 2.54, "1N4148 (nur magnet. Summer)")
    p.label(r, "1", netze[2])
    p.label(r, "2", "Q_BASIS")
    p.label(q_, "1", "Q_BASIS")
    p.label(q_, "3", "GND")
    p.label(q_, "2", "SUMMER_K")
    p.label(bz, "1", "+5V")
    p.label(bz, "2", "SUMMER_K")
    p.label(d, "1", "+5V")
    p.label(d, "2", "SUMMER_K")


def rc522(p, x, y, netze, ref=None):
    """netze: dict Pinname -> Netz (IRQ bleibt frei)."""
    u = p.setzen("RC522", x, y, "RC522 RFID", ref)
    nr = {"SDA": "1", "SCK": "2", "MOSI": "3", "MISO": "4", "IRQ": "5", "GND": "6", "RST": "7", "3.3V": "8"}
    for name, n in nr.items():
        if name == "IRQ":
            p.frei(u, n)
        else:
            p.label(u, n, netze[name])
    return u


# ------------------------------------------------------------------ Pläne
def plan_pi(sym):
    p = Plan("tapgrid_pi", "tapGrid – Raspberry Pi Terminal / Server", sym)
    j = p.setzen("RaspberryPi_GPIO", 101.6, 101.6, "Raspberry Pi GPIO", "J1")
    belegt = {"1": "+3V3", "17": "+3V3", "2": "+5V", "4": "+5V", "3": "I2C_SDA", "5": "I2C_SCL",
              "12": "SUMMER", "16": "LED_GN", "18": "LED_RT", "19": "SPI_MOSI", "21": "SPI_MISO",
              "22": "RC522_RST", "23": "SPI_SCK", "24": "SPI_CE0"}
    for i, name in enumerate(PI_PINS, start=1):
        if str(i) in belegt:
            p.label(j, str(i), belegt[str(i)])
        elif name == "GND":
            p.label(j, str(i), "GND")
        else:
            p.frei(j, str(i))
    rc522(p, 205.74, 71.12, {"SDA": "SPI_CE0", "SCK": "SPI_SCK", "MOSI": "SPI_MOSI", "MISO": "SPI_MISO",
                            "GND": "GND", "RST": "RC522_RST", "3.3V": "+3V3"})
    lcd = p.setzen("LCD1602_I2C", 205.74, 114.3, "LCD 1602 + I2C (optional)")
    for n, netz in (("1", "GND"), ("2", "+5V"), ("3", "I2C_SDA"), ("4", "I2C_SCL")):
        p.label(lcd, n, netz)
    rtc = p.setzen("DS3231", 205.74, 144.78, "DS3231 RTC (nur Server)")
    for n, netz in (("1", "+3V3"), ("2", "GND"), ("3", "I2C_SDA"), ("4", "I2C_SCL")):
        p.label(rtc, n, netz)
    leds_und_summer(p, 266.7, 76.2, ("LED_GN", "LED_RT", "SUMMER"))
    p.text("Pin-Nummern am Raspberry Pi = physische Nummern der 40-poligen Leiste.\n"
           "RC522 nur an 3,3 V. LCD: Pull-ups des I2C-Adapters ziehen auf 5 V –\n"
           "entfernen oder Pegelwandler einsetzen. Die DS3231 nur am Server.\n"
           "BC547 (flache Seite vorn): C-B-E, S8050: E-B-C. Diode nur bei magnetischem Summer.\n"
           "config.ini: rst_gpio=25, summer_gpio=18, led_gruen_gpio=23, led_rot_gpio=24, SPI 0.0",
           266.7, 132.08)
    p.speichern(["Einrichtungsanleitung Kapitel 3", "github.com/franzhefekranz/tapGrid"])


def plan_esp(sym, c3=False):
    name = "tapgrid_esp32c3" if c3 else "tapgrid_esp32"
    p = Plan(name, "tapGrid – Terminal mit " + ("ESP32-C3 Super Mini" if c3 else "ESP32 DevKit"), sym)
    if c3:
        u = p.setzen("ESP32C3_SuperMini", 101.6, 101.6, "ESP32-C3 Super Mini", "U1")
        belegt = {"5V": "+5V", "GND": "GND", "3V3": "+3V3", "4": "SPI_SCK", "5": "SPI_MISO", "6": "SPI_MOSI",
                  "7": "SPI_SS", "10": "RC522_RST", "8": "SDA_3V3", "9": "SCL_3V3", "0": "LED_GN",
                  "1": "LED_RT", "3": "SUMMER"}
        frei = ["2", "20", "21"]
        hinweis = ("ESP32-C3 Super Mini: in config.h BOARD_C3_SUPERMINI aktivieren.\n"
                   "GPIO2 (Boot-Pin) und GPIO20/21 frei lassen (Pin 21 stört das WLAN).\n"
                   "GPIO8/9 sind Boot-Pins: die I2C-Pull-ups halten sie beim Start auf high.")
    else:
        u = p.setzen("ESP32_DevKit", 101.6, 101.6, "ESP32 DevKit", "U1")
        belegt = {"3V3": "+3V3", "GND": "GND", "GND2": "GND", "VIN": "+5V", "5": "SPI_SS", "18": "SPI_SCK",
                  "19": "SPI_MISO", "23": "SPI_MOSI", "27": "RC522_RST", "21": "SDA_3V3", "22": "SCL_3V3",
                  "25": "LED_GN", "26": "LED_RT", "33": "SUMMER"}
        frei = []
        hinweis = ("ESP32 DevKit: Pinlage unterscheidet sich zwischen 30- und 38-Pin-Boards,\n"
                   "die GPIO-Nummern stehen auf der Platine.")
    for nr, netz in belegt.items():
        p.label(u, nr, netz)
    for nr in frei:
        p.frei(u, nr)
    rc522(p, 190.5, 71.12, {"SDA": "SPI_SS", "SCK": "SPI_SCK", "MOSI": "SPI_MOSI", "MISO": "SPI_MISO",
                           "GND": "GND", "RST": "RC522_RST", "3.3V": "+3V3"})
    pw = p.setzen("Pegelwandler_I2C", 190.5, 116.84, "Pegelwandler 3,3/5 V")
    for n, netz in (("1", "+3V3"), ("2", "SDA_3V3"), ("3", "SCL_3V3"), ("4", "GND"),
                    ("5", "+5V"), ("6", "SDA_5V"), ("7", "SCL_5V"), ("8", "GND")):
        p.label(pw, n, netz)
    lcd = p.setzen("LCD1602_I2C", 190.5, 147.32, "LCD 1602 + I2C")
    for n, netz in (("1", "GND"), ("2", "+5V"), ("3", "SDA_5V"), ("4", "SCL_5V")):
        p.label(lcd, n, netz)
    leds_und_summer(p, 266.7, 76.2, ("LED_GN", "LED_RT", "SUMMER"))
    p.text(hinweis + "\nRC522 an 3,3 V, LCD an 5 V (vom USB-Anschluss).\n"
           "Statt Pegelwandler: Pull-ups auf dem LCD-Adapter entfernen und SDA_3V3/SCL_3V3 direkt anschließen.\n"
           "BC547 (flache Seite vorn): C-B-E, S8050: E-B-C. Diode nur bei magnetischem Summer.",
           266.7, 132.08)
    p.speichern(["Einrichtungsanleitung Kapitel 12" + (".7" if c3 else ""), "github.com/franzhefekranz/tapGrid"])


def bibliothek(sym):
    inhalt = ('(kicad_symbol_lib (version 20231120) (generator "tapgrid") (generator_version "8.0") '
              + " ".join(s.sexpr(mit_lib=False) for s in sym.values()) + ")\n")
    (HIER / f"{LIB}.kicad_sym").write_text(_formatieren(inhalt), encoding="utf-8")
    (HIER / "sym-lib-table").write_text(
        '(sym_lib_table\n  (version 7)\n  (lib (name "tapgrid")(type "KiCad")(uri "${KIPRJMOD}/tapgrid.kicad_sym")'
        '(options "")(descr "tapGrid-Bauteile"))\n)\n', encoding="utf-8")


if __name__ == "__main__":
    s = symbole()
    bibliothek(s)
    plan_pi(s)
    plan_esp(s)
    plan_esp(s, c3=True)
    for d in sorted(HIER.glob("*.kicad_*")):
        print(d.relative_to(HIER.parent.parent), d.stat().st_size, "Bytes")
