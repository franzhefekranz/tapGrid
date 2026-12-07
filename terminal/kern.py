# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Gemeinsamer Kern aller Terminal-Varianten: Backends, Meldungen, Kartenleser, Offline-Puffer.

Die Oberflächen (Touch mit PyQt6 in ``terminal.terminal``, LCD/Farbdisplay ohne Desktop in
``terminal.headless``, PC-Fenster) enthalten keine Buchungslogik. Sie rufen nur
``backend.stempeln(uid)`` auf, wandeln das Ergebnis mit :func:`meldung_aus_ergebnis` in eine
:class:`Meldung` und zeigen sie an. Dadurch verhalten sich alle Terminals gleich.

Backends:

``LokalBackend``
    Terminal läuft auf dem Server und schreibt direkt in die Datenbank (``zeit.db.stempeln``).
``RemoteBackend``
    Client-Terminal: bucht über die HTTP-API des Servers (``POST /api/v1/stempeln`` mit
    Bearer-Token). Es schreibt nichts auf die schreibgeschützte SD-Karte. Ist der Server nicht
    erreichbar, landen Buchungen im Offline-Puffer und werden von einem Hintergrund-Thread
    nachgereicht, sobald ``/api/v1/ping`` wieder antwortet.

Offline-Puffer: eine JSON-Lines-Datei, eine Buchung je Zeile, jede Zeile sofort mit ``fsync``
fest geschrieben. Sie liegt auf dem kleinen beschreibbaren Bereich ``TGPUFFER`` (Partition oder
USB-Stick, siehe ``tapgrid-puffer-einrichten``) und übersteht damit Stromausfälle. Fehlt der
Bereich, wird im RAM (``/dev/shm``) gepuffert – dann gehen gepufferte Buchungen bei Stromausfall
verloren, und das Terminal zeigt „Puffer nur im RAM“.

