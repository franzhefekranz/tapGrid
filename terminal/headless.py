#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Terminal ohne Desktop: RC522 + LCD 1602 + LEDs + Summer. Läuft auch auf Raspberry Pi OS Lite
und auf kleinen Pis (Zero 2 W, 3), typischerweise als Client mit schreibgeschützter SD-Karte.

Start:  python3 -m terminal.headless        (als Dienst: systemd/tapgrid-terminal-lcd.service)
"""
import queue
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from terminal import kern          # noqa: E402
from zeit import config, i18n      # noqa: E402
from zeit.i18n import t            # noqa: E402
from zeit.hardware import Rueckmeldung   # noqa: E402


def main():
    cfg = config.load()
    hw = cfg["hardware"]
    rm = Rueckmeldung(int(hw["summer_gpio"]), int(hw["led_gruen_gpio"]), int(hw["led_rot_gpio"]))
    lcd = kern.lcd_erzeugen(cfg)
    if lcd is None:
        print(t("terminal.kein_lcd"))
    backend = kern.backend_erzeugen(cfg)
    kern.sprache_anwenden(cfg, backend.info().get("sprache"))
    karten = queue.Queue()
    status = {"text": ""}

    def zeige(z1, z2):
        if lcd:
            lcd.zeigen(z1, z2)

    leser = kern.Leser(cfg, karten.put, lambda t: status.update(text=t) or print(t))
    leser.start()
    lauf = {"an": True}
    signal.signal(signal.SIGTERM, lambda *_: lauf.update(an=False))

    zeige("tapGrid", t("lcd.startet"))
    seiten, seite_bis = [], 0.0
    while lauf["an"]:
        try:
            uid = karten.get(timeout=0.25)
        except queue.Empty:
            uid = None
        if uid:
            try:
                m = kern.meldung_aus_ergebnis(backend.stempeln(uid))
            except Exception as e:
                m = kern.Meldung("fehler", t("terminal.fehler"), "", str(e), [(t("lcd.fehler"), str(e)[:16])])
            {"kommen": rm.kommen, "gehen": rm.gehen, "info": rm.hinweis, "offline": rm.hinweis}.get(m.art, rm.fehler)()
            print(datetime.now().strftime("%H:%M:%S"), m.gross, m.titel)
            # Seiten nacheinander je 2,5 s anzeigen
            seiten = list(m.lcd) or [(m.gross[:16], m.titel[:16])]
            seite_bis = 0.0
        jetzt = time.monotonic()
        if seiten and jetzt >= seite_bis:
            z1, z2 = seiten.pop(0)
            zeige(z1, z2)
            seite_bis = jetzt + 2.5
        elif not seiten and jetzt >= seite_bis:
            n = datetime.now()
            info = backend.info()
            kern.sprache_anwenden(cfg, info.get("sprache"))
            zweite = kern.lcd_text(info.get("begruessung"))
            if not info.get("online", True):
                zweite = t("lcd.server_offline_kurz")
            zeige(kern._lcd_zeile(f"{i18n.wochentag(n.weekday())} {i18n.datum(n, 'datum_kurz')}", f"{n:%H:%M}"), zweite[:16])
            seite_bis = jetzt + 1.0
    leser.stop()
    if lcd:
        lcd.schliessen()
    backend.schliessen()


if __name__ == "__main__":
    main()
