#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Erzeugt client_esp32/tapgrid_esp32/texte.h aus i18n/texte.csv (alle Sprachen).

    python3 tools/esp32_texte.py

Der ESP32 kann die CSV nicht selbst lesen; deshalb landen die LCD-Texte, Wochentage und das
Datumsformat als C-Strings in der Firmware. Umlaute werden in den Zeichensatz des HD44780 (LCD 1602)
übersetzt, Akzente anderer Sprachen entfernt. Platzhalter {zeit}, {wert}, {n} werden zu %s.
Nach jeder Änderung an den Texten neu erzeugen und die Firmware neu hochladen.
"""
import re
import sys
import unicodedata
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from zeit import i18n   # noqa: E402

ZIEL = WURZEL / "client_esp32" / "tapgrid_esp32" / "texte.h"
UMLAUTE = {"ä": 0xE1, "ö": 0xEF, "ü": 0xF5, "ß": 0xE2, "Ä": 0xE1, "Ö": 0xEF, "Ü": 0xF5, "°": 0xDF}
FELDER = [  # (C-Name, Schlüssel)
    ("karte_vorhalten", "lcd.karte_vorhalten"), ("server_offline", "lcd.server_offline"),
    ("server_offline_kurz", "lcd.server_offline_kurz"), ("karte_unbekannt", "lcd.karte_unbekannt"),
    ("karte_gesperrt", "lcd.karte_gesperrt"), ("verwaltung", "lcd.verwaltung"),
    ("schon_gebucht", "lcd.schon_gebucht"), ("gespeichert", "lcd.gespeichert"), ("typ_in", "lcd.typ.in"),
    ("typ_out", "lcd.typ.out"), ("heute", "lcd.heute"), ("saldo", "lcd.saldo"), ("fehler", "lcd.fehler"),
    ("startet", "lcd.startet"), ("wlan", "lcd.wlan"), ("wlan_fehlt", "lcd.wlan_fehlt"),
    ("zeit_fehlt", "lcd.zeit_fehlt"), ("puffer", "lcd.puffer"), ("datum_kurz", "format.datum_kurz"),
] + [(f"wt{i}", f"wt.kurz.{i}") for i in range(1, 8)]


def c_text(s: str) -> str:
    """Text als Inhalt eines C-Strings.

    Platzhalter → ``%s``, Umlaute als HD44780-Codes (``\\xE1``), Akzente entfernt,
    ``"`` und ``\\`` maskiert.
    """
    s = re.sub(r"\{[a-z_]+\}", "%s", s)
    out = []
    for ch in s:
        if ch in UMLAUTE:
            out.append(f'\\x{UMLAUTE[ch]:02X}""')          # "" trennt die Escape-Sequenz vom nächsten Zeichen
        elif 32 <= ord(ch) < 127:
            out.append({'"': '\\"', "\\": "\\\\"}.get(ch, ch))
        else:
            b = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode()
            out.append(b[:1] if b else "?")
    return '"' + "".join(out) + '"'


def main():
    """``texte.h`` neu schreiben: ``struct Texte`` mit einem Feld je Text, eine Konstante je Sprache und
    ``texte_fuer(code)``.

    """
    zeilen = ["// Automatisch erzeugt von tools/esp32_texte.py aus i18n/texte.csv – nicht von Hand bearbeiten.",
              "#pragma once", "", "struct Texte {"]
    zeilen += [f"  const char *{n};" for n, _ in FELDER]
    zeilen += ["};", ""]
    codes = list(i18n.sprachen())
    for code in codes:
        zeilen.append(f"static const Texte TEXTE_{code.upper().replace('-', '_')} = {{")
        zeilen += [f"  {c_text(i18n.t(k, code))},   // {k}" for _n, k in FELDER]
        zeilen += ["};", ""]
    zeilen.append("static const Texte *texte_fuer(const char *code) {")
    for code in codes:
        zeilen.append(f'  if (strncmp(code, "{code}", 2) == 0) return &TEXTE_{code.upper().replace("-", "_")};')
    zeilen += [f"  return &TEXTE_{codes[0].upper()};", "}", ""]
    ZIEL.write_text("\n".join(zeilen), encoding="utf-8")
    print(f"{ZIEL.relative_to(WURZEL)}: {len(codes)} Sprachen, {len(FELDER)} Texte")


if __name__ == "__main__":
    main()