Uhrzeit gepufferter Buchungen: Kennt das Terminal seit dem Start die Serverzeit (Ping), schreibt
es sie über die monotone Uhr fort. Sonst nimmt es die eigene Uhr und merkt sich, ob der Kernel sie
als synchronisiert meldet; unsichere Zeiten werden beim Nachreichen nach Möglichkeit über die
Serverzeit korrigiert oder am Server markiert.
"""
import json
import os
import ssl
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from zeit import calc, config, i18n, kartennummer
from zeit.i18n import t

VERSION = "2.0"


@dataclass
class Meldung:
    """Was ein Terminal nach einer Karte anzeigt – unabhängig von der Art des Displays.

    art: ``kommen``, ``gehen``, ``info``, ``fehler`` oder ``offline`` (bestimmt Farbe, Symbol und
    Summer); titel/gross/text: drei Zeilen für Touch- und Farbdisplay; lcd: Seiten für das LCD 1602
    als ``[(zeile1, zeile2), …]``, die nacheinander gezeigt werden; dauer_ms: Anzeigedauer.
    """
    art: str                    # kommen | gehen | info | fehler | offline
    titel: str                  # z. B. "Guten Morgen, Max Mustermann"
    gross: str                  # z. B. "KOMMEN  07:42"
    text: str = ""              # z. B. "Heute: 0:00 h · Saldo: +6:01 h"
    lcd: list = field(default_factory=list)   # Seiten für LCD 1602: [(zeile1, zeile2), ...]
    dauer_ms: int = 5000

    @property
    def piktogramm(self) -> str:
        """Name des Piktogramms (terminal/piktogramme.py), z. B. ``kommen`` = Pfeil in die offene Tür."""
        from terminal import piktogramme
        return piktogramme.fuer_meldung(self.art, self.gross)


def lcd_text(text, ersatz=None):
    """Text für eine LCD-Zeile (16 Zeichen): zu lange Texte werden durch eine kurze Ersatzfassung ersetzt statt
    abgeschnitten.

    """
    return text if text and len(text) <= 16 else (ersatz or t("lcd.karte_vorhalten"))


def sprache_anwenden(cfg, server_sprache=None):
    """Sprache des Terminals festlegen: ``[terminal] sprache`` aus der ``config.ini``, sonst die Standardsprache des
    Servers (aus dem Ping), sonst Deutsch.

    """
    return i18n.setze_standard(cfg["terminal"].get("sprache", "").strip() or server_sprache or i18n.QUELLE)


def _fmt(m):
    """Dauer wie in der Weboberfläche (dezimal oder ``h:mm``, Einstellung „stundenformat“); ``None`` als ``?``."""
    return calc.fmt_min(m) if m is not None else "?"


def meldung_aus_ergebnis(e: dict) -> Meldung:
    """Einheitliche :class:`Meldung` aus einem Buchungsergebnis, in der Sprache des Terminals.

    e: Ergebnis als dict – von :meth:`LokalBackend.stempeln`, aus der JSON-Antwort der API oder
    vom Offline-Puffer. Felder: ``status`` (``ok``, ``unbekannt``, ``inaktiv``, ``gesperrt``,
    ``offline``, ``fehler``), ``typ``, ``ts``, ``name``, ``uid``, ``text`` und optional
    ``heute_min``/``saldo_min`` für die zweite Seite (Heute, Saldo).
    Vor 11 Uhr grüßt das Terminal mit „Guten Morgen“, sonst mit „Hallo“.
    """
    st = e.get("status")
    name = e.get("name", "")
    zeit = (e.get("ts") or "")[11:16]
    info, seite2 = "", None
    if e.get("heute_min") is not None:
        heute, saldo = _fmt(e["heute_min"]), calc.fmt_min(e.get("saldo_min") or 0, True)
        info = t("terminal.info", heute=heute, saldo=saldo)
        seite2 = (t("lcd.heute", wert=f"{heute:>8}"), t("lcd.saldo", wert=f"{saldo:>8}"))
    if st == "unbekannt":
        return Meldung("fehler", t("terminal.karte_unbekannt"), "?",
                       t("terminal.uid_freischalten", uid=e.get("uid")),
                       [(t("lcd.karte_unbekannt"), e.get("uid", "")[:16])], 8000)
    if st == "inaktiv":
        return Meldung("fehler", t("terminal.karte_gesperrt"), "✖", t("terminal.an_verwaltung"),
                       [(t("lcd.karte_gesperrt"), t("lcd.verwaltung"))])
    if st == "gesperrt":
        was = t("typ." + e["typ"]) if e.get("typ") in ("in", "out") else ""
        return Meldung("info", name or t("terminal.bereits_gespeichert"), t("terminal.schon_gebucht"),
                       t("terminal.schon_gebucht_text", was=was, zeit=zeit) + ("\n" + info if info else ""),
                       [(t("lcd.schon_gebucht"), f"{t('lcd.typ.' + e['typ']) if e.get('typ') in ('in', 'out') else ''} {zeit}".strip())]
                       + ([seite2] if seite2 else []))
    if st == "offline":
        return Meldung("offline", t("terminal.server_offline"), t("terminal.gespeichert"),
                       t("terminal.offline_text", zeit=zeit),
                       [(t("lcd.gespeichert", zeit=zeit), t("lcd.server_offline"))], 6000)
    if st == "ok":
        if e.get("typ") == "in":
            gruss = t("terminal.guten_morgen" if datetime.now().hour < 11 else "terminal.hallo", name=name)
            return Meldung("kommen", gruss, f"{t('terminal.kommen')}  {zeit}", info,
                           [(_lcd_zeile(t("lcd.typ.in"), zeit), name[:16])] + ([seite2] if seite2 else []))
        return Meldung("gehen", t("terminal.auf_wiedersehen", name=name), f"{t('terminal.gehen')}  {zeit}", info,
                       [(_lcd_zeile(t("lcd.typ.out"), zeit), name[:16])] + ([seite2] if seite2 else []))
    return Meldung("fehler", t("terminal.fehler"), "⚠", e.get("text") or t("terminal.unbekannter_fehler"),
                   [(t("lcd.fehler"), (e.get("text") or "")[:16])])


def _lcd_zeile(links, rechts):
    """Text links, Uhrzeit rechtsbündig in 16 Zeichen."""
    return links[:16 - len(rechts) - 1].ljust(16 - len(rechts)) + rechts


# --------------------------------------------------------------------------- Backends
class LokalBackend:
    """Terminal auf dem Server: direkter Datenbankzugriff."""

    def __init__(self, cfg):
        from zeit import db
        self.db = db
        self.con = db.connect()
        db.init(self.con)
        self.cfg = cfg
        self.name = cfg["terminal"]["name"]

    def info(self):
        """Firma, Standardsprache, Begrüßung und Online-Zustand (lokal immer online) für die Ruheanzeige."""
        calc.stundenformat_setzen(self.db.get_setting(self.con, "stundenformat"))
        return {"firma": self.db.get_setting(self.con, "firma"), "sprache": self.db.get_setting(self.con, "sprache"),
                "begruessung": self.db.begruessung(self.con), "online": True}

    def stempeln(self, uid):
        """Karte direkt in der Datenbank buchen und das Ergebnis als dict liefern.

        Nach erfolgreicher (oder gesperrter) Buchung werden die heutige Nettozeit und der Saldo
        mitgerechnet, damit das Terminal sie anzeigen kann.
        """
        db = self.db
        uid = uid_aufbereiten(self.cfg, uid)
        erg = db.stempeln(self.con, uid, self.name, db.get_int(self.con, "sperrzeit_sekunden", 60))
        e = {"status": erg.status, "typ": erg.typ, "ts": erg.ts, "uid": erg.uid, "text": erg.text}
        if erg.user is not None:
            u = erg.user
            e["name"] = f"{u['vorname']} {u['nachname']}"
            if erg.status in ("ok", "gesperrt"):
                heute = date.today()
                e["heute_min"] = calc.auswertung(self.con, u, heute, heute)["summe"]["netto"]
                e["saldo_min"] = calc.saldo(self.con, u)
        return e

    def status(self):
        """Text für die Statuszeile („lokal, direkt in die Datenbank“)."""
        return t("terminal.status_lokal")

    def schliessen(self):
        """Datenbankverbindung schließen."""
        self.con.close()


class RemoteBackend:
    """Client-Terminal: Buchung per HTTP an den Server, Offline-Puffer in einer Datei.

    Der Puffer liegt auf einem kleinen, beschreibbaren Bereich neben der schreibgeschützten SD-Karte
    (Partition oder USB-Stick mit dem Namen TGPUFFER, eingehängt unter /var/lib/tgpuffer, siehe
    systemd/tapgrid-puffer.service). Ist der nicht da, puffert das Terminal im RAM (/dev/shm).
    """

    def __init__(self, cfg):
        self.cfg = cfg
        c = cfg["client"]
        self.url = c["server_url"].rstrip("/")
        self.token = c["token"].strip()
        self.timeout = float(c.get("timeout_sekunden", "4"))
        self.puffer_datei, self.puffer_dauerhaft = puffer_ort(c.get("puffer", PUFFER_STANDARD))
        self.ssl = None
        if self.url.startswith("https://"):
            ca = c.get("ca_datei", "")
            # Zertifikat des Servers gegen das eigene Stammzertifikat prüfen (aus tools/zertifikat.sh)
            self.ssl = ssl.create_default_context(cafile=ca if ca and os.path.exists(ca) else None)
        self.name = cfg["terminal"]["name"]
        self.sperrzeit_lokal = int(cfg["terminal"]["sperrzeit_sekunden"])
        self._lock = threading.Lock()
        self._zuletzt = {}           # uid -> (monotonic, Zeit), nur für Offline-Doppelbuchungsschutz
        self._ref = None             # (Serverzeit, monotonic) vom letzten erfolgreichen Ping
        self._boot = boot_id()
        self._info = {"firma": "", "begruessung": "", "sprache": "", "online": False}
        self._letzter_fehler = ""
        threading.Thread(target=self._sync_schleife, daemon=True).start()

    # -- HTTP
    def _anfrage(self, pfad, daten=None):
        """HTTP-Anfrage an den Server; GET ohne ``daten``, sonst POST mit JSON. Gibt die JSON-Antwort zurück.

        Jede Anfrage trägt das Token (``Authorization: Bearer …``) und Version/Rechnername
        (``X-Terminal-Info``), die der Server unter **Terminals** anzeigt. HTTPS wird gegen das
        Stammzertifikat ``ca_datei`` geprüft. Fehler (Netz, Zeitlimit, HTTP-Status) werden geworfen.
        """
        req = urllib.request.Request(self.url + pfad, method="POST" if daten is not None else "GET",
                                     data=json.dumps(daten).encode() if daten is not None else None)
        req.add_header("Authorization", "Bearer " + self.token)
        req.add_header("X-Terminal-Info", f"v{VERSION} {os.uname().nodename}")
        if daten is not None:
            req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=self.timeout, context=self.ssl) as r:
            return json.loads(r.read().decode())

    def info(self):
        """Zuletzt vom Server gemeldete Firma, Begrüßung, Sprache und Online-Zustand (aus dem Ping)."""
        return dict(self._info)

    def status(self):
        """Text für die Statuszeile: verbunden/offline, Zahl gepufferter Buchungen, Hinweis bei RAM-Puffer."""
        n = self.offen()
        if self._info.get("online"):
            s = t("terminal.status_verbunden", url=self.url) + (" · " + t("terminal.status_puffer", n=n) if n else "")
        else:
            s = t("terminal.status_offline", n=n, fehler=self._letzter_fehler)
        return s if self.puffer_dauerhaft else s + " · " + t("terminal.puffer_ram")

    def stempeln(self, uid):
        """Karte beim Server buchen; bei Netzfehlern im Offline-Puffer speichern.

        HTTP 401 (Token ungültig oder Terminal gesperrt) wird nicht gepuffert, sondern als Fehler
        gemeldet – sonst würden Buchungen gesammelt, die der Server nie annimmt.
        """
        uid = uid_aufbereiten(self.cfg, uid)
        try:
            e = self._anfrage("/api/v1/stempeln", {"uid": uid})
            self._info["online"] = True
            return e
        except urllib.error.HTTPError as ex:
            if ex.code == 401:
                return {"status": "fehler", "text": t("terminal.nicht_freigegeben")}
            self._letzter_fehler = f"HTTP {ex.code}"
        except Exception as ex:   # Netzwerkfehler, Timeout, Zertifikat
            self._letzter_fehler = t("terminal.zertifikat") if "CERTIFICATE" in str(ex).upper() else type(ex).__name__
        self._info["online"] = False
        return self._puffern(uid)

    # -- Offline-Puffer (Datei; jede Buchung sofort fest geschrieben)
    def _jetzt(self):
        """Zeitpunkt für eine gepufferte Buchung: ``(zeit, sicher)``.

        Nach einem Ping seit dem Start zählt die Uhr des Servers, über die monotone Uhr fortgeschrieben
        (unabhängig davon, ob chrony die Systemuhr schon gestellt hat). Sonst die eigene Uhr – sicher nur,
        wenn der Kernel sie als synchronisiert meldet (z. B. Client mit RTC oder Internet-NTP).
        """
        if self._ref:
            return self._ref[0] + timedelta(seconds=time.monotonic() - self._ref[1]), True
        return datetime.now(), uhr_synchron()

    def _puffern(self, uid):
        """Buchung im Offline-Puffer speichern und ein Ergebnis mit ``status = offline`` liefern.

        Die Sperrzeit gegen Doppelbuchungen gilt hier lokal, weil der Server nicht gefragt werden kann.
        Jede Zeile enthält neben UID und Zeit die Boot-ID und die monotone Uhr, damit eine unsichere Zeit
        beim Nachreichen korrigiert werden kann. Endet die Datei nach einem Stromausfall mit einer halben
        Zeile, beginnt die neue Zeile mit einem Zeilenumbruch.
        """
        mono = time.monotonic()
        jetzt, sicher = self._jetzt()
        alt = self._zuletzt.get(uid)
        if alt and mono - alt[0] < self.sperrzeit_lokal:
            return {"status": "gesperrt", "typ": None, "ts": alt[1].strftime("%Y-%m-%d %H:%M:%S"), "uid": uid,
                    "name": ""}
        self._zuletzt[uid] = (mono, jetzt)
        e = {"uid": uid, "ts": jetzt.isoformat(timespec="seconds"), "sicher": sicher,
             "boot": self._boot, "mono": round(mono, 1)}
        with self._lock, open(self.puffer_datei, "a+b") as f:
            f.seek(0, os.SEEK_END)
            anfang = b""
            if f.tell():                     # nach Stromausfall evtl. halbe letzte Zeile: neu anfangen
                f.seek(-1, os.SEEK_END)
                anfang = b"" if f.read(1) == b"\n" else b"\n"
            f.write(anfang + (json.dumps(e) + "\n").encode())
            f.flush()
            os.fsync(f.fileno())
        return {"status": "offline", "ts": jetzt.strftime("%Y-%m-%d %H:%M:%S"), "uid": uid}

    def _senden(self, e):
        """Gepufferte Buchung für den Server aufbereiten.

        War die Zeit beim Puffern unsicher und läuft das Terminal seitdem ohne Neustart (gleiche
        Boot-ID), wird sie über die inzwischen bekannte Serverzeit und die monotone Uhr nachträglich
        richtig datiert. Bleibt sie unsicher, erhält der Server ``uhr_unsicher: true`` und vermerkt das
        in der Notiz der Buchung.
        """
        ts, sicher = e["ts"], e.get("sicher", True)
        if not sicher and self._ref and e.get("boot") == self._boot and "mono" in e:
            ts = (self._ref[0] + timedelta(seconds=e["mono"] - self._ref[1])).isoformat(timespec="seconds")
            sicher = True
        return {"uid": e["uid"], "ts": ts} if sicher else {"uid": e["uid"], "ts": ts, "uhr_unsicher": True}

    def _eintraege(self):
        """Gepufferte Buchungen; eine nach Stromausfall halb geschriebene Zeile wird übersprungen."""
        try:
            with open(self.puffer_datei) as f:
                zeilen = [z for z in f if z.strip()]
        except FileNotFoundError:
            return []
        eintraege = []
        for z in zeilen:
            try:
                e = json.loads(z)
            except ValueError:
                continue
            if isinstance(e, dict) and e.get("uid") and e.get("ts"):
                eintraege.append(e)
        return eintraege

    def _schreiben(self, eintraege):
        """Puffer ersetzen: erst Hilfsdatei fest schreiben, dann umbenennen (nie halb leer)."""
        tmp = self.puffer_datei + ".neu"
        with open(tmp, "w") as f:
            f.writelines(json.dumps(e) + "\n" for e in eintraege)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.puffer_datei)
        try:
            fd = os.open(os.path.dirname(self.puffer_datei) or ".", os.O_RDONLY)
            os.fsync(fd)
            os.close(fd)
        except OSError:
            pass

    def offen(self):
        """Zahl der Buchungen im Offline-Puffer."""
        return len(self._eintraege())

    def _sync_schleife(self):
        """Hintergrund-Thread: alle 30 s (offline alle 10 s) ``/api/v1/ping``, danach gepufferte Buchungen nachreichen.

        Der Ping liefert Serverzeit, Firma, Begrüßung, Standardsprache und die Sperrzeit. Die Serverzeit
        wird zusammen mit der Mitte der Anfragedauer auf der monotonen Uhr gemerkt (Laufzeitausgleich).
        """
        while True:
            try:
                vorher = time.monotonic()
                p = self._anfrage("/api/v1/ping")
                if p.get("zeit"):
                    try:
                        self._ref = (datetime.fromisoformat(p["zeit"]), (vorher + time.monotonic()) / 2)
                    except ValueError:
                        pass
                calc.stundenformat_setzen(p.get("stundenformat", "dezimal"))
                self._info.update(firma=p.get("firma", ""), begruessung=p.get("begruessung", ""),
                                  sprache=p.get("sprache", ""), online=True)
                self.sperrzeit_lokal = int(p.get("sperrzeit", self.sperrzeit_lokal))
                self._nachreichen()
            except urllib.error.HTTPError as ex:
                self._info["online"] = False
                self._letzter_fehler = t("terminal.token_ungueltig") if ex.code == 401 else f"HTTP {ex.code}"
            except Exception as ex:
                self._info["online"] = False
                self._letzter_fehler = type(ex).__name__
            time.sleep(30 if self._info.get("online") else 10)

    def _nachreichen(self):
        """Gepufferte Buchungen der Reihe nach senden; was nicht gesendet werden konnte, bleibt im Puffer.

        HTTP 400 heißt, der Server lehnt die Buchung dauerhaft ab (z. B. unbekanntes Format) – sie wird
        verworfen, damit sie den Puffer nicht blockiert. Bei jedem anderen Fehler bricht das Nachreichen
        ab und der Rest wartet auf den nächsten Versuch. Die Reihenfolge bleibt dabei erhalten.
        """
        with self._lock:
            eintraege = self._eintraege()
            if not eintraege:
                return
            rest = []
            for i, e in enumerate(eintraege):
                try:
                    self._anfrage("/api/v1/stempeln", self._senden(e))
                except urllib.error.HTTPError as ex:
                    if ex.code == 400:           # vom Server abgelehnt (z. B. zu alt) -> verwerfen
                        continue
                    rest = eintraege[i:]
                    break
                except Exception:
                    rest = eintraege[i:]
                    break
            self._schreiben(rest)

    def schliessen(self):
        """Nichts zu tun (der Sync-Thread ist ein Daemon und endet mit dem Programm)."""
        pass


PUFFER_STANDARD = "/var/lib/tgpuffer/puffer.jsonl"
PUFFER_RAM = "/dev/shm/tapgrid_puffer.jsonl"


def uid_aufbereiten(cfg, roh):
    """Kartennummer vom Leser; bei festem uid_format gleich in Hex umrechnen, bei auto roh weitergeben
    (der Server probiert dann alle Deutungen, siehe zeit/kartennummer.py)."""
    fmt = cfg["terminal"].get("uid_format", "auto")
    roh = str(roh).strip()
    return roh if fmt == "auto" else kartennummer.umrechnen(roh, fmt)


def backend_erzeugen(cfg):
    # ueber_api = ja: Terminal am Server-PC bucht wie ein Client über HTTPS statt direkt in die Datenbank
    # (Linux-PC: der angemeldete Benutzer darf die Datenbank des Dienstes nicht beschreiben)
    """Passendes Backend zur Konfiguration: ``RemoteBackend`` bei ``modus = client`` oder ``ueber_api = ja``, sonst
    ``LokalBackend``.

    ``ueber_api = ja`` braucht man am Linux-Server-PC: Dort darf der angemeldete Benutzer die
    Datenbank des Dienstes nicht beschreiben, das Terminal-Fenster bucht deshalb über HTTPS.
    """
    if cfg["allgemein"].get("modus", "server") == "client" or config.ja(cfg["terminal"].get("ueber_api", "nein")):
        return RemoteBackend(cfg)
    return LokalBackend(cfg)


# --------------------------------------------------------------------------- Kartenleser
class Leser(threading.Thread):
    """Kartenleser abfragen; ruft karte(uid) und status(text) auf (aus diesem Thread!).

    leser = rc522: RC522 an SPI (Raspberry Pi); leser = pcsc: USB-Leser mit PC/SC-Treiber (z. B. ACR122U,
    Windows/Linux, pyscard). Leser mit Tastatur-Emulation (leser = tastatur) liest das Terminalfenster.
    """

    def __init__(self, cfg, karte, status):
        super().__init__(daemon=True)
        self.cfg, self.karte, self.status_cb = cfg, karte, status
        self._lauf = True

    def _oeffnen(self):
        """Leser nach ``[terminal] leser`` öffnen: ``pcsc`` → :class:`PcscLeser`, sonst RC522 an SPI."""
        art = self.cfg["terminal"].get("leser", "rc522")
        if art == "pcsc":
            return PcscLeser(self.cfg["terminal"].get("pcsc_leser", ""))
        from zeit.rfid_mfrc522 import RC522
        hw = self.cfg["hardware"]
        return RC522(int(hw["spi_bus"]), int(hw["spi_device"]), int(hw["rst_gpio"]))

    def run(self):
        """Leseschleife (~8 Abfragen pro Sekunde).

        Ein Fehler beim Öffnen oder Lesen wird in der Statuszeile gemeldet; danach wird der Leser
        nach 5 s neu geöffnet – ein abgezogener USB-Leser oder ein Wackelkontakt legt das Terminal
        nicht dauerhaft lahm. Dieselbe Karte meldet die Schleife erst wieder, wenn sie mehr als 1 s weg
        war (die Sperrzeit gegen Doppelbuchungen prüft zusätzlich der Server).
        """
        reader = None
        letzte_uid, zuletzt = None, 0.0
        while self._lauf:
            if reader is None:
                try:
                    reader = self._oeffnen()
                    self.status_cb(t("terminal.leser_bereit", version=reader.bezeichnung()
                                     if hasattr(reader, "bezeichnung") else f"RC522 v0x{reader.version():02X}"))
                except Exception as e:
                    self.status_cb(t("terminal.leser_fehler", fehler=e))
                    time.sleep(5)
                    continue
            try:
                uid = reader.read_uid()
            except Exception as e:
                self.status_cb(t("terminal.lesefehler", fehler=e))
                reader.close()
                reader = None
                continue
            jetzt = time.monotonic()
            if uid:
                if uid != letzte_uid or jetzt - zuletzt > 1.0:
                    self.karte(uid)
                letzte_uid, zuletzt = uid, jetzt
            time.sleep(0.12)
        if reader:
            reader.close()

    def stop(self):
        """Leseschleife beenden (der Leser wird dabei geschlossen)."""
        self._lauf = False


class PcscLeser:
    """USB-Leser über PC/SC (pyscard): UID mit dem Standardbefehl FF CA 00 00 00 abfragen."""
    UID_BEFEHL = [0xFF, 0xCA, 0x00, 0x00, 0x00]

    def __init__(self, name_teil=""):
        from smartcard.System import readers
        alle = readers()
        passend = [r for r in alle if name_teil.lower() in str(r).lower()]
        if not passend:
            raise RuntimeError(t("terminal.pcsc_kein_leser") + (f" ({', '.join(map(str, alle))})" if alle else ""))
        self.leser = passend[0]

    def bezeichnung(self):
        """Name des Lesers für die Statuszeile (gekürzt)."""
        return str(self.leser)[:28]

    def read_uid(self):
        """UID der aufgelegten Karte als Hex oder ``None``.

        ``FF CA 00 00 00`` ist der PC/SC-Pseudo-APDU „Get Data / UID“, den alle gängigen Leser (ACR122U,
        Omnikey, Identiv) beantworten. Statuswort ``90 00`` heißt Erfolg.
        """
        from smartcard.Exceptions import CardConnectionException, NoCardException
        verbindung = self.leser.createConnection()
        try:
            verbindung.connect()
        except (NoCardException, CardConnectionException):
            return None
        try:
            daten, sw1, sw2 = verbindung.transmit(self.UID_BEFEHL)
            return "".join(f"{b:02X}" for b in daten) if (sw1, sw2) == (0x90, 0x00) and daten else None
        finally:
            try:
                verbindung.disconnect()
            except Exception:
                pass

    def close(self):
        """Nichts zu tun (jede Abfrage öffnet und schließt ihre eigene Verbindung)."""
        pass


def farbanzeige_erzeugen(cfg):
    """Farbdisplay ST7789 nach ``[hardware] tft_…``, wenn ``[terminal] anzeige = st7789``; sonst ``None``.

    Fehler (fehlendes spidev, falsche Pins) werden ausgegeben, nicht geworfen – das Terminal läuft
    dann ohne Display weiter und bucht trotzdem.
    """
    if cfg["terminal"].get("anzeige") != "st7789":
        return None
    hw = cfg["hardware"]
    try:
        from terminal.st7789 import ST7789, Farbanzeige
        bl = hw.get("tft_bl_gpio", "").strip()
        treiber = ST7789(int(hw.get("spi_bus", "0")), int(hw.get("tft_spi_device", "1")),
                         int(hw.get("tft_dc_gpio", "27")), int(hw.get("tft_rst_gpio", "22")),
                         int(bl) if bl else None, int(hw.get("tft_breite", "240")), int(hw.get("tft_hoehe", "280")),
                         int(hw.get("tft_x_versatz", "0")), int(hw.get("tft_y_versatz", "20")),
                         int(cfg["terminal"].get("drehung", "0") or 0))
        return Farbanzeige(treiber)
    except Exception as e:
        print("Farbdisplay ST7789 nicht verfügbar:", e)
        return None


def lcd_erzeugen(cfg):
    """LCD 1602 nur, wenn in der Konfiguration eingeschaltet (anzeige = lcd1602 oder lcd = ja)."""
    tc = cfg["terminal"]
    if tc.get("anzeige") != "lcd1602" and not config.ja(tc.get("lcd", "nein")):
        return None
    try:
        from terminal.lcd1602 import LCD1602
        return LCD1602(int(tc.get("lcd_bus", "1")), int(tc.get("lcd_adresse", "0x27"), 0))
    except Exception as e:
        print("LCD 1602 nicht verfügbar:", e)
        return None


def boot_id():
    """Kennung des laufenden Systemstarts (Linux); ändert sich mit jedem Neustart. Leer auf anderen Systemen."""
    try:
        with open("/proc/sys/kernel/random/boot_id") as f:
            return f.read().strip()
    except OSError:
        return ""


def uhr_synchron():
    """True, wenn der Kernel die Systemzeit als synchronisiert meldet (adjtimex, chrony mit rtcsync).
    Auf Windows/macOS-PCs gilt die Uhr als gestellt (Zeitdienst des Betriebssystems)."""
    if not sys.platform.startswith("linux"):
        return True
    try:
        import ctypes
        puffer = ctypes.create_string_buffer(512)          # struct timex, modes = 0: nur lesen
        zustand = ctypes.CDLL(None, use_errno=True).adjtimex(puffer)
        return 0 <= zustand != 5                            # 5 = TIME_ERROR (STA_UNSYNC gesetzt)
    except Exception:
        return False


FLUECHTIG = {"tmpfs", "ramfs", "devtmpfs", "overlay"}


def dateisystem(pfad):
    """Typ des Dateisystems, auf dem ``pfad`` liegt (längster passender Einhängepunkt aus ``/proc/mounts``), z. B.
    ``ext4`` oder ``tmpfs``.

    """
    pfad, typ, laenge = os.path.realpath(pfad), "", -1
    try:
        with open("/proc/mounts") as f:
            for z in f:
                teile = z.split()
                ort = teile[1].replace("\\040", " ")
                if (pfad == ort or pfad.startswith(ort.rstrip("/") + "/")) and len(ort) > laenge:
                    typ, laenge = teile[2], len(ort)
    except OSError:
        pass
    return typ


def puffer_ort(wunsch):
    """(Datei, dauerhaft?) – der gewünschte Ort, wenn beschreibbar, sonst RAM.

    Dauerhaft heißt: übersteht Neustart und Stromausfall, also nicht auf tmpfs oder dem RAM-Overlay
    des Schreibschutzes. Liegt der Standardort nicht auf dem eingehängten Bereich TGPUFFER, wird
    gleich im RAM gepuffert (/dev/shm) und das Terminal zeigt „Puffer nur im RAM“.
    """
    ordner = os.path.dirname(wunsch) or "."
    try:
        os.makedirs(ordner, exist_ok=True)
        probe = os.path.join(ordner, ".schreibtest")
        with open(probe, "w") as f:
            f.write("1")
        os.remove(probe)
    except OSError:
        print(f"Puffer {wunsch} nicht beschreibbar – puffere im RAM ({PUFFER_RAM})", file=sys.stderr)
        return PUFFER_RAM, False
    dauerhaft = dateisystem(ordner) not in FLUECHTIG
    if wunsch == PUFFER_STANDARD and not dauerhaft:
        print(f"{ordner}: TGPUFFER nicht eingehängt – puffere im RAM ({PUFFER_RAM})", file=sys.stderr)
        return PUFFER_RAM, False
    return wunsch, dauerhaft
