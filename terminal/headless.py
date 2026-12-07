#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Terminal ohne Desktop: RC522 + LEDs + Summer + LCD 1602 oder Farbdisplay ST7789.

Läuft auf Raspberry Pi OS Lite und auch auf kleinen Pis (Zero 2 W, 3), typischerweise als Client mit
schreibgeschützter SD-Karte. Welche Anzeige benutzt wird, steht in der config.ini:

    [terminal] anzeige = lcd1602   zwei Zeilen à 16 Zeichen, Meldungen als Seiten nacheinander
    [terminal] anzeige = st7789    Farbdisplay 240 × 280: große Uhr, farbige Buchungsbildschirme

Ablauf: Ein eigener Thread (kern.Leser) fragt den Kartenleser ab und legt erkannte Karten in eine
Warteschlange. Die Hauptschleife holt sie dort ab, bucht über das Backend (lokal oder beim Server),
gibt Rückmeldung über LEDs/Summer und Anzeige und zeigt dazwischen Uhrzeit und Begrüßung.

Start:  python3 -m terminal.headless        (als Dienst: tapgrid-terminal-lcd.service)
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
    """Hauptprogramm des Terminals ohne Desktop; läuft, bis der Dienst SIGTERM schickt.

    Die Hauptschleife wartet höchstens 0,25 s auf eine Karte aus der Warteschlange, damit die
    Uhrzeit trotzdem jede Sekunde aktualisiert wird. Zustände:

    * **Karte da:** buchen, Summer/LEDs, Meldung anzeigen. Beim LCD werden die Seiten der Meldung
      je 2,5 s nacheinander gezeigt, beim Farbdisplay ein Bildschirm für die Meldungsdauer (max. 6 s).
    * **keine Meldung offen:** Ruheanzeige mit Wochentag, Datum, Uhrzeit und Begrüßung bzw.
      „Server offline“. Die Sprache wird dabei jedes Mal neu angewendet, weil sie sich am Server
      ändern kann.

    Ein Fehler beim Buchen (z. B. Datenbank gesperrt) wird als Fehlermeldung angezeigt; das Terminal
    läuft weiter.
    """
    cfg = config.load()
    hw = cfg["hardware"]
    rm = Rueckmeldung(int(hw["summer_gpio"]), int(hw["led_gruen_gpio"]), int(hw["led_rot_gpio"]))
    farbe = kern.farbanzeige_erzeugen(cfg)          # Farbdisplay ST7789 (anzeige = st7789)
    lcd = None if farbe else kern.lcd_erzeugen(cfg)  # sonst LCD 1602 (anzeige = lcd1602)
    if lcd is None and farbe is None:
        print(t("terminal.kein_lcd"))
    backend = kern.backend_erzeugen(cfg)
    kern.sprache_anwenden(cfg, backend.info().get("sprache"))
    karten = queue.Queue()
    status = {"text": ""}

    def zeige(z1, z2):
        """Zwei Zeilen Text – beim LCD direkt, beim Farbdisplay als einfacher Textbildschirm."""
        if lcd:
            lcd.zeigen(z1, z2)
        elif farbe:
            farbe.text(z1, z2)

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
            if farbe:
                # Farbdisplay: ein Bildschirm mit allem, so lange wie die Meldung dauert (höchstens 6 s)
                farbe.meldung(m)
                seiten, seite_bis = [], time.monotonic() + min(m.dauer_ms, 6000) / 1000
                continue
            # LCD: Seiten nacheinander je 2,5 s anzeigen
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
            if farbe:
                # Ruhebildschirm; wird nur neu übertragen, wenn sich etwas ändert (z. B. jede Minute)
                farbe.ruhe(n, f"{i18n.wochentag(n.weekday())} {i18n.datum(n, 'datum_kurz')}",
                           info.get("begruessung") or t("lcd.karte_vorhalten"), info.get("online", True),
                           cfg["terminal"].get("name") or info.get("firma") or "tapGrid")
            else:
                zeige(kern._lcd_zeile(f"{i18n.wochentag(n.weekday())} {i18n.datum(n, 'datum_kurz')}", f"{n:%H:%M}"),
                      zweite[:16])
            seite_bis = jetzt + 1.0
    leser.stop()
    for a in (lcd, farbe):
        if a:
            a.schliessen()
    backend.schliessen()


if __name__ == "__main__":
    main()
