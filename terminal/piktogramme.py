# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Piktogramme der Terminal-Meldungen – eine Quelle für alle Displays.

=============  ===============================================  ==========================
Name           Bild                                             Meldung
=============  ===============================================  ==========================
``kommen``     Pfeil von links hinein in die offene Tür         Kommen gebucht
``gehen``      Pfeil rechts weg von der geschlossenen Tür       Gehen gebucht
``schon``      Uhr                                              schon gebucht (Sperrzeit)
``offline``    WLAN-Bögen, durchgestrichen                      Server offline, gespeichert
``unbekannt``  Karte mit Fragezeichen                           Karte unbekannt
``karte``      Karte mit X                                      Karte gesperrt
``warnung``    Warndreieck mit Ausrufezeichen                   sonstiger Fehler
=============  ===============================================  ==========================

Die Formen sind als Liste einfacher Grundformen in einem Feld von 100 × 100 Einheiten beschrieben
(``FORMEN``). Daraus entstehen:

* ``pil_zeichnen``  Farbdisplay am Pi (``terminal/st7789.py``), kantengeglättet
* ``qt_zeichnen``   Touch-Display (``terminal/terminal.py``)
* ``svg``           Nachbildungen in der Anleitung (``tools/screenshots.py``)
* ``esp32_header``  1-Bit-Bitmaps für das Farbdisplay am ESP32 (``client_esp32/…/piktogramme.h``,
                    erzeugt mit ``python3 -m terminal.piktogramme``; ``tests/test_alles.py`` prüft,
                    dass die Datei aktuell ist)

Das LCD 1602 zeigt keine Piktogramme (nur Text).

Grundformen (Koordinaten 0–100, Breite in Einheiten):

* ``("linie", punkte, breite[, geschlossen])``  Linienzug mit runden Enden und Ecken
* ``("flaeche", punkte)``                         gefülltes Vieleck
* ``("kreis", cx, cy, r, breite)``                Kreis; breite 0 = gefüllt
* ``("bogen", cx, cy, r, von, bis, breite)``      Kreisbogen, Winkel im Uhrzeigersinn ab 3 Uhr
* ``("rechteck", x0, y0, x1, y1, radius, breite)``  Rechteck, breite 0 = gefüllt

