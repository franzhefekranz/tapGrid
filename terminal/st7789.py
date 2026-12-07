# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Farbdisplay mit Controller ST7789 an SPI (z. B. 1,69" IPS, 240 × 280 Pixel, ohne Touch).

Ersetzt am Terminal ohne Desktop (terminal/headless.py) das LCD 1602: große Uhr im Ruhezustand,
bei einer Buchung ein farbiger Bildschirm (grün Kommen, blau Gehen, gelb Hinweis, rot Fehler).

Aufbau in zwei Schichten:

* ``ST7789``       – reiner Hardware-Treiber: SPI-Befehle, Fenster setzen, Bild übertragen.
* ``Farbanzeige``  – zeichnet die Bildschirme mit Pillow (PIL) und schickt sie an den Treiber.
                     Die Zeichenfunktionen ``bild_ruhe`` und ``bild_meldung`` brauchen keine Hardware;
                     sie erzeugen auch die Vorschaubilder für die Anleitung.

Anschluss am Raspberry Pi (SPI0 wird mit dem RC522 geteilt, das Display nimmt die zweite
Chip-Select-Leitung CE1):

    Display  Pi-Pin  GPIO   Bedeutung
    VCC      1       3,3 V  Versorgung (nicht 5 V)
    GND      6       –      Masse
    SCL      23      11     SPI-Takt (gemeinsam mit RC522)
    SDA      19      10     SPI-Daten MOSI (gemeinsam mit RC522)
    CS       26      7      SPI CE1 (RC522 hängt an CE0)
    DC       13      27     Daten/Befehl     [hardware] tft_dc_gpio
    RES      15      22     Reset            [hardware] tft_rst_gpio
    BLK      33      13     Hintergrundlicht [hardware] tft_bl_gpio (leer = immer an)

