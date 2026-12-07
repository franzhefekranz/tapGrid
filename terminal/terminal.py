#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""tapGrid-Terminal mit Touch-Display (Waveshare 4.3" DSI, 800×480) – PyQt6.

Funktioniert als lokales Terminal auf dem Server oder als Client (config.ini: [allgemein] modus = client).
Optional zusätzlich ein LCD 1602 ([terminal] lcd = ja).

Start:  python3 -m terminal.terminal         (aus dem Projektordner)
Test ohne Hardware:  [terminal] leser = tastatur  -> UID tippen + Enter
Beenden im Vollbild: 5× schnell oben links tippen, oder Strg+Q
"""
import os
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QKeySequence, QPixmap, QShortcut
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QStackedWidget, QVBoxLayout, QWidget

from terminal import farben, kern, piktogramme
from zeit import config, i18n
from zeit.i18n import t
from zeit.hardware import Rueckmeldung

# Farben aus terminal/farben.py – dieselben wie am Farbdisplay ST7789 (Pi und ESP32)
_R = farben.RUHE
STYLE = f"""
QWidget#root {{ background: {_R['hintergrund']}; }}
QLabel {{ color: {_R['schrift']}; }}
QLabel#kopf {{ color: {_R['kopf']}; font-size: 18px; }}
QLabel#uhr {{ font-size: 120px; font-weight: 300; color: {_R['schrift']}; }}
QLabel#datum {{ font-size: 28px; color: {_R['datum']}; }}
QLabel#hinweis {{ font-size: 26px; color: #ffffff; background: {_R['akzent']}; border-radius: 14px; padding: 12px 24px; }}
QLabel#status {{ font-size: 15px; color: {_R['status']}; }}
QLabel#m_titel {{ font-size: 36px; font-weight: 600; }}
QLabel#m_gross {{ font-size: 72px; font-weight: 700; }}
QLabel#m_text  {{ font-size: 26px; }}
""" + "".join(
    f"QWidget#meldung_{art} {{ background: {hg}; }}\nQWidget#meldung_{art} QLabel {{ color: {schrift}; }}\n"
    for art, (hg, schrift) in farben.MELDUNG.items())


class Bruecke(QObject):
    """Leser-Thread -> Qt-Hauptthread."""
    karte = pyqtSignal(str)
    status = pyqtSignal(str)


class Terminal(QWidget):
    """Hauptfenster des Touch-Terminals mit zwei Seiten in einem ``QStackedWidget``.

    Seite 0 (Ruhe): Firma, Terminalname, große Uhr mit Sekunden, Datum, Hinweis „Karte vorhalten“
    (bzw. eigene Begrüßung) und Statuszeile (Leser, Verbindung, Puffer).
    Seite 1 (Meldung): farbiger Hintergrund je Art mit Titel, großer Zeile und Text; nach
    ``dauer_ms`` oder bei Antippen zurück zur Ruheseite.

    Der Kartenleser läuft in einem eigenen Thread und meldet Karten über die Qt-Signale der
    :class:`Bruecke`, damit die Oberfläche nur im Qt-Hauptthread verändert wird.
    """
    def __init__(self):
        super().__init__()
        self.cfg = config.load()
        tc = self.cfg["terminal"]
        self.backend = kern.backend_erzeugen(self.cfg)
        kern.sprache_anwenden(self.cfg, self.backend.info().get("sprache"))
        self.lcd = kern.lcd_erzeugen(self.cfg)
        self.lcd_seiten = []
        hw = self.cfg["hardware"]
        self.rm = Rueckmeldung(int(hw["summer_gpio"]), int(hw["led_gruen_gpio"]), int(hw["led_rot_gpio"]))
        self.tastatur_puffer = ""
        self.ecke_klicks = []
        self.leser_status = ""

        self.setObjectName("root")
        self.setStyleSheet(STYLE)
        self.setWindowTitle("tapGrid")
        self.resize(800, 480)
        self.stack = QStackedWidget(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.stack)
        self.stack.addWidget(self._startseite(tc["name"]))
        self.meldung = QWidget()
        self.stack.addWidget(self.meldung)
        self._meldung_aufbauen()

        QTimer(self, timeout=self._tick, interval=250).start()
        QTimer(self, timeout=self._lcd_tick, interval=500).start()
        self.zurueck_timer = QTimer(self, singleShot=True, timeout=lambda: self.stack.setCurrentIndex(0))
        QShortcut(QKeySequence("Ctrl+Q"), self, activated=self.close)
        self._tick()

        self.bruecke = Bruecke()
        self.bruecke.karte.connect(self.karte_gelesen)
        self.bruecke.status.connect(self._leser_status)
        self.leser = None
        if tc["leser"] in ("rc522", "pcsc"):
            self.leser = kern.Leser(self.cfg, self.bruecke.karte.emit, self.bruecke.status.emit)
            self.leser.start()
        elif tc["leser"] == "tastatur":
            self.leser_status = t("terminal.tastatur_leser")

    # ------------------------------------------------------------------ Aufbau
    def _startseite(self, name):
        """Ruheseite aufbauen; ``name`` ist der Terminalname aus der ``config.ini``."""
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(24, 14, 24, 14)
        kopf = QHBoxLayout()
        self.firma = QLabel("", objectName="kopf")
        kopf.addWidget(self.firma)
        kopf.addStretch()
        kopf.addWidget(QLabel(f"{name}  ·  tapGrid", objectName="kopf"))
        v.addLayout(kopf)
        v.addStretch()
        self.uhr = QLabel("--:--", objectName="uhr", alignment=Qt.AlignmentFlag.AlignCenter)
        self.datum = QLabel("", objectName="datum", alignment=Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.uhr)
        v.addWidget(self.datum)
        v.addStretch()
        h = QHBoxLayout()
        h.addStretch()
        self.hinweis = QLabel("", objectName="hinweis")
        h.addWidget(self.hinweis)
        h.addStretch()
        v.addLayout(h)
        self.status = QLabel("", objectName="status", alignment=Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.status)
        return w

    def _meldung_aufbauen(self):
        """Meldungsseite aufbauen (drei zentrierte Zeilen); die Farbe kommt über den Objektnamen aus ``STYLE``."""
        self.meldung.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        v = QVBoxLayout(self.meldung)
        v.setContentsMargins(30, 30, 30, 30)
        c = Qt.AlignmentFlag.AlignCenter
        self.m_bild = QLabel(alignment=c)          # Piktogramm (terminal/piktogramme.py)
        self.m_titel = QLabel(objectName="m_titel", alignment=c)
        self.m_gross = QLabel(objectName="m_gross", alignment=c)
        self.m_text = QLabel(objectName="m_text", alignment=c, wordWrap=True)
        v.addStretch()
        for wdg in (self.m_bild, self.m_titel, self.m_gross, self.m_text):
            v.addWidget(wdg)
        v.addStretch()

    def _zeige(self, m: kern.Meldung):
        """Meldung anzeigen: Farbe über den Objektnamen ``meldung_<art>`` (Stylesheet neu anwenden), Texte setzen,
        Rückkehr-Timer starten und ggf. die LCD-Seiten einplanen.

        """
        self.meldung.setObjectName("meldung_" + m.art)
        self.meldung.style().unpolish(self.meldung)
        self.meldung.style().polish(self.meldung)
        name = piktogramme.fuer_meldung(m.art, m.gross)
        schrift = farben.MELDUNG.get(m.art, ("", "#ffffff"))[1]
        self.m_bild.setPixmap(QPixmap.fromImage(piktogramme.qt_bild(name, 150, schrift)) if name else QPixmap())
        self.m_bild.setVisible(bool(name))
        self.m_titel.setText(m.titel)
        self.m_gross.setText(m.gross)
        self.m_gross.setVisible(not (name and m.gross.strip() in ("✖", "⚠", "?")))   # Piktogramm statt Fehlerzeichen
        self.m_text.setText(m.text)
        self.stack.setCurrentIndex(1)
        self.zurueck_timer.start(m.dauer_ms)
        self.lcd_seiten = [(s, time.monotonic() + 2.5 * (i + 1)) for i, s in enumerate(m.lcd)]
        if self.lcd and self.lcd_seiten:
            self.lcd.zeigen(*self.lcd_seiten[0][0])

    def _leser_status(self, text):
        """Statustext des Lesers merken (wird mit der nächsten Sekunde angezeigt)."""
        self.leser_status = text

    def _tick(self):
        """Alle 250 ms die Uhr aktualisieren; einmal pro Sekunde zusätzlich Firma, Begrüßung, Sprache und Statuszeile
        vom Backend holen.

        """
        n = datetime.now()
        self.uhr.setText(n.strftime("%H:%M:%S"))
        self.datum.setText(f"{i18n.wochentag(n.weekday(), lang=True)}, {i18n.datum(n)}")
        if n.microsecond < 260000:          # einmal pro Sekunde reicht
            info = self.backend.info()
            kern.sprache_anwenden(self.cfg, info.get("sprache"))
            self.firma.setText(info.get("firma", ""))
            self.hinweis.setText("▼  " + (info.get("begruessung") or t("terminal.karte_vorhalten")) + "  ▼")
            self.status.setText(" · ".join(x for x in (self.leser_status, self.backend.status()) if x))

    def _lcd_tick(self):
        """Alle 500 ms das optionale LCD 1602 bedienen: offene Meldungsseiten weiterschalten, sonst Datum, Uhrzeit und
        „Karte vorhalten“/„Server offline“.

        """
        if not self.lcd:
            return
        jetzt = time.monotonic()
        while self.lcd_seiten and self.lcd_seiten[0][1] <= jetzt:
            self.lcd_seiten.pop(0)
            if self.lcd_seiten:
                self.lcd.zeigen(*self.lcd_seiten[0][0])
        if not self.lcd_seiten:
            n = datetime.now()
            online = self.backend.info().get("online", True)
            self.lcd.zeigen(kern._lcd_zeile(i18n.datum(n, "datum_kurz"), f"{n:%H:%M}"),
                            t("lcd.karte_vorhalten") if online else t("lcd.server_offline_kurz"))

    # ------------------------------------------------------------------ Buchung
    def karte_gelesen(self, uid):
        """Karte buchen (läuft im Qt-Hauptthread), Rückmeldung über Summer/LEDs und Meldung anzeigen. Fehler werden
        als Fehlermeldung angezeigt.

        """
        try:
            m = kern.meldung_aus_ergebnis(self.backend.stempeln(uid))
        except Exception as e:
            m = kern.Meldung("fehler", t("terminal.fehler"), "⚠", t("terminal.buchung_nicht_moeglich", fehler=e),
                             [(t("lcd.fehler"), str(e)[:16])])
        {"kommen": self.rm.kommen, "gehen": self.rm.gehen, "info": self.rm.hinweis,
         "offline": self.rm.hinweis}.get(m.art, self.rm.fehler)()
        self._zeige(m)

    # ------------------------------------------------------------------ Eingaben
    def keyPressEvent(self, ev):
        """Bei ``leser = tastatur``: Zeichen sammeln und bei Enter als Kartennummer buchen.

        USB-Leser mit Tastatur-Emulation „tippen“ die Nummer und drücken Enter; dasselbe geht zum
        Testen von Hand.
        """
        if self.cfg["terminal"]["leser"] != "tastatur":
            return super().keyPressEvent(ev)
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.tastatur_puffer:
                self.karte_gelesen(self.tastatur_puffer)
            self.tastatur_puffer = ""
        elif ev.text() and ev.text().isalnum():
            self.tastatur_puffer += ev.text()

    def mousePressEvent(self, ev):
        """Fünfmal in 3 s oben links tippen beendet das Programm (Wartung im Vollbild); sonst schließt ein Tippen die
        Meldung.

        """
        p = ev.position()
        if p.x() < 80 and p.y() < 80:
            jetzt = time.monotonic()
            self.ecke_klicks = [t for t in self.ecke_klicks if jetzt - t < 3] + [jetzt]
            if len(self.ecke_klicks) >= 5:
                self.close()
        elif self.stack.currentIndex() == 1:
            self.stack.setCurrentIndex(0)

    def closeEvent(self, ev):
        """Beim Schließen Leser-Thread anhalten, LCD und Backend schließen."""
        if self.leser:
            self.leser.stop()
        if self.lcd:
            self.lcd.schliessen()
        self.backend.schliessen()
        super().closeEvent(ev)


def main():
    """Programmstart: prüfen, ob es überhaupt einen Bildschirm gibt, Qt ohne Desktop einrichten
    (``terminal.anzeige``), Fenster im Vollbild zeigen.

    Ohne Bildschirm wird mit einem Hinweis beendet statt mit einer unverständlichen Qt-Fehlermeldung
    – steht in der ``config.ini`` ein LCD oder Farbdisplay, wird auf ``terminal.headless`` verwiesen.
    """
    from terminal import anzeige
    tc = config.load()["terminal"]
    ohne_desktop = sys.platform.startswith("linux") and not (
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY") or os.environ.get("QT_QPA_PLATFORM"))
    if ohne_desktop and not anzeige.bildschirm_da():
        hinweis = ("Kein Bildschirm angeschlossen (kein DSI/HDMI erkannt, kein /dev/fb0).\n"
                   "LCD 1602 ohne Touch-Display:  python3 -m terminal.headless")
        if tc.get("anzeige") in ("lcd1602", "st7789"):
            hinweis = (f"In der config.ini steht anzeige = {tc.get('anzeige')} – dafür:  "
                       "python3 -m terminal.headless")
        sys.exit(hinweis)
    plattform = anzeige.einrichten(tc)   # ohne Desktop: Qt direkt aufs Display
    if plattform:
        print(f"Anzeige ohne Desktop: {plattform}", file=sys.stderr)
    app = QApplication(sys.argv)
    app.setFont(QFont("DejaVu Sans", 12))
    w = Terminal()
    tc = w.cfg["terminal"]
    if not config.ja(tc["mauszeiger"]):
        app.setOverrideCursor(Qt.CursorShape.BlankCursor)
    if config.ja(tc["vollbild"]):
        w.showFullScreen()
    else:
        w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
