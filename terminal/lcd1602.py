# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Treiber für LCD 1602 (HD44780) mit I²C-Adapter PCF8574 (Adresse meist 0x27, sonst 0x3F).

Benötigt ``python3-smbus`` (oder ``smbus2``). I²C aktivieren: ``sudo raspi-config nonint do_i2c 0``,
Adresse finden: ``i2cdetect -y 1``.

Der PCF8574 ist ein 8-Bit-Portexpander; er setzt jedes über I²C geschriebene Byte auf seine
Ausgänge P0–P7. Belegung auf den üblichen Adapterplatinen: P0 = RS (Befehl/Daten), P1 = RW
(immer 0, nur schreiben), P2 = E (Übernahmeimpuls), P3 = Hintergrundlicht, P4–P7 = D4–D7.
Das Display läuft deshalb im 4-Bit-Modus: Jedes Byte wird als zwei Halbbytes (Nibbles) mit je
einem E-Impuls übertragen.

Umlaute: Der Zeichensatz-ROM A00 der meisten Displays enthält ä, ö, ü, ß an festen Stellen
(Großbuchstaben werden als Kleinbuchstaben gezeigt). Andere Zeichen werden ohne Akzent
dargestellt (é → e), Unbekanntes als ``?``.
"""
import threading
import time
import unicodedata

# Bits am PCF8574: P0=RS, P1=RW, P2=E, P3=Hintergrundlicht, P4-P7=D4-D7
RS, EN, BL = 0x01, 0x04, 0x08
# Umlaute im HD44780-Zeichensatz (ROM A00)
UMLAUTE = {"ä": 0xE1, "ö": 0xEF, "ü": 0xF5, "ß": 0xE2, "Ä": 0xE1, "Ö": 0xEF, "Ü": 0xF5, "°": 0xDF,
           "·": 0xA5, "→": 0x7E, "←": 0x7F}


class LCD1602:
    """LCD 1602 an einem I²C-Bus. Alle Schreibzugriffe sind über eine Sperre geschützt, weil Meldung und Uhrzeit aus
    verschiedenen Threads kommen können.

    """
    def __init__(self, bus=1, adresse=0x27, spalten=16):
        try:
            from smbus2 import SMBus
        except ImportError:
            from smbus import SMBus
        self.bus = SMBus(bus)
        self.adr = adresse
        self.spalten = spalten
        self.licht = BL
        self._lock = threading.Lock()
        self._init()

    def _schreib(self, wert):
        """Ein Byte an den PCF8574 senden (Hintergrundlicht-Bit wird immer mitgesetzt)."""
        self.bus.write_byte(self.adr, wert | self.licht)

    def _puls(self, wert):
        """Byte anlegen und mit einem E-Impuls (High → Low) ins Display übernehmen."""
        self._schreib(wert | EN)
        time.sleep(0.0005)
        self._schreib(wert & ~EN)
        time.sleep(0.0001)

    def _nibble(self, wert, rs):
        """Oberes Halbbyte von ``wert`` übertragen; rs = 1 für Daten, 0 für Befehle."""
        self._puls((wert & 0xF0) | rs)

    def _byte(self, wert, rs=0):
        """Ganzes Byte als zwei Halbbytes übertragen (erst oben, dann unten)."""
        self._nibble(wert, rs)
        self._nibble(wert << 4, rs)

    def _init(self):
        """Initialisierung nach HD44780-Datenblatt: dreimal 8-Bit-Modus, dann 4-Bit-Modus, danach 2 Zeilen, Display
        an/Cursor aus, Schreibrichtung rechts, löschen.

        Die dreifache Wiederholung bringt das Display aus jedem Zustand (auch halb initialisiert nach
        einem Neustart des Programms) sicher in einen definierten Modus.
        """
        time.sleep(0.05)
        for _ in range(3):
            self._nibble(0x30, 0)
            time.sleep(0.005)
        self._nibble(0x20, 0)          # 4-Bit-Modus
        for cmd in (0x28, 0x0C, 0x06, 0x01):   # 2 Zeilen, Display an, Cursor aus, löschen
            self._byte(cmd)
            time.sleep(0.002)

    def _kodiere(self, text):
        """Text in Zeichencodes des Displays übersetzen (Umlaute, Akzente, Unbekanntes als ``?``)."""
        out = []
        for ch in text:
            if ch in UMLAUTE:
                out.append(UMLAUTE[ch])
            elif 32 <= ord(ch) < 127:
                out.append(ord(ch))
            else:
                # andere Sprachen: Akzente entfernen (é -> e, ñ -> n), sonst '?'
                basis = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode()
                out.append(ord(basis[0]) if basis and 32 <= ord(basis[0]) < 127 else ord("?"))
        return out

    def zeigen(self, zeile1="", zeile2=""):
        """Beide Zeilen schreiben (abgeschnitten bzw. mit Leerzeichen aufgefüllt)."""
        with self._lock:
            for nr, text in ((0, zeile1), (1, zeile2)):
                self._byte(0x80 | (0x40 * nr))
                for b in self._kodiere(text[:self.spalten].ljust(self.spalten)):
                    self._byte(b, RS)

    def hintergrund(self, an=True):
        """Hintergrundlicht ein- oder ausschalten."""
        self.licht = BL if an else 0
        self._schreib(0)

    def schliessen(self):
        """Display leeren, Licht aus, I²C freigeben (Fehler beim Beenden werden ignoriert)."""
        try:
            self.zeigen("", "")
            self.hintergrund(False)
            self.bus.close()
        except Exception:
            pass