Konfiguration (config.ini): ``[terminal] anzeige = st7789`` und ``drehung`` (0/90/180/270).
Benötigt: python3-spidev, python3-gpiozero, python3-pil (optional python3-numpy für schnellere
Farbumwandlung), fonts-dejavu-core.
"""
import time
from datetime import datetime
from pathlib import Path

try:
    from terminal import farben as _f
    from terminal import piktogramme as _p
except ImportError:                       # direkt aus dem Ordner terminal/ gestartet
    import farben as _f
    import piktogramme as _p

# ST7789-Befehle (Datenblatt Sitronix ST7789V)
SWRESET, SLPOUT, NORON, INVON, DISPON = 0x01, 0x11, 0x13, 0x21, 0x29
CASET, RASET, RAMWR, MADCTL, COLMOD = 0x2A, 0x2B, 0x2C, 0x36, 0x3A
# MADCTL je Drehung: Zeilen-/Spaltenreihenfolge und Vertauschen von x und y
MADCTL_DREHUNG = {0: 0x00, 90: 0x60, 180: 0xC0, 270: 0xA0}

# Farben (RGB) der Bildschirme aus terminal/farben.py – dieselben wie am Touch-Display
FARBEN = {art: (_f.rgb(hg), _f.rgb(schrift)) for art, (hg, schrift) in _f.MELDUNG.items()}
FARBEN["ruhe"] = (_f.rgb(_f.RUHE["hintergrund"]), _f.rgb(_f.RUHE["schrift"]))
RUHE = {name: _f.rgb(wert) for name, wert in _f.RUHE.items()}
SCHRIFT_ORDNER = ("/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/usr/share/fonts/TTF")


def _schrift(groesse, fett=True):
    """DejaVu Sans in der gewünschten Größe; ohne DejaVu die eingebaute PIL-Schrift."""
    from PIL import ImageFont
    name = "DejaVuSans-Bold.ttf" if fett else "DejaVuSans.ttf"
    for ordner in SCHRIFT_ORDNER:
        pfad = Path(ordner) / name
        if pfad.exists():
            return ImageFont.truetype(str(pfad), groesse)
    try:
        return ImageFont.load_default(groesse)
    except TypeError:                         # sehr alte Pillow-Versionen
        return ImageFont.load_default()


def rgb565(bild) -> bytes:
    """PIL-Bild (RGB) -> Bytes im Format des Displays: 16 Bit je Pixel, 5-6-5, höherwertiges Byte zuerst."""
    try:
        import numpy as np
        a = np.asarray(bild.convert("RGB"), dtype=np.uint16)
        w = ((a[..., 0] & 0xF8) << 8) | ((a[..., 1] & 0xFC) << 3) | (a[..., 2] >> 3)
        return w.astype(">u2").tobytes()
    except ImportError:                       # ohne numpy: langsamer, aber gleiches Ergebnis
        roh = bild.convert("RGB").tobytes()
        out = bytearray(len(roh) // 3 * 2)
        for i in range(0, len(roh), 3):
            w = ((roh[i] & 0xF8) << 8) | ((roh[i + 1] & 0xFC) << 3) | (roh[i + 2] >> 3)
            j = i // 3 * 2
            out[j], out[j + 1] = w >> 8, w & 0xFF
        return bytes(out)


class ST7789:
    """Hardware-Treiber. Übernimmt Reset, Initialisierung und das Übertragen ganzer Bilder.

    Das 240 × 280-Panel sitzt im 240 × 320 großen Bildspeicher des Controllers 20 Zeilen tiefer;
    ``x_versatz``/``y_versatz`` gelten für die Drehung 0 und werden bei 90/270 getauscht.
    """

    def __init__(self, spi_bus=0, spi_device=1, dc=27, rst=22, bl=13, breite=240, hoehe=280,
                 x_versatz=0, y_versatz=20, drehung=0, takt_hz=40_000_000):
        import spidev
        from gpiozero import DigitalOutputDevice
        self.spi = spidev.SpiDev()
        self.spi.open(spi_bus, spi_device)
        self.spi.mode = 0
        self.spi.max_speed_hz = int(takt_hz)
        self.dc = DigitalOutputDevice(dc)
        self.rst = DigitalOutputDevice(rst) if rst is not None else None
        self.bl = DigitalOutputDevice(bl) if bl is not None else None
        self.drehung = int(drehung) % 360
        quer = self.drehung in (90, 270)
        self.breite, self.hoehe = (hoehe, breite) if quer else (breite, hoehe)
        self.x_off, self.y_off = (y_versatz, x_versatz) if quer else (x_versatz, y_versatz)
        self._init()

    def _befehl(self, cmd, daten=b""):
        """Ein Befehlsbyte (DC = 0), danach optional Datenbytes (DC = 1)."""
        self.dc.off()
        self.spi.writebytes([cmd])
        if daten:
            self.dc.on()
            self.spi.writebytes2(bytes(daten))

    def _init(self):
        """Reset und Initialisierung: Hardware-Reset (falls RST angeschlossen), Software-Reset, Schlafmodus aus,
        RGB565, Drehung, Inversion, Normalmodus, Display an, Licht an.

        Die Wartezeiten stammen aus dem Datenblatt (120 ms nach SLPOUT, 150 ms nach SWRESET).
        """
        if self.rst:                           # Hardware-Reset: kurz auf Low ziehen
            self.rst.on()
            time.sleep(0.01)
            self.rst.off()
            time.sleep(0.01)
            self.rst.on()
            time.sleep(0.12)
        self._befehl(SWRESET)
        time.sleep(0.15)
        self._befehl(SLPOUT)                   # aus dem Schlafmodus
        time.sleep(0.12)
        self._befehl(COLMOD, [0x55])           # 16 Bit je Pixel (RGB565)
        self._befehl(MADCTL, [MADCTL_DREHUNG.get(self.drehung, 0x00)])
        self._befehl(INVON)                    # IPS-Panels brauchen invertierte Darstellung
        self._befehl(NORON)
        time.sleep(0.01)
        self._befehl(DISPON)
        time.sleep(0.05)
        self.licht(True)

    def _fenster(self, x0, y0, x1, y1):
        """Schreibbereich im Bildspeicher setzen (inklusive Panel-Versatz)."""
        x0, x1, y0, y1 = x0 + self.x_off, x1 + self.x_off, y0 + self.y_off, y1 + self.y_off
        self._befehl(CASET, [x0 >> 8, x0 & 0xFF, x1 >> 8, x1 & 0xFF])
        self._befehl(RASET, [y0 >> 8, y0 & 0xFF, y1 >> 8, y1 & 0xFF])
        self._befehl(RAMWR)

    def bild(self, img):
        """Ganzes Bild (PIL, Größe breite × hoehe) anzeigen."""
        if img.size != (self.breite, self.hoehe):
            img = img.resize((self.breite, self.hoehe))
        self._fenster(0, 0, self.breite - 1, self.hoehe - 1)
        self.dc.on()
        self.spi.writebytes2(rgb565(img))     # writebytes2 teilt große Puffer selbst auf

    def licht(self, an: bool):
        """Hintergrundlicht ein/aus (nur wenn BLK an einem GPIO hängt)."""
        if self.bl:
            self.bl.value = 1 if an else 0

    def schliessen(self):
        """Licht aus, SPI und GPIOs freigeben. Der Bildspeicher behält den letzten Inhalt, das Panel ist aber dunkel."""
        try:
            self.licht(False)
            self.spi.close()
        except Exception:
            pass
        for pin in (self.dc, self.rst, self.bl):
            if pin:
                pin.close()


class Farbanzeige:
    """Bildschirme des Terminals für das Farbdisplay. ``treiber=None`` zeichnet nur (Vorschau, Tests)."""

    def __init__(self, treiber=None, breite=240, hoehe=280):
        self.treiber = treiber
        self.breite = treiber.breite if treiber else breite
        self.hoehe = treiber.hoehe if treiber else hoehe
        self._zuletzt = None                  # Schlüssel des letzten Bildes: nur bei Änderung neu senden

    # ------------------------------------------------------------ Zeichnen (ohne Hardware testbar)
    def _leer(self, art):
        """Neues Bild in der Hintergrundfarbe der Art; gibt ``(bild, zeichner, schriftfarbe)`` zurück."""
        from PIL import Image, ImageDraw
        hg, schrift = FARBEN.get(art, FARBEN["ruhe"])
        img = Image.new("RGB", (self.breite, self.hoehe), hg)
        return img, ImageDraw.Draw(img), schrift

    def _zentriert(self, d, y, text, schrift, farbe, max_breite=None):
        """Text waagerecht mittig; wird verkleinert, bis er in die Breite passt."""
        max_breite = max_breite or self.breite - 16
        groesse = schrift.size if hasattr(schrift, "size") else 20
        while True:
            box = d.textbbox((0, 0), text, font=schrift)
            if box[2] - box[0] <= max_breite or groesse <= 10:
                break
            groesse -= 2
            schrift = _schrift(groesse, True)
        w = box[2] - box[0]
        d.text(((self.breite - w) / 2 - box[0], y), text, font=schrift, fill=farbe)
        return box[3] - box[1]

    def _umbrechen(self, d, text, schrift, max_breite):
        """Text in Zeilen aufteilen, die in max_breite passen."""
        zeilen = []
        for absatz in str(text).split("\n"):
            aktuell = ""
            for wort in absatz.split():
                probe = (aktuell + " " + wort).strip()
                if d.textlength(probe, font=schrift) <= max_breite or not aktuell:
                    aktuell = probe
                else:
                    zeilen.append(aktuell)
                    aktuell = wort
            if aktuell:
                zeilen.append(aktuell)
        return zeilen

    def bild_ruhe(self, jetzt: datetime, wochentag_datum: str, zeile: str, online=True, titel="tapGrid"):
        """Ruhebildschirm: Name/Firma oben, große Uhr, Datum, Aufforderung, ggf. „Server offline“."""
        img, d, farbe = self._leer("ruhe")
        quer = self.breite > self.hoehe
        self._zentriert(d, 10, titel, _schrift(18, False), RUHE["kopf"])
        uhr_gross = 74 if not quer else 84
        y = self.hoehe * (0.22 if not quer else 0.18)
        h = self._zentriert(d, y, f"{jetzt:%H:%M}", _schrift(uhr_gross), farbe)
        y += h + 22
        h = self._zentriert(d, y, wochentag_datum, _schrift(22, False), RUHE["datum"])
        y += h + 22
        # Kartensymbol mit Funkwellen über der Aufforderung (wie auf der Front graviert)
        if not quer:
            cx = self.breite / 2
            d.rounded_rectangle([cx - 30, y, cx + 10, y + 26], radius=4, outline=RUHE["symbol"], width=3)
            for r in (8, 14, 20):
                d.arc([cx + 14 - r, y + 13 - r, cx + 14 + r, y + 13 + r], -40, 40, fill=RUHE["symbol"], width=3)
            y += 38
        # Aufforderung als blaues Feld mit weißer Schrift – wie „Karte vorhalten“ am Touch-Display
        if online:
            d.rounded_rectangle([12, y, self.breite - 12, y + 38], radius=10, fill=RUHE["akzent"])
            self._zentriert(d, y + 8, zeile, _schrift(19), (255, 255, 255), self.breite - 36)
        if not online:
            d.rectangle([0, self.hoehe - 34, self.breite, self.hoehe], fill=FARBEN["fehler"][0])
            self._zentriert(d, self.hoehe - 29, "! Server offline", _schrift(18), (255, 255, 255))
        return img

    def bild_meldung(self, art: str, gross: str, titel: str, text: str = ""):
        """Buchungsbildschirm: farbiger Hintergrund, Piktogramm (terminal/piktogramme.py, z. B. Pfeil in die offene
        Tür), große Zeile (z. B. „KOMMEN 07:42“), Name, Info.
        """
        img, d, farbe = self._leer(art)
        name = _p.fuer_meldung(art, gross)
        y = 18
        if name:
            g = 76 if self.hoehe >= self.breite else 60
            _p.pil_zeichnen(img, name, (self.breite - g) // 2, y, g, farbe)
            y += g + 14
        if gross.strip() not in ("✖", "⚠", "X", "!", "?") or not name:   # Fehlerzeichen ersetzt das Piktogramm
            y += self._zentriert(d, y, gross, _schrift(40), farbe) + 18
        for zeile in self._umbrechen(d, titel, _schrift(22), self.breite - 20)[:3]:
            y += self._zentriert(d, y, zeile, _schrift(22), farbe) + 8
        y += 8
        klein = _schrift(17, False)
        for zeile in self._umbrechen(d, text, klein, self.breite - 20):
            if y > self.hoehe - 24:
                break
            y += self._zentriert(d, y, zeile, klein, farbe) + 6
        return img

    # ------------------------------------------------------------ Anzeigen
    def _senden(self, schluessel, img_fn):
        """Bild nur übertragen, wenn sich ``schluessel`` gegenüber dem letzten Bild geändert hat.

        Ein ganzes Bild sind 134 400 Byte; bei 40 MHz dauert das etwa 30 ms. Die Ruheanzeige wird zwar
        jede Sekunde angefragt, aber nur übertragen, wenn sich Minute, Begrüßung oder Online-Zustand
        ändern. ``img_fn`` wird erst bei Bedarf aufgerufen (Zeichnen kostet auf dem Pi Zero Zeit).
        """
        if schluessel == self._zuletzt:       # gleiches Bild: nichts übertragen (spart SPI-Zeit)
            return
        self._zuletzt = schluessel
        if self.treiber:
            self.treiber.bild(img_fn())

    def ruhe(self, jetzt, wochentag_datum, zeile, online=True, titel="tapGrid"):
        """Ruhebildschirm anzeigen (große Uhr, Datum, Begrüßung, roter Balken bei „Server offline“)."""
        self._senden(("ruhe", f"{jetzt:%H:%M}", wochentag_datum, zeile, online, titel),
                     lambda: self.bild_ruhe(jetzt, wochentag_datum, zeile, online, titel))

    def meldung(self, m):
        """m: terminal.kern.Meldung"""
        self._senden(("m", m.art, m.gross, m.titel, m.text, time.monotonic()),
                     lambda: self.bild_meldung(m.art, m.gross, m.titel, m.text))

    def text(self, zeile1, zeile2=""):
        """Einfacher Text (Start, Fehler beim Hochfahren)."""
        self._senden(("t", zeile1, zeile2), lambda: self.bild_meldung("ruhe", zeile1, zeile2))

    def schliessen(self):
        """Treiber schließen (Licht aus, SPI frei)."""
        if self.treiber:
            self.treiber.schliessen()


def vorschau(sprache="de", datei=None):
    """Vorschaubild für die Anleitung: Ruhe, Kommen, Gehen, Schon gebucht, Karte unbekannt, Offline nebeneinander (ohne Hardware)."""
    from PIL import Image
    from terminal import kern
    from zeit import i18n
    from zeit.i18n import t
    i18n.setze_standard(sprache)
    a = Farbanzeige()
    jetzt = datetime(2026, 12, 7, 7, 42)
    bilder = [a.bild_ruhe(jetzt, f"{i18n.wochentag(jetzt.weekday())} {i18n.datum(jetzt, 'datum_kurz')}",
                          t("lcd.karte_vorhalten"), True, {"de": "Eingang"}.get(sprache, "Entrance"))]
    for erg in ({"status": "ok", "typ": "in", "name": "Max Mustermann", "ts": "2026-12-07 07:42:00",
                 "heute_min": 0, "saldo_min": 361},
                {"status": "ok", "typ": "out", "name": "Max Mustermann", "ts": "2026-12-07 16:05:00",
                 "heute_min": 473, "saldo_min": 384},
                {"status": "gesperrt", "typ": "in", "name": "Max Mustermann", "ts": "2026-12-07 07:42:00",
                 "heute_min": 0, "saldo_min": 361},
                {"status": "unbekannt", "uid": "04A1B2C3"},
                {"status": "offline", "ts": "2026-12-07 07:42:00"}):
        m = kern.meldung_aus_ergebnis(erg)
        bilder.append(a.bild_meldung(m.art, m.gross, m.titel, m.text))
    rand = 14
    gesamt = Image.new("RGB", (len(bilder) * (a.breite + rand) + rand, a.hoehe + 2 * rand), (255, 255, 255))
    for i, b in enumerate(bilder):
        gesamt.paste(b, (rand + i * (a.breite + rand), rand))
    if datei:
        gesamt.save(datei)
    return gesamt
