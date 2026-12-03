# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Rückmeldung über Summer und LEDs (gpiozero). Ohne Pi/gpiozero werden die Aufrufe ignoriert."""


class Rueckmeldung:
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
        if self.buzzer:
            self.buzzer.beep(on_time=on, off_time=off, n=n, background=True)

    def _blink(self, led, on, n):
        if led:
            led.blink(on_time=on, off_time=0.15, n=n, background=True)

    def kommen(self):
        self._beep(0.08, 0.08, 1)
        self._blink(self.gruen, 1.5, 1)

    def gehen(self):
        self._beep(0.08, 0.08, 2)
        self._blink(self.gruen, 0.4, 2)

    def hinweis(self):
        self._beep(0.05, 0.1, 1)
        self._blink(self.gruen, 0.2, 3)

    def fehler(self):
        self._beep(0.5, 0.1, 1)
        self._blink(self.rot, 1.5, 1)

    def bereit(self, an=True):
        if self.gruen:
            (self.gruen.on if an else self.gruen.off)()
