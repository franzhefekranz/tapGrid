# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Gemeinsame Farben aller Terminal-Anzeigen – an einer Stelle, damit alle gleich aussehen.

Benutzt von:

* ``terminal/terminal.py``   Touch-Display (Qt-Stylesheet)
* ``terminal/st7789.py``     Farbdisplay am Pi
* ``client_esp32/…ino``      Farbdisplay am ESP32 – dort als RGB565-Konstanten ``F_…``;
                             ``tests/test_alles.py`` prüft, dass sie mit dieser Tabelle übereinstimmen
* ``tools/screenshots.py``   Nachbildungen des Terminals für die Anleitung

Bedeutung der Meldungsfarben (auch in den Anleitungen beschrieben): grün = Kommen, blau = Gehen,
gelb = Hinweis (schon gebucht), orange = offline gespeichert, rot = Fehler. Die grüne und rote
LED am Gehäuse passen dazu.
"""

# Meldungen: Art -> (Hintergrund, Schrift)
MELDUNG = {
    "kommen": ("#1a7f37", "#ffffff"),
    "gehen": ("#1d4ed8", "#ffffff"),
    "info": ("#eab308", "#111827"),       # gelb mit dunkler Schrift (weiß wäre schlecht lesbar)
    "offline": ("#ea580c", "#ffffff"),
    "fehler": ("#b42318", "#ffffff"),
}

# Ruhebildschirm
RUHE = {
    "hintergrund": "#10161d",
    "schrift": "#e8edf2",       # Uhr
    "kopf": "#8fa1b3",          # Firma / Terminalname
    "datum": "#b9c6d3",
    "status": "#6f8193",        # Statuszeile (nur Touch)
    "akzent": "#1f6feb",        # Feld „Karte vorhalten“ (weiße Schrift darauf)
    "symbol": "#58a6ff",        # Kartensymbol auf dunklem Grund
}


def rgb(hexfarbe: str):
    """``'#1a7f37'`` -> ``(26, 127, 55)``."""
    h = hexfarbe.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb565(hexfarbe: str) -> int:
    """16-Bit-Farbe für ST7789 (5 Bit Rot, 6 Bit Grün, 5 Bit Blau), wie sie die ESP32-Firmware benutzt."""
    r, g, b = rgb(hexfarbe)
    return (r >> 3) << 11 | (g >> 2) << 5 | (b >> 3)


def esp32_konstanten() -> dict:
    """Erwartete Werte der Konstanten ``F_…`` in der ESP32-Firmware."""
    return {
        "F_RUHE": rgb565(RUHE["hintergrund"]), "F_SCHRIFT": rgb565(RUHE["schrift"]),
        "F_KOPF": rgb565(RUHE["kopf"]), "F_DATUM": rgb565(RUHE["datum"]),
        "F_AKZENT": rgb565(RUHE["akzent"]), "F_SYMBOL": rgb565(RUHE["symbol"]),
        "F_KOMMEN": rgb565(MELDUNG["kommen"][0]), "F_GEHEN": rgb565(MELDUNG["gehen"][0]),
        "F_INFO": rgb565(MELDUNG["info"][0]), "F_INFO_SCHRIFT": rgb565(MELDUNG["info"][1]),
        "F_OFFLINE": rgb565(MELDUNG["offline"][0]), "F_FEHLER": rgb565(MELDUNG["fehler"][0]),
        "F_WEISS": 0xFFFF,
    }


if __name__ == "__main__":      # Konstanten für die Firmware ausgeben
    for name, wert in esp32_konstanten().items():
        print(f"{name} = 0x{wert:04X}")
