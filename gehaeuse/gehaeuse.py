#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Parametrisches Lasercut-Gehäuse für das tapGrid-Terminal.

Wandgehäuse aus 2 mm Sperrholz mit Fingerzinken (Presspassung, ohne Schrauben):
  * Front:  Fenster für Waveshare 4.3" DSI LCD, RFID-Zone mit graviertem Kartensymbol, 2 LED-Löcher
  * Rückwand: 2 Schlüssellöcher zur Wandmontage, Langlöcher für Pi-Abstandsbolzen (M2,5), Kabeldurchlass
  * Deckel/Boden: Lüftungslochfelder (viele kleine Löcher, Kamineffekt unten -> oben)
  * Displayrahmen + RFID-Rahmen: werden innen hinter die Front geleimt und zentrieren Display bzw. RC522

Varianten:
  dsi  (Standard) – 4,3"-Touch-Display, außen 128 × 150 × 50 mm
  lcd             – LCD 1602 (I²C) für Client-Terminals, außen 110 × 135 × 44 mm; Pi auf der Rückwand
  esp32, c3       – wie lcd mit ESP32 DevKit bzw. ESP32-C3 Super Mini statt Pi (flacher)
  tft, esp32_tft, c3_tft – dieselben mit Farbdisplay ST7789 1,69" (Platine 31,38 × 48,56 mm) statt LCD,
                    15 mm höher; das Glas sitzt in einem Rahmen direkt hinter der Front

Aufruf:
  python3 gehaeuse.py                       # ohne Kerf-Kompensation (Kompensation in der Lasersoftware)
  python3 gehaeuse.py --variante lcd        # LCD-1602-Variante
  python3 gehaeuse.py --offset 0.075        # Konturen je Seite um 0,075 mm versetzt (= 0,15 mm gesamt)