Steht ``"loch"`` vor einer Form (``("loch", form)``), wird sie ausgespart statt gezeichnet –
so entstehen Türknauf und der Spalt um den Schrägstrich.
"""

def _fragezeichen():
    """Linienzug des Fragezeichens: Bogen oben, Bogen nach unten zur Mitte, kurzer senkrechter Strich."""
    import math
    pts = [(50 + 10 * math.cos(math.radians(a)), 36 + 10 * math.sin(math.radians(a))) for a in range(200, 361, 10)]
    # vom rechten Rand des Bogens in einer Kurve zur Mitte hinunter
    for k in range(1, 7):
        t = k / 6
        x = (1 - t) ** 2 * 60 + 2 * (1 - t) * t * 60 + t * t * 50
        y = (1 - t) ** 2 * 36 + 2 * (1 - t) * t * 46 + t * t * 51
        pts.append((round(x, 2), round(y, 2)))
    pts.append((50, 58))
    return [(round(x, 2), round(y, 2)) for x, y in pts]


_RAHMEN = ("linie", [(40, 95), (40, 8), (84, 8), (84, 95)], 6)

FORMEN = {
    "kommen": [                                                         # Pfeil links der Tür nach rechts hinein
        _RAHMEN,
        ("flaeche", [(84, 8), (98, 1), (98, 99), (84, 95)]),             # offener Türflügel
        ("linie", [(3, 52), (36, 52)], 9),                               # Pfeil in die Tür
        ("flaeche", [(62, 52), (34, 34), (34, 70)]),
    ],
    "gehen": [                                                          # Tür links, Pfeil rechts davon nach rechts
        ("linie", [(4, 95), (4, 8), (48, 8), (48, 95)], 6),
        ("rechteck", 9, 13, 43, 95, 0, 0),                             # geschlossener Türflügel
        ("loch", ("kreis", 36, 56, 3.5, 0)),                            # Knauf
        ("linie", [(56, 52), (78, 52)], 9),                              # Pfeil weg von der Tür
        ("flaeche", [(98, 52), (74, 34), (74, 70)]),
    ],
    "schon": [
        ("kreis", 50, 50, 40, 7),
        ("linie", [(50, 24), (50, 50), (68, 62)], 7),
    ],
    "offline": [
        ("bogen", 50, 80, 54, 225, 315, 8),
        ("bogen", 50, 80, 35, 225, 315, 8),
        ("bogen", 50, 80, 16, 225, 315, 8),
        ("kreis", 50, 80, 6, 0),
        ("loch", ("linie", [(14, 12), (86, 92)], 17)),
        ("linie", [(14, 12), (86, 92)], 7),
    ],
    "unbekannt": [
        ("rechteck", 8, 16, 92, 84, 8, 7),
        ("linie", _fragezeichen(), 7),
        ("kreis", 50, 70, 4.5, 0),
    ],
    "karte": [
        ("rechteck", 8, 20, 92, 80, 8, 7),
        ("linie", [(37, 37), (63, 63)], 8),
        ("linie", [(63, 37), (37, 63)], 8),
    ],
    "warnung": [
        ("linie", [(50, 8), (95, 87), (5, 87)], 7, True),
        ("linie", [(50, 34), (50, 60)], 9),
        ("kreis", 50, 73, 5.5, 0),
    ],
}

NAMEN = tuple(FORMEN)


def fuer_meldung(art: str, gross: str = "") -> str:
    """Name des Piktogramms zu einer Meldung (``terminal.kern.Meldung``: art und große Zeile)."""
    if art in ("kommen", "gehen", "offline"):
        return art
    if art == "info":
        return "schon"
    if art == "fehler":
        g = gross.strip()
        return "unbekannt" if g == "?" else "karte" if g in ("✖", "X") else "warnung"
    return ""


# ------------------------------------------------------------------ Pillow (Farbdisplay am Pi, Bitmaps)
def maske(name: str, groesse: int, ueberabtastung: int = 4):
    """Graustufenbild (``L``) groesse × groesse: 255 = Piktogramm, 0 = frei. Kantenglättung durch Überabtastung."""
    from PIL import Image, ImageDraw
    n = groesse * ueberabtastung
    s = n / 100.0
    img = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(img)

    def p(x, y):
        return (x * s, y * s)

    def form(f, farbe):
        art = f[0]
        if art == "loch":
            return form(f[1], 0)
        if art == "linie":
            pts = [p(*q) for q in f[1]]
            w = max(1, round(f[2] * s))
            if len(f) > 3 and f[3]:
                pts = pts + [pts[0], pts[1]]
            d.line(pts, fill=farbe, width=w, joint="curve")
            for q in (pts[0], pts[-1]) if not (len(f) > 3 and f[3]) else ():
                d.ellipse([q[0] - w / 2, q[1] - w / 2, q[0] + w / 2, q[1] + w / 2], fill=farbe)
        elif art == "flaeche":
            d.polygon([p(*q) for q in f[1]], fill=farbe)
        elif art == "kreis":
            _, cx, cy, r, w = f
            box = [(cx - r) * s, (cy - r) * s, (cx + r) * s, (cy + r) * s]
            if w:
                d.ellipse(box, outline=farbe, width=round(w * s))
            else:
                d.ellipse(box, fill=farbe)
        elif art == "bogen":
            _, cx, cy, r, a0, a1, w = f
            d.arc([(cx - r) * s, (cy - r) * s, (cx + r) * s, (cy + r) * s], a0, a1, fill=farbe, width=round(w * s))
            import math
            for a in (a0, a1):                       # runde Enden
                x, y = (cx + r * math.cos(math.radians(a)) - 0) * s, (cy + r * math.sin(math.radians(a))) * s
                x -= w * s / 2 * math.cos(math.radians(a))
                y -= w * s / 2 * math.sin(math.radians(a))
                d.ellipse([x - w * s / 2, y - w * s / 2, x + w * s / 2, y + w * s / 2], fill=farbe)
        elif art == "rechteck":
            _, x0, y0, x1, y1, r, w = f
            box = [x0 * s, y0 * s, x1 * s, y1 * s]
            if w:
                d.rounded_rectangle(box, radius=r * s, outline=farbe, width=round(w * s))
            else:
                d.rounded_rectangle(box, radius=r * s, fill=farbe)

    for f in FORMEN[name]:
        form(f, 255)
    return img.resize((groesse, groesse), Image.LANCZOS) if ueberabtastung > 1 else img


def pil_zeichnen(bild, name: str, x: int, y: int, groesse: int, farbe):
    """Piktogramm in ein PIL-Bild (RGB) setzen; ``farbe`` als (r, g, b). Linke obere Ecke x, y."""
    if name in FORMEN:
        bild.paste(farbe, (int(x), int(y)), maske(name, int(groesse)))


# ------------------------------------------------------------------ Qt (Touch-Display)
def qt_bild(name: str, groesse: int, farbe):
    """``QImage`` (transparent) mit dem Piktogramm; farbe als ``QColor`` oder ``'#rrggbb'``."""
    from PyQt6.QtCore import QPointF, QRectF, Qt
    from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen
    img = QImage(groesse, groesse, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    if name not in FORMEN:
        return img
    farbe = QColor(farbe)
    s = groesse / 100.0
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    def form(f, loch=False):
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear if loch
                             else QPainter.CompositionMode.CompositionMode_SourceOver)
        art = f[0]
        if art == "loch":
            return form(f[1], True)
        stift = lambda w: QPen(farbe, w * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,  # noqa: E731
                               Qt.PenJoinStyle.RoundJoin)
        if art == "linie":
            pfad = QPainterPath(QPointF(f[1][0][0] * s, f[1][0][1] * s))
            for q in f[1][1:]:
                pfad.lineTo(q[0] * s, q[1] * s)
            if len(f) > 3 and f[3]:
                pfad.closeSubpath()
            p.setPen(stift(f[2]))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(pfad)
        elif art == "flaeche":
            pfad = QPainterPath(QPointF(f[1][0][0] * s, f[1][0][1] * s))
            for q in f[1][1:]:
                pfad.lineTo(q[0] * s, q[1] * s)
            pfad.closeSubpath()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(farbe)
            p.drawPath(pfad)
        elif art == "kreis":
            _, cx, cy, r, w = f
            rect = QRectF((cx - r) * s, (cy - r) * s, 2 * r * s, 2 * r * s)
            if w:
                rect.adjust(w * s / 2, w * s / 2, -w * s / 2, -w * s / 2)   # wie PIL: Linie innen
                p.setPen(stift(w))
                p.setBrush(Qt.BrushStyle.NoBrush)
            else:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(farbe)
            p.drawEllipse(rect)
        elif art == "bogen":
            _, cx, cy, r, a0, a1, w = f
            r2 = r - w / 2
            p.setPen(stift(w))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF((cx - r2) * s, (cy - r2) * s, 2 * r2 * s, 2 * r2 * s), int(-a0 * 16), int(-(a1 - a0) * 16))
        elif art == "rechteck":
            _, x0, y0, x1, y1, r, w = f
            rect = QRectF(x0 * s, y0 * s, (x1 - x0) * s, (y1 - y0) * s)
            if w:
                rect.adjust(w * s / 2, w * s / 2, -w * s / 2, -w * s / 2)
                p.setPen(stift(w))
                p.setBrush(Qt.BrushStyle.NoBrush)
            else:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(farbe)
            p.drawRoundedRect(rect, r * s, r * s)

    for f in FORMEN[name]:
        form(f)
    p.end()
    return img


# ------------------------------------------------------------------ SVG (Anleitung)
def svg(name: str, groesse: int = 96, farbe: str = "currentColor") -> str:
    """Piktogramm als eigenständiges ``<svg>`` (für die HTML-Nachbildungen in der Anleitung)."""
    import math
    teile, loecher = [], []

    def pfad(f):
        art = f[0]
        if art == "linie":
            d = "M" + " L".join(f"{x},{y}" for x, y in f[1]) + (" Z" if len(f) > 3 and f[3] else "")
            return f'<path d="{d}" fill="none" stroke-width="{f[2]}" stroke-linecap="round" stroke-linejoin="round"/>'
        if art == "flaeche":
            return f'<polygon points="{" ".join(f"{x},{y}" for x, y in f[1])}"/>'
        if art == "kreis":
            _, cx, cy, r, w = f
            if w:
                return f'<circle cx="{cx}" cy="{cy}" r="{r - w / 2}" fill="none" stroke-width="{w}"/>'
            return f'<circle cx="{cx}" cy="{cy}" r="{r}"/>'
        if art == "bogen":
            _, cx, cy, r, a0, a1, w = f
            r2 = r - w / 2
            x0, y0 = cx + r2 * math.cos(math.radians(a0)), cy + r2 * math.sin(math.radians(a0))
            x1, y1 = cx + r2 * math.cos(math.radians(a1)), cy + r2 * math.sin(math.radians(a1))
            gross = 1 if (a1 - a0) % 360 > 180 else 0
            return (f'<path d="M{x0:.2f},{y0:.2f} A{r2},{r2} 0 {gross} 1 {x1:.2f},{y1:.2f}" fill="none" '
                    f'stroke-width="{w}" stroke-linecap="round"/>')
        if art == "rechteck":
            _, x0, y0, x1, y1, r, w = f
            if w:
                return (f'<rect x="{x0 + w / 2}" y="{y0 + w / 2}" width="{x1 - x0 - w}" height="{y1 - y0 - w}" '
                        f'rx="{r}" fill="none" stroke-width="{w}"/>')
            return f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="{r}"/>'
        return ""

    for f in FORMEN.get(name, []):
        if f[0] == "loch":
            loecher.append(pfad(f[1]).replace("/>", ' fill="black" stroke="black"/>', 1)
                           if f[1][0] in ("kreis", "flaeche", "rechteck") and "fill=\"none\"" not in pfad(f[1])
                           else pfad(f[1]).replace('fill="none"', 'fill="none" stroke="black"'))
        else:
            teile.append(pfad(f))
    mid = f"p_{name}"
    maske_svg = (f'<mask id="{mid}"><rect width="100" height="100" fill="white"/>{"".join(loecher)}</mask>'
                 if loecher else "")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="{groesse}" height="{groesse}">'
            f'{maske_svg}<g fill="{farbe}" stroke="{farbe}"{f" mask=\"url(#{mid})\"" if loecher else ""}>'
            f'{"".join(teile)}</g></svg>')


# ------------------------------------------------------------------ ESP32 (1-Bit-Bitmaps)
ESP32_GROESSE = 64


def bitmap(name: str, groesse: int = ESP32_GROESSE) -> bytes:
    """1-Bit-Bitmap im Format von ``Adafruit_GFX::drawBitmap``: Zeile für Zeile, höchstwertiges Bit links,
    jede Zeile auf ganze Bytes aufgefüllt.

    """
    m = maske(name, groesse)
    px = m.load()
    out = bytearray()
    for y in range(groesse):
        for bx in range(0, groesse, 8):
            b = 0
            for k in range(8):
                if bx + k < groesse and px[bx + k, y] >= 128:
                    b |= 0x80 >> k
            out.append(b)
    return bytes(out)


def esp32_header() -> str:
    """Inhalt von ``client_esp32/tapgrid_esp32/piktogramme.h`` (Bitmaps für das Farbdisplay)."""
    g = ESP32_GROESSE
    zeilen = [
        "// Piktogramme der Terminal-Meldungen – erzeugt von terminal/piktogramme.py, nicht von Hand ändern:",
        "//   python3 -m terminal.piktogramme > client_esp32/tapgrid_esp32/piktogramme.h",
        "#pragma once",
        "#include <Arduino.h>",
        "",
        f"// Farbdisplay: {g} x {g} Punkte, 1 Bit je Punkt, für tft.drawBitmap(x, y, PIKTO_..., {g}, {g}, farbe)",
        f"static const int PIKTO_GROESSE = {g};",
    ]
    for name in NAMEN:
        daten = bitmap(name)
        zeilen.append(f"static const uint8_t PIKTO_{name.upper()}[] PROGMEM = {{")
        for i in range(0, len(daten), 16):
            zeilen.append("  " + ", ".join(f"0x{b:02X}" for b in daten[i:i + 16]) + ",")
        zeilen.append("};")
    return "\n".join(zeilen) + "\n"


if __name__ == "__main__":
    import sys
    sys.stdout.write(esp32_header())
