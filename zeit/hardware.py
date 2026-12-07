# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Rückmeldung über Summer und LEDs am Raspberry Pi (gpiozero).

Jede Buchungsart hat ein eigenes Muster, damit man sie ohne Blick aufs Display erkennt:

=========  ===================  ======================
Art        Summer               LED
=========  ===================  ======================
Kommen     1 × kurz             grün 1,5 s
Gehen      2 × kurz             grün 2 × kurz
Hinweis    1 × sehr kurz        grün 3 × flackern
Fehler     1 × lang (0,5 s)     rot 1,5 s
=========  ===================  ======================

Alle Muster laufen im Hintergrund (``background=True``), das Terminal wartet also nicht darauf.
Ohne Pi, ohne gpiozero oder bei belegten Pins werden die Aufrufe still ignoriert – derselbe Code
läuft so auch auf dem PC. Eine GPIO-Nummer kleiner 0 schaltet das jeweilige Bauteil ab.
"""


class Rueckmeldung:
    """Summer und LEDs eines Terminals; die GPIO-Nummern kommen aus ``[hardware]`` der ``config.ini``."""
    def __init__(self, summer_gpio=18, gruen_gpio=23, rot_gpio=24):
        self.buzzer = self.gruen = self.rot = None
        try:
            from gpiozero import LED, Buzzer
            if summer_gpio >= 0:
                self.buzzer = Buzzer(summer_gpio)
            if gruen_gpio >= 0:
                self.gruen = LED(gruen_gpio)
            if rot_gpio >= 0:
                self.rot = LED(rot_gpio)
        except Exception as e:  # kein Pi oder GPIO belegt
            print("Hinweis: GPIO-Rückmeldung deaktiviert:", e)

    def _beep(self, on, off, n):
        """Summer ``n``-mal ``on`` Sekunden an, ``off`` Sekunden aus (im Hintergrund)."""
        if self.buzzer:
            self.buzzer.beep(on_time=on, off_time=off, n=n, background=True)

    def _blink(self, led, on, n):
        """LED ``n``-mal ``on`` Sekunden leuchten lassen (im Hintergrund); ``led=None`` wird ignoriert."""
        if led:
            led.blink(on_time=on, off_time=0.15, n=n, background=True)

    def kommen(self):
        """Muster für eine Kommen-Buchung."""
        self._beep(0.08, 0.08, 1)
        self._blink(self.gruen, 1.5, 1)

    def gehen(self):
        """Muster für eine Gehen-Buchung."""
        self._beep(0.08, 0.08, 2)
        self._blink(self.gruen, 0.4, 2)

    def hinweis(self):
        """Muster für Hinweise (schon gebucht, offline gespeichert)."""
        self._beep(0.05, 0.1, 1)
        self._blink(self.gruen, 0.2, 3)

    def fehler(self):
        """Muster für Fehler (unbekannte oder gesperrte Karte, Server-Fehler)."""
        self._beep(0.5, 0.1, 1)
        self._blink(self.rot, 1.5, 1)

    def bereit(self, an=True):
        """Grüne LED dauerhaft an (bereit) oder aus."""
        if self.gruen:
            (self.gruen.on if an else self.gruen.off)()