Ausgabe: SVG in mm; rot = schneiden, blau = gravieren; Logo in seinen Originalfarben
(grau = gravieren mit wenig Leistung, schwarz = gravieren mit voller Leistung)
(heller Teil des Herstellerlogos).
"""
import argparse
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from zeit import i18n   # noqa: E402

# ------------------------------------------------------------------ Parameter (mm)
T = 2.0                    # Materialstärke (Option --material; Innenmaße bleiben gleich)
INNEN_TIEFE = 46.0         # Platz für Stapel Display + Pi (+ NVMe-Platine) von Front-Innenseite bis Rückwand
B_AUSSEN = 128.0           # Außenbreite
H_AUSSEN = 150.0           # Außenhöhe
ZINKE = 10.0               # angestrebte Zinkenbreite

DISP_W, DISP_H = 106.1, 67.8      # Displaymodul (Glas) – bitte am eigenen Display nachmessen!
AKTIV_W, AKTIV_H = 95.04, 53.86   # sichtbare Fläche
AKTIV_DX, AKTIV_DY = 0.0, 0.0     # Versatz der sichtbaren Fläche zur Glasmitte (falls asymmetrisch)
FENSTER_RAND = 1.0                # Fenster etwas größer als aktive Fläche
DISP_OBEN = 10.0                  # Abstand Glas-Oberkante zur Außenkante oben
DISP_SPIEL = 0.4                  # Luft im Displayrahmen

RC522_W, RC522_H = 60.5, 40.0     # RC522-Platine (60 × 39,5) + Spiel
RFID_RAHMEN_RAND = 5.0
RFID_OBEN = 89.0                  # Oberkante RC522 ab Außenkante oben

LED_D = 5.0                       # LED-Loch (5-mm-LED, Presssitz)
LED_ABSTAND = 46.0                # Platz für das tapGrid-Logo zwischen den LEDs
TAPGRID_LOGO_H = 14.0             # Höhe des gravierten tapGrid-Logos (Bildmarke + Name)
LED_VON_UNTEN = 11.0

PI_LOCH_X, PI_LOCH_Y = 58.0, 49.0  # Lochbild Raspberry Pi 4
# Platine 85 × 56 mm, Löcher 3,5 mm vom Rand auf der SD-Karten-Seite: Die Platinenmitte liegt 10 mm neben
# der Mitte des Lochbilds, zur USB-/Netzwerk-Seite hin
PI_PLATINE_VERSATZ = 85.0 / 2 - (3.5 + PI_LOCH_X / 2)
PI_DX, PI_DY = 0.0, 0.0            # Versatz Pi-Mitte zur Displaymitte (von hinten gesehen)
LANGLOCH = 6.0                      # Langlöcher für Toleranz
M25 = 2.8

SCHLUESSEL_KOPF, SCHLUESSEL_SCHAFT, SCHLUESSEL_LAENGE = 8.5, 4.2, 9.0
SCHLUESSEL_ABSTAND, SCHLUESSEL_VON_OBEN = 80.0, 22.0
# Kabelzuführung von unten: Öffnung im Boden (USB-C- und RJ45-Stecker passen durch), darunter eine
# verschraubte Blende mit zwei Schlitzen, die nur die Kabel durchlässt (USB ~4 mm, Netzwerk ~6 mm)
KABEL_OEFFNUNG_W, KABEL_OEFFNUNG_H = 34.0, 18.0
BLENDE_W, BLENDE_H = 56.0, 30.0
BLENDE_SCHRAUBE_X, BLENDE_SCHRAUBE_D = 23.0, 3.4      # M3, Mutter innen
BLENDE_SCHLITZE = [(-8.0, 5.0), (8.0, 7.0)]           # (Versatz zur Mitte, Breite): USB-C, Netzwerk

LUEFT_D, LUEFT_RASTER = 3.0, 6.0

# LCD 1602 mit I²C-Adapter: Platine 80 × 36 mm, schwarzer Rahmen 71,2 × 24,2 mm, Löcher 75 × 31 mm
LCD_RAHMEN_W, LCD_RAHMEN_H = 71.6, 24.6
LCD_LOCH_X, LCD_LOCH_Y, LCD_LOCH_D = 75.0, 31.0, 3.2
LCD_OBEN = 12.0                    # Oberkante Platine ab Außenkante oben

# Farbdisplay ST7789 1,69" (240 × 280): Platine 31,38 × 48,56 × 4,8 mm, Anschlussleiste an einer Schmalseite.
# Glas und sichtbare Fläche nach Datenblatt üblicher 1,69"-Panels – bitte am eigenen Display nachmessen!
TFT_PLATINE_W, TFT_PLATINE_H = 31.38, 48.56
TFT_GLAS_W, TFT_GLAS_H = 30.5, 37.6      # Glas (Außenmaß, gemessen), sitzt im Rahmen hinter der Front
TFT_GLAS_D = 1.56                         # Glasdicke (gemessen)
TFT_GLAS_R = 5.0                          # Eckradius des Glases (gemessen)
TFT_AKTIV_W, TFT_AKTIV_H = 27.97, 32.63  # sichtbare Fläche (gemessen)
TFT_AKTIV_R = 4.0                         # Eckradius der sichtbaren Fläche
TFT_LOCH_X, TFT_LOCH_Y = 24.1, 44.0       # Befestigungslöcher der Platine, Mittenabstand quer × hoch (gemessen)
TFT_LOCH_D = 2.2                          # Bohrung für M2 (Platine: 2 mm)
TFT_GLAS_DY = 0.0                         # Versatz Glasmitte zur Platinenmitte (+ = zur Anschlussleiste hin)
TFT_FENSTER_RAND = 0.5                    # Fenster je Seite größer als die sichtbare Fläche
TFT_OBEN = 9.0                            # Oberkante Platine ab Außenkante oben
TFT_SPIEL = 0.3                           # Luft des Glases im Rahmen

# ESP32-Variante: DevKit (30 Pins 51,5 × 28,3 mm, 38 Pins 54,4 × 27,9 mm) zwischen drei Leisten auf der Rückwand
ESP_B, ESP_L = 28.8, 55.0          # Innenmaß zwischen den Leisten (passt für beide Boards)
C3_B, C3_L = 18.4, 23.0            # Variante c3: ESP32-C3 Super Mini (22,5 × 18 mm), USB-C nach unten
ESP_LEISTE = 4.0                   # Breite der Halteleisten
ESP_TIEFE = 34.0                   # Innentiefe: ESP32 mit Dupont-Steckern (~24 mm) hinter der RC522-Platine (~5 mm)

VARIANTEN = ["dsi", "lcd", "esp32", "c3", "tft", "esp32_tft", "c3_tft"]

ROT, BLAU = "#ff0000", "#0000ff"
LOGO_SCHWARZ, LOGO_GRAU = "#373737", "#c5c5c5"   # Originalfarben des Taxis-Logos = eigene Gravurebenen

# Herstellerlogo Taxis Instruments (Original-Vektor), dezent kleiner als „tapGrid“
LOGO_DATEI = Path(__file__).resolve().parent.parent / "docs" / "taxis_ti_zeichen.svg"   # nur das Zeichen TI
LOGO_BREITE = 6.0      # mm (quadratisch), Vorgabe von logo_gravur
LOGO_TFT = 20.0        # Farbdisplay: oben rechts ist frei
LOGO_KLEIN = 10.0      # Touch (über dem Fenster) und LCD (neben dem Schraubloch): mehr passt nicht


# ------------------------------------------------------------------ Fingerzinken
def anzahl(L):
    """Ungerade Zahl von Zinken für eine Kante der Länge ``L`` (mindestens 3), damit beide Enden gleich aussehen."""
    n = max(3, int(round(L / ZINKE)))
    return n if n % 2 else n + 1


def kante_voll(L, n, zinke_zuerst):
    """Zinkenkante über die volle Länge: ``n`` Abschnitte ``(von, bis, tiefe)``, abwechselnd 0 (Zinke steht vor) und
    ``T`` (Aussparung).

    zinke_zuerst: ob der erste Abschnitt eine Zinke ist – Gegenstücke bekommen das Gegenteil.
    """
    s = L / n
    return [(i * s, (i + 1) * s, 0.0 if (i % 2 == 0) == zinke_zuerst else T) for i in range(n)]


def kante_innen(L, n, zinke_zuerst):
    """Zinkenkante für ein Teil, das zwischen zwei Wänden sitzt: an beiden Enden je eine Materialstärke zurückgesetzt.

    """
    seg = [(0.0, T, T)]
    s = (L - 2 * T) / n
    seg += [(T + i * s, T + (i + 1) * s, 0.0 if (i % 2 == 0) == zinke_zuerst else T) for i in range(n)]
    return seg + [(L - T, L, T)]


def kante_glatt(L):
    """Gerade Kante ohne Zinken."""
    return [(0.0, L, 0.0)]


def umriss(w, h, kanten):
    """kanten = [unten, rechts, oben, links] als Segmentlisten (s0, s1, tiefe); Umlauf gegen den Uhrzeigersinn."""
    laengen = [w, h, w, h]

    def glob(k, s, d):
        """Punkt auf Kante ``k`` (0 unten … 3 links) an Position ``s`` mit Einrücktiefe ``d`` in Teilkoordinaten
        umrechnen.

        """
        return [(s, d), (w - d, s), (w - s, h - d), (d, h - s)][k]

    pts = []
    for k in range(4):
        seg = kanten[k]
        d_vor = kanten[k - 1][-1][2]
        d_nach = kanten[(k + 1) % 4][0][2]
        for i, (s0, s1, d) in enumerate(seg):
            if i == 0:
                s0 = d_vor
            if i == len(seg) - 1:
                s1 = laengen[k] - d_nach
            pts += [glob(k, s0, d), glob(k, s1, d)]
    # doppelte / kollineare Punkte entfernen
    sauber = []
    for p in pts:
        if not sauber or (abs(p[0] - sauber[-1][0]) > 1e-9 or abs(p[1] - sauber[-1][1]) > 1e-9):
            sauber.append(p)
    if len(sauber) > 1 and abs(sauber[0][0] - sauber[-1][0]) < 1e-9 and abs(sauber[0][1] - sauber[-1][1]) < 1e-9:
        sauber.pop()
    ergebnis = []
    n = len(sauber)
    for i in range(n):
        a, b, c = sauber[i - 1], sauber[i], sauber[(i + 1) % n]
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > 1e-9:
            ergebnis.append(b)
    return ergebnis


def versatz(pts, d):
    """Polygon (gegen Uhrzeigersinn) um d nach außen versetzen (Gehrung)."""
    if not d:
        return pts
    n = len(pts)
    linien = []
    for i in range(n):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % n]
        L = math.hypot(x2 - x1, y2 - y1)
        nx, ny = (y2 - y1) / L, -(x2 - x1) / L        # Außennormale bei CCW
        linien.append(((x1 + nx * d, y1 + ny * d), (x2 + nx * d, y2 + ny * d)))
    neu = []
    for i in range(n):
        (p1, p2), (p3, p4) = linien[i - 1], linien[i]
        den = (p1[0] - p2[0]) * (p3[1] - p4[1]) - (p1[1] - p2[1]) * (p3[0] - p4[0])
        if abs(den) < 1e-12:
            neu.append(p3)
            continue
        a = p1[0] * p2[1] - p1[1] * p2[0]
        b = p3[0] * p4[1] - p3[1] * p4[0]
        neu.append(((a * (p3[0] - p4[0]) - (p1[0] - p2[0]) * b) / den,
                    (a * (p3[1] - p4[1]) - (p1[1] - p2[1]) * b) / den))
    return neu


# ------------------------------------------------------------------ Bauteil-Klasse
class Teil:
    """Ein flaches Teil des Gehäuses: Außenkontur (mit Zinken), Löcher (Schnitt) und Gravuren.

    Koordinaten in Millimetern, Ursprung links unten im Teil. Die Löcher werden als Tupel gesammelt
    und erst beim SVG-Export gezeichnet; dadurch kann ``gehaeuse3d.py`` dieselben Löcher übernehmen.
    """
    def __init__(self, name, w, h, kanten=None):
        self.name, self.w, self.h = name, w, h
        self.kontur = umriss(w, h, kanten) if kanten else [(0, 0), (w, 0), (w, h), (0, h)]
        self.loecher = []     # ('kreis', x, y, r) | ('rechteck', x, y, w, h, r) | ('schluessel', x, y)
        self.gravur = []      # SVG-Elemente (Koordinaten im Teil, y nach unten = SVG)

    def kreis(self, x, y, d):
        """Rundes Loch mit Durchmesser ``d``."""
        self.loecher.append(("kreis", x, y, d / 2))

    def rechteck(self, cx, cy, w, h, r=0.0):
        """Rechteckiges Loch (Mittelpunkt, Breite, Höhe), optional mit Eckradius ``r``."""
        self.loecher.append(("rechteck", cx, cy, w, h, r))

    def langloch(self, cx, cy, laenge, d):
        """Waagerechtes Langloch (Länge zwischen den Mittelpunkten, Breite ``d``) – z. B. für Abstandsbolzen mit Spiel.

        """
        self.loecher.append(("rechteck", cx, cy, laenge + d, d, d / 2))

    def schluesselloch(self, cx, cy):
        """Schlüsselloch zur Wandmontage (großes Loch für den Schraubenkopf, darüber Schlitz für den Schaft)."""
        self.loecher.append(("schluessel", cx, cy))


def rrect_path(cx, cy, w, h, r):
    """SVG-Pfad eines Rechtecks mit abgerundeten Ecken um den Mittelpunkt ``(cx, cy)``."""
    x0, y0 = cx - w / 2, cy - h / 2
    r = max(0.0, min(r, w / 2, h / 2))
    if r < 1e-6:
        return f"M{x0:.3f},{y0:.3f} h{w:.3f} v{h:.3f} h{-w:.3f} Z"
    return (f"M{x0 + r:.3f},{y0:.3f} H{x0 + w - r:.3f} A{r:.3f},{r:.3f} 0 0 1 {x0 + w:.3f},{y0 + r:.3f} "
            f"V{y0 + h - r:.3f} A{r:.3f},{r:.3f} 0 0 1 {x0 + w - r:.3f},{y0 + h:.3f} H{x0 + r:.3f} "
            f"A{r:.3f},{r:.3f} 0 0 1 {x0:.3f},{y0 + h - r:.3f} V{y0 + r:.3f} A{r:.3f},{r:.3f} 0 0 1 {x0 + r:.3f},{y0:.3f} Z")


def schluessel_path(cx, cy, off):
    """Schlüsselloch: großer Kreis unten, Schlitz nach oben (Schraubenkopf rutscht hinein)."""
    R = SCHLUESSEL_KOPF / 2 - off
    r = SCHLUESSEL_SCHAFT / 2 - off
    L = SCHLUESSEL_LAENGE
    dy = math.sqrt(R * R - r * r)
    return (f"M{cx - r:.3f},{cy - dy:.3f} V{cy - L:.3f} A{r:.3f},{r:.3f} 0 0 1 {cx + r:.3f},{cy - L:.3f} "
            f"V{cy - dy:.3f} A{R:.3f},{R:.3f} 0 1 1 {cx - r:.3f},{cy - dy:.3f} Z")


def logo_gravur(x_rechts, y_oben, breite=LOGO_BREITE):
    """SVG-Gruppe mit dem Herstellerlogo, rechtsbündig an x_rechts, Oberkante y_oben (mm).

    Zeichen TI von Taxis Instruments mit zwei Flächen, die sich nicht überlappen: „hell“ (das i)
    und „dunkel“ (das T, Kreis des i ausgespart). Grau mit wenig Leistung, schwarz mit voller Leistung.
    """
    if not LOGO_DATEI.exists():
        return ""
    svg = LOGO_DATEI.read_text(encoding="utf-8")
    x0, y0, w, _h = (float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split())
    tx = ty = 0.0
    m = re.search(r'<g[^>]*transform="translate\(([-\d.]+)[ ,]+([-\d.]+)\)"', svg)
    if m:
        tx, ty = float(m.group(1)), float(m.group(2))
    s = breite / w
    teile = []
    for teil, farbe in (("hell", LOGO_GRAU), ("dunkel", LOGO_SCHWARZ)):
        m = re.search(rf'id="{teil}"[^>]* d="([^"]+)"', svg)
        if m:
            teile.append(f'<path fill="{farbe}" fill-rule="evenodd" stroke="none" d="{m.group(1)}"/>')
    return (f'<g transform="translate({x_rechts - breite:.3f},{y_oben:.3f}) scale({s:.6f}) '
            f'translate({tx - x0:.3f},{ty - y0:.3f})">' + "".join(teile) + "</g>")


# Gravurtexte als Pfade: Lasersoftware füllt <text> oft ohne Löcher (O, A, R …)
def _schriftzug_pfad(text, groesse, fett=True):
    """Text als SVG-Pfad (DejaVu Sans [Bold]), Grundlinie y=0, Breite in mm."""
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.ttLib import TTFont
    name = "DejaVuSans-Bold.ttf" if fett else "DejaVuSans.ttf"
    for ordner in ("/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/usr/share/fonts/TTF"):
        datei = Path(ordner) / name
        if datei.exists():
            break
    else:
        return None, 0.0
    font = TTFont(str(datei))
    gs, cmap = font.getGlyphSet(), font.getBestCmap()
    s = groesse / font["head"].unitsPerEm
    pen, x = SVGPathPen(gs), 0.0
    for ch in text:
        gname = cmap.get(ord(ch), cmap[ord("?")])
        gs[gname].draw(TransformPen(pen, (s, 0, 0, -s, x, 0)))
        x += gs[gname].width * s
    return pen.getCommands(), x


def text_gravur(text, x, y, groesse, anker="start", fett=False, farbe=BLAU):
    """Gravurtext als Fläche (Pfad); Rückfall auf <text>, falls keine Schrift da ist."""
    pfad, breite = _schriftzug_pfad(text, groesse, fett)
    if not pfad:
        a = {"start": "start", "mitte": "middle", "ende": "end"}[anker]
        return (f'<text x="{x:.2f}" y="{y:.2f}" font-family="DejaVu Sans, Arial" font-size="{groesse}" '
                f'text-anchor="{a}" fill="{farbe}" stroke="none">{text}</text>')
    dx = {"start": 0.0, "mitte": -breite / 2, "ende": -breite}[anker]
    return (f'<path transform="translate({x + dx:.3f},{y:.3f})" fill="{farbe}" fill-rule="nonzero" '
            f'stroke="none" d="{pfad}"/>')


def tapgrid_logo_gravur(cx, cy, hoehe=TAPGRID_LOGO_H, farbe=BLAU):
    """Original-tapGrid-Logo (Bildmarke mit Namen, ohne Unterzeile), mittig um (cx, cy), Höhe in mm.

    Vektorfassung: gehaeuse/tapgrid_logo_gravur.svg (erzeugt von tools/logo_gravur.py).
    """
    svg = (Path(__file__).resolve().parent / "tapgrid_logo_gravur.svg").read_text(encoding="utf-8")
    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
    d = re.search(r'id="logo"[^>]*\sd="([^"]+)"', svg).group(1)
    s = hoehe / vb[3]
    x0, y0 = cx - vb[2] * s / 2, cy - hoehe / 2
    return (f'<path transform="translate({x0:.3f},{y0:.3f}) scale({s:.5f})" fill="{farbe}" '
            f'fill-rule="evenodd" stroke="none" d="{d}"/>')


# Gravurtexte in der gewählten Sprache (i18n/texte.csv, Schlüssel gehaeuse.*)
SPRACHE = {"code": "de"}


def T_(schluessel):
    """Text in der Sprache der Gravur (``SPRACHE['code']``)."""
    return i18n.t(schluessel, SPRACHE["code"])


def blende_kontur(n=12):
    """Umriss der Kabelblende (y nach oben): Rechteck mit zwei Schlitzen, offen zur Unterkante,
    halbrund bis zur Mitte – das Kabel wird seitlich eingelegt."""
    pts = [(0.0, 0.0)]
    for dx, b in sorted(BLENDE_SCHLITZE):
        cx, r, ym = BLENDE_W / 2 + dx, b / 2, BLENDE_H / 2
        pts += [(cx - r, 0.0), (cx - r, ym)]
        pts += [(cx + r * math.cos(math.pi * (1 - i / n)), ym + r * math.sin(math.pi * (1 - i / n))) for i in range(1, n)]
        pts += [(cx + r, ym), (cx + r, 0.0)]
    return pts + [(BLENDE_W, 0.0), (BLENDE_W, BLENDE_H), (0.0, BLENDE_H)]


def kabelblende():
    """Kabelblende: verschraubte Abdeckung der Kabelöffnung im Boden mit Schlitz für Netzteil- und Netzwerkkabel."""
    t = Teil("Kabelblende", BLENDE_W, BLENDE_H)
    t.kontur = blende_kontur()
    for sx in (-1, 1):
        t.kreis(BLENDE_W / 2 + sx * BLENDE_SCHRAUBE_X, BLENDE_H / 2, BLENDE_SCHRAUBE_D)
    return t


# ------------------------------------------------------------------ Gehäuse aufbauen
def bauen(variante="dsi"):
    """Alle Teile einer Variante erzeugen: ``(teile, info)``.

    variante: ``dsi`` (4,3"-Touch), ``lcd`` (Pi mit LCD 1602), ``esp32`` (ESP32 DevKit mit LCD) oder
    ``c3`` (ESP32-C3 Super Mini). info enthält die Außenmaße ``W``, ``H``, ``D`` und die Lage von
    Display und RC522 (für 3D-Druck und Maßzeichnung).
    """
    tft = variante.endswith("_tft") or variante == "tft"
    basis = variante.replace("_tft", "") if variante != "tft" else "lcd"
    esp = basis in ("esp32", "c3")
    lcd = basis in ("lcd", "esp32", "c3")          # kleines Display, Pi bzw. ESP32 auf der Rückwand
    eb, el = (C3_B, C3_L) if basis == "c3" else (ESP_B, ESP_L)
    mehr_h = 15.0 if tft else 0.0                  # Farbdisplay ist höher als das LCD 1602
    if esp:
        W, H, D = 110.0, 135.0 + mehr_h, ESP_TIEFE + 2 * T
        rfid_oben = 60.0 + mehr_h
    elif lcd:
        W, H, D = 110.0, 135.0 + mehr_h, 40.0 + 2 * T
        rfid_oben = 60.0 + mehr_h
    else:
        W, H, D = B_AUSSEN, H_AUSSEN, INNEN_TIEFE + 2 * T
        rfid_oben = RFID_OBEN
    # Lagen und Ausschnitte sind für 2 mm Material bemessen (W, H). Bei anderer Stärke wachsen die
    # Außenmaße um 2·d, alles auf Front und Rückwand rückt um d nach innen – die Innenmaße bleiben gleich.
    d = T - 2.0
    WA, HA = W + 2 * d, H + 2 * d
    nW, nH, nD = anzahl(WA), anzahl(HA), anzahl(D - 2 * T)
    A = lambda L, n: kante_voll(L, n, True)       # noqa: E731  Zinken an den Ecken
    B = lambda L, n: kante_voll(L, n, False)      # noqa: E731
    teile = []

    # Koordinaten der Teile: x nach rechts, y nach oben (Umriss); Löcher werden später gespiegelt
    front = Teil("Front", WA, HA, [A(WA, nW), A(HA, nH), A(WA, nW), A(HA, nH)])
    rueck = Teil("Rückwand", WA, HA, [A(WA, nW), A(HA, nH), A(WA, nW), A(HA, nH)])
    for p in (front, rueck):
        p.loecher_y_oben = True
    deckel = Teil("Deckel", WA, D, [B(WA, nW), kante_innen(D, nD, False), B(WA, nW), kante_innen(D, nD, False)])
    boden = Teil("Boden", WA, D, [B(WA, nW), kante_innen(D, nD, False), B(WA, nW), kante_innen(D, nD, False)])
    seite_l = Teil("Seite links", D, HA, [kante_innen(D, nD, True), B(HA, nH), kante_innen(D, nD, True), B(HA, nH)])
    seite_r = Teil("Seite rechts", D, HA, [kante_innen(D, nD, True), B(HA, nH), kante_innen(D, nD, True), B(HA, nH)])

    # --- Front (Koordinaten von oben links, Blick von vorne)
    disp_cx, disp_cy = W / 2, DISP_OBEN + DISP_H / 2
    tft_cy = TFT_OBEN + TFT_PLATINE_H / 2            # Platinenmitte
    glas_cy = tft_cy + TFT_GLAS_DY                   # Anschlussleiste unten: + Versatz rückt das Glas nach unten
    if tft:
        # Fenster für die sichtbare Fläche; das Glas liegt innen im Displayrahmen an der Front an
        front.rechteck(W / 2, glas_cy, TFT_AKTIV_W + 2 * TFT_FENSTER_RAND, TFT_AKTIV_H + 2 * TFT_FENSTER_RAND,
                      TFT_AKTIV_R + TFT_FENSTER_RAND)
        # vier M2-Schrauben von vorne durch Front, Displayrahmen und Platinenlöcher, Muttern hinten
        for sx in (-1, 1):
            for sy in (-1, 1):
                front.kreis(W / 2 + sx * TFT_LOCH_X / 2, tft_cy + sy * TFT_LOCH_Y / 2, TFT_LOCH_D)
    elif lcd:
        lcd_cy = LCD_OBEN + 18.0
        front.rechteck(W / 2, lcd_cy, LCD_RAHMEN_W, LCD_RAHMEN_H, 0.8)
        for sx in (-1, 1):
            for sy in (-1, 1):
                front.kreis(W / 2 + sx * LCD_LOCH_X / 2, lcd_cy + sy * LCD_LOCH_Y / 2, LCD_LOCH_D)
    else:
        front.rechteck(disp_cx + AKTIV_DX, disp_cy + AKTIV_DY, AKTIV_W + 2 * FENSTER_RAND, AKTIV_H + 2 * FENSTER_RAND, 1.5)
    rf_cx, rf_cy = W / 2, rfid_oben + RC522_H / 2
    for dx in (-LED_ABSTAND / 2, LED_ABSTAND / 2):
        front.kreis(W / 2 + dx, H - LED_VON_UNTEN, LED_D)
    # Gravur: Kontaktlos-Kartensymbol + Text
    g = front.gravur
    g.append(f'<path d="{rrect_path(rf_cx - 8, rf_cy, 40, 26, 3)}" fill="none"/>')
    g.append(f'<rect x="{rf_cx - 23:.2f}" y="{rf_cy - 6:.2f}" width="7" height="5.5" rx="1" fill="none"/>')
    for i, r in enumerate((6, 10, 14)):
        a0, a1 = math.radians(-40), math.radians(40)
        x0, y0 = rf_cx + 14 + r * math.cos(a0), rf_cy + r * math.sin(a0)
        x1, y1 = rf_cx + 14 + r * math.cos(a1), rf_cy + r * math.sin(a1)
        g.append(f'<path d="M{x0:.2f},{y0:.2f} A{r},{r} 0 0 1 {x1:.2f},{y1:.2f}" fill="none" stroke-width="1.2"/>')
    g.append(text_gravur(T_("gehaeuse.karte"), rf_cx, rf_cy + 20, 4.2, "mitte"))
    g.append(tapgrid_logo_gravur(W / 2, H - LED_VON_UNTEN))
    g.append(text_gravur(T_("gehaeuse.ok"), W / 2 - LED_ABSTAND / 2 - 5, H - LED_VON_UNTEN + 1.3, 3.2, "ende"))
    g.append(text_gravur(T_("gehaeuse.fehler"), W / 2 + LED_ABSTAND / 2 + 5, H - LED_VON_UNTEN + 1.3, 3.2))

    # Herstellerlogo oben rechts in der Ecke, so groß wie Platz ist: Farbdisplay 20 mm; LCD rechts neben dem
    # Schraubloch des Moduls 10 mm; DSI über dem Displayfenster (Oberkante Fenster ca. 16 mm) 10 mm
    if tft:
        g.append(logo_gravur(W - 6, 5.0, LOGO_TFT))
    elif lcd:
        g.append(logo_gravur(W - 4.5, 4.0, LOGO_KLEIN))
    else:
        g.append(logo_gravur(W - 6, 4.0, LOGO_KLEIN))

    # --- Rückwand (Blick von hinten -> x gespiegelt gegenüber der Front)
    for dx in (-SCHLUESSEL_ABSTAND / 2, SCHLUESSEL_ABSTAND / 2):
        rueck.schluesselloch(W / 2 + dx, SCHLUESSEL_VON_OBEN)
    if esp:
        # ESP32 hinter dem RFID-Feld (dort ist vorne nur die flache RC522-Platine), USB nach unten zum Kabelloch
        ecx, ecy = W / 2, rfid_oben + RC522_H / 2 + 6
        rueck.gravur_hinten = [(ecx, ecy + ESP_LEISTE / 2, eb + 2 * ESP_LEISTE, el + ESP_LEISTE)]
    else:
        # LCD: Pi quer auf der Rückwand, Bauteilseite nach vorne, GPIO-Leiste oben, USB-C unten,
        # USB-/Netzwerkbuchsen von vorne gesehen rechts. Das Lochbild wird so verschoben, dass die
        # Platine mittig sitzt (Rückwand von hinten gesehen: Buchsen links -> Lochbild nach rechts).
        pcx, pcy = (W / 2 + PI_PLATINE_VERSATZ, H / 2 - 5) if lcd else (W / 2 - PI_DX, disp_cy + PI_DY)
        for sx in (-1, 1):
            for sy in (-1, 1):
                rueck.langloch(pcx + sx * PI_LOCH_X / 2, pcy + sy * PI_LOCH_Y / 2, LANGLOCH, M25)
    # Lüftung unten in der Rückwand
    for i in range(-3, 4):
        rueck.kreis(W / 2 + i * LUEFT_RASTER, H - 28, LUEFT_D)

    # --- Boden: Kabelöffnung mit Schraublöchern für die Blende (mittig)
    boden.rechteck(WA / 2, D / 2, KABEL_OEFFNUNG_W, KABEL_OEFFNUNG_H, 2.0)
    for sx in (-1, 1):
        boden.kreis(WA / 2 + sx * BLENDE_SCHRAUBE_X, D / 2, BLENDE_SCHRAUBE_D)

    # --- Deckel/Boden Lüftung (im Boden nicht unter der Blende)
    for p in (deckel, boden):
        nx = int((WA - 30) // LUEFT_RASTER)
        ny = int((D - 14) // LUEFT_RASTER)
        for ix in range(nx + 1):
            for iy in range(ny + 1):
                x = WA / 2 + (ix - nx / 2) * LUEFT_RASTER
                y = D / 2 + (iy - ny / 2) * LUEFT_RASTER
                if p is boden and abs(x - WA / 2) < BLENDE_W / 2 + 3 and abs(y - D / 2) < BLENDE_H / 2 + 3:
                    continue
                if (ix + iy) % 2 == 0:
                    p.kreis(x, y, LUEFT_D)

    # --- Innenrahmen
    dr_rand = 4.0
    if tft:
        # Rahmen um das Glas (Ecken wie das Glas gerundet, 2 mm; Glas 1,56 mm): zentriert es auf dem Fenster, die Platine liegt
        # hinten auf dem Rahmen auf und wird mit vier M2-Schrauben durch Front, Rahmen und Platinenlöcher gehalten
        drahmen = Teil("Displayrahmen", TFT_PLATINE_W + 2 * dr_rand, TFT_LOCH_Y + 2 * dr_rand + 2)
        drahmen.rechteck(drahmen.w / 2, drahmen.h / 2, TFT_GLAS_W + TFT_SPIEL, TFT_GLAS_H + TFT_SPIEL,
                         TFT_GLAS_R + TFT_SPIEL / 2)
        for sx in (-1, 1):
            for sy in (-1, 1):
                drahmen.kreis(drahmen.w / 2 + sx * TFT_LOCH_X / 2,
                              drahmen.h / 2 - TFT_GLAS_DY + sy * TFT_LOCH_Y / 2, TFT_LOCH_D)
        disp_rahmen_cy = glas_cy
    else:
        drahmen = Teil("Displayrahmen", DISP_W + 2 * dr_rand, DISP_H + 2 * dr_rand)
        drahmen.rechteck(drahmen.w / 2, drahmen.h / 2, DISP_W + DISP_SPIEL, DISP_H + DISP_SPIEL, 0.5)
        disp_rahmen_cy = disp_cy
    rrahmen = Teil("RFID-Rahmen", RC522_W + 2 * RFID_RAHMEN_RAND, RC522_H + 2 * RFID_RAHMEN_RAND)
    rrahmen.rechteck(rrahmen.w / 2, rrahmen.h / 2, RC522_W, RC522_H, 0.5)
    # Anschlagmarken für die Rahmen auf der Front-Rückseite: leichte Gravur
    front.gravur_hinten = [
        (W / 2, disp_rahmen_cy, drahmen.w, drahmen.h),
        (rf_cx, rf_cy, rrahmen.w, rrahmen.h),
    ]

    teile += [front, rueck, deckel, boden, seite_l, seite_r, kabelblende()] + \
        ([drahmen] if tft or not lcd else []) + [rrahmen]
    if esp:   # drei Halteleisten für das ESP32-Board, unten offen für den USB-Stecker
        teile += [Teil("ESP32-Leiste links", ESP_LEISTE, el), Teil("ESP32-Leiste rechts", ESP_LEISTE, el),
                  Teil("ESP32-Leiste oben", eb + 2 * ESP_LEISTE, ESP_LEISTE)]
    if d:   # Front und Rückwand: Ausschnitte und Gravur um d nach innen schieben
        for t in (front, rueck):
            t.loecher = [(l[0], l[1] + d, l[2] + d) + tuple(l[3:]) for l in t.loecher]
            if t.gravur:
                t.gravur = [f'<g transform="translate({d:.3f},{d:.3f})">' + "".join(t.gravur) + "</g>"]
            if getattr(t, "gravur_hinten", None):
                t.gravur_hinten = [(cx + d, cy + d, w, h) for (cx, cy, w, h) in t.gravur_hinten]
    info = {"W": WA, "H": HA, "D": D, "nW": nW, "nH": nH, "nD": nD, "tft": tft,
            "tft_glas_cy": glas_cy + d, "tft_platine_cy": tft_cy + d}
    return teile, info


# ------------------------------------------------------------------ SVG
def svg(teile, offset=0.0, gravur=True, hinten_markieren=False):
    """Teile nebeneinander (Zeilenumbruch bei 300 mm) als SVG für den Laser anordnen.

    offset: Schnittfugen-Ausgleich in mm; gravur: Gravuren mit ausgeben; hinten_markieren: Innenseiten
    kennzeichnen. Schnitt und Gravur liegen in verschiedenen Farben (Laserebenen).
    """
    abstand = 4.0
    # einfache Reihenanordnung (Zeilenumbruch bei 300 mm)
    x = y = 0.0
    zeilen_h = 0.0
    pos = []
    for t in teile:
        if x + t.w > 300:
            x, y = 0.0, y + zeilen_h + abstand
            zeilen_h = 0.0
        pos.append((x, y))
        x += t.w + abstand
        zeilen_h = max(zeilen_h, t.h)
    gesamt_w = max(px + t.w for (px, _), t in zip(pos, teile)) + 2
    gesamt_h = max(py + t.h for (_, py), t in zip(pos, teile)) + 2
    out = [f'<?xml version="1.0" encoding="UTF-8"?>',
           f'<svg xmlns="http://www.w3.org/2000/svg" width="{gesamt_w:.2f}mm" height="{gesamt_h:.2f}mm" '
           f'viewBox="-1 -1 {gesamt_w:.2f} {gesamt_h:.2f}">',
           f'<!-- tapGrid-Terminal – Material {T} mm, Kontur-Versatz je Seite {offset} mm. rot=schneiden, blau=gravieren, Logo: grau=wenig Leistung, schwarz=volle Leistung -->']
    gravur_svg, schnitt_svg = [], []
    for (px, py), t in zip(pos, teile):
        # Umriss: Teilkoordinaten haben y nach oben -> in SVG spiegeln
        k = versatz(t.kontur, offset)
        d = "M" + " L".join(f"{px + a:.3f},{py + t.h - b:.3f}" for a, b in k) + " Z"
        teil = [f'<path d="{d}"/>']
        for l in t.loecher:
            if l[0] == "kreis":
                _, cx, cy, r = l
                teil.append(f'<circle cx="{px + cx:.3f}" cy="{py + cy:.3f}" r="{max(0.05, r - offset):.3f}"/>')
            elif l[0] == "rechteck":
                _, cx, cy, w, h, r = l
                teil.append(f'<path d="{rrect_path(px + cx, py + cy, w - 2 * offset, h - 2 * offset, max(0, r - offset))}"/>')
            elif l[0] == "schluessel":
                teil.append(f'<path d="{schluessel_path(px + l[1], py + l[2], offset)}"/>')
        schnitt_svg.append(f'<g id="{t.name}">' + "".join(teil) + "</g>")
        if gravur and t.gravur:
            gravur_svg.append(f'<g transform="translate({px:.3f},{py:.3f})">' + "".join(t.gravur) + "</g>")
        if hinten_markieren and getattr(t, "gravur_hinten", None):
            # Positionsmarken für die Innenrahmen (Rückseite der Front = gespiegelt) – nur Ecken, sehr leicht
            for cx, cy, w, h in t.gravur_hinten:
                cx_h = t.w - cx
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        ex, ey = px + cx_h + sx * w / 2, py + cy + sy * h / 2
                        gravur_svg.append(f'<path d="M{ex - sx * 5:.2f},{ey:.2f} H{ex:.2f} V{ey - sy * 5:.2f}" '
                                          f'fill="none" stroke="#00a000" stroke-width="0.3"/>')
    out.append(f'<g id="gravur" stroke="{BLAU}" stroke-width="0.4" fill="none">' + "".join(gravur_svg) + "</g>")
    out.append(f'<g id="schnitt" stroke="{ROT}" stroke-width="0.1" fill="none">' + "".join(schnitt_svg) + "</g>")
    out.append("</svg>")
    return "\n".join(out)


def vorschau(teile, info):
    """Beschriftete Teileübersicht (nicht zum Lasern)."""
    s = svg(teile, 0.0)
    return s


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--offset", type=float, default=0.0, help="Konturversatz je Seite in mm (z. B. 0.075)")
    ap.add_argument("--variante", choices=VARIANTEN, default="dsi")
    ap.add_argument("--sprache", default="de", help="Sprache der Gravurtexte (de, en, …)")
    ap.add_argument("--material", type=float, default=2.0, help="Materialstärke in mm (2 oder 3)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    T = a.material
    SPRACHE["code"] = i18n.gueltig(a.sprache) or "de"
    teile, info = bauen(a.variante)
    basis = "gehaeuse_tapgrid" + ("" if a.variante == "dsi" else "_" + a.variante) + \
        ("" if T == 2.0 else f"_{T:g}mm") + ("" if SPRACHE["code"] == "de" else "_" + SPRACHE["code"])
    name = a.out or (basis + ".svg" if not a.offset else f"{basis}_versatz{a.offset}.svg")
    with open(name, "w", encoding="utf-8") as f:
        f.write(svg(teile, a.offset))
    print(f"{name}: außen {info['W']:.0f} × {info['H']:.0f} × {info['D']:.0f} mm, "
          f"Zinken {info['nW']}/{info['nH']}/{info['nD']}")
