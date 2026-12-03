# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Gemeinsamer Kern aller Terminal-Varianten (DSI-Touch mit PyQt6 oder LCD 1602 ohne Desktop).

Backends:
  LokalBackend  – Terminal läuft auf dem Server-Pi und schreibt direkt in die Datenbank.
  RemoteBackend – Client-Terminal: bucht über die HTTP-API des Servers. Es schreibt nichts auf
                  die eigene SD-Karte. Ist der Server kurz nicht erreichbar, werden Buchungen
                  im Arbeitsspeicher (/dev/shm) zwischengespeichert und automatisch nachgereicht.
                  Achtung: Bei Stromausfall des Clients gehen solche Buchungen verloren.

Die Terminal-Oberflächen rufen nur verarbeite(uid) auf und bekommen eine Meldung zurück.
"""
import json
import os
import ssl
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime

from zeit import calc, config, i18n
from zeit.i18n import t

VERSION = "2.0"


@dataclass
class Meldung:
    art: str                    # kommen | gehen | info | fehler | offline
    titel: str                  # z. B. "Guten Morgen, Max Mustermann"
    gross: str                  # z. B. "KOMMEN  07:42"
    text: str = ""              # z. B. "Heute: 0:00 h · Saldo: +6:01 h"
    lcd: list = field(default_factory=list)   # Seiten für LCD 1602: [(zeile1, zeile2), ...]
    dauer_ms: int = 5000


def lcd_text(text, ersatz=None):
    """Für 16 Zeichen: zu lange Texte durch eine kurze Fassung ersetzen statt abschneiden."""
    return text if text and len(text) <= 16 else (ersatz or t("lcd.karte_vorhalten"))


def sprache_anwenden(cfg, server_sprache=None):
    """Sprache des Terminals: config.ini [terminal] sprache, sonst Standardsprache des Servers."""
    return i18n.setze_standard(cfg["terminal"].get("sprache", "").strip() or server_sprache or i18n.QUELLE)


def _fmt(m):
    return calc.fmt_min(m) if m is not None else "?"


def meldung_aus_ergebnis(e: dict) -> Meldung:
    """Einheitliche Meldung aus dem Buchungsergebnis (lokal oder API-Antwort), in der Sprache des Terminals."""
    st = e.get("status")
    name = e.get("name", "")
    zeit = (e.get("ts") or "")[11:16]
    info, seite2 = "", None
    if e.get("heute_min") is not None:
        heute, saldo = _fmt(e["heute_min"]), calc.fmt_min(e.get("saldo_min") or 0, True)
        info = t("terminal.info", heute=heute, saldo=saldo)
        seite2 = (t("lcd.heute", wert=f"{heute:>8}"), t("lcd.saldo", wert=f"{saldo:>8}"))
    if st == "unbekannt":
        return Meldung("fehler", t("terminal.karte_unbekannt"), "✖",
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
        self.name = cfg["terminal"]["name"]

    def info(self):
        return {"firma": self.db.get_setting(self.con, "firma"), "sprache": self.db.get_setting(self.con, "sprache"),
                "begruessung": self.db.begruessung(self.con), "online": True}

    def stempeln(self, uid):
        db = self.db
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
        return t("terminal.status_lokal")

    def schliessen(self):
        self.con.close()


class RemoteBackend:
    """Client-Terminal: Buchung per HTTP an den Server, Offline-Puffer nur im RAM."""

    def __init__(self, cfg):
        c = cfg["client"]
        self.url = c["server_url"].rstrip("/")
        self.token = c["token"].strip()
        self.timeout = float(c.get("timeout_sekunden", "4"))
        self.puffer_datei = c.get("puffer", "/dev/shm/tapgrid_puffer.jsonl")
        self.ssl = None
        if self.url.startswith("https://"):
            ca = c.get("ca_datei", "")
            # Zertifikat des Servers gegen das eigene Stammzertifikat prüfen (aus tools/zertifikat.sh)
            self.ssl = ssl.create_default_context(cafile=ca if ca and os.path.exists(ca) else None)
        self.name = cfg["terminal"]["name"]
        self.sperrzeit_lokal = int(cfg["terminal"]["sperrzeit_sekunden"])
        self._lock = threading.Lock()
        self._zuletzt = {}           # uid -> Zeit, nur für Offline-Doppelbuchungsschutz
        self._info = {"firma": "", "begruessung": "", "sprache": "", "online": False}
        self._letzter_fehler = ""
        threading.Thread(target=self._sync_schleife, daemon=True).start()

    # -- HTTP
    def _anfrage(self, pfad, daten=None):
        req = urllib.request.Request(self.url + pfad, method="POST" if daten is not None else "GET",
                                     data=json.dumps(daten).encode() if daten is not None else None)
        req.add_header("Authorization", "Bearer " + self.token)
        req.add_header("X-Terminal-Info", f"v{VERSION} {os.uname().nodename}")
        if daten is not None:
            req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=self.timeout, context=self.ssl) as r:
            return json.loads(r.read().decode())

    def info(self):
        return dict(self._info)

    def status(self):
        n = self.offen()
        if self._info.get("online"):
            return t("terminal.status_verbunden", url=self.url) + (" · " + t("terminal.status_puffer", n=n) if n else "")
        return t("terminal.status_offline", n=n, fehler=self._letzter_fehler)

    def stempeln(self, uid):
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

    # -- Offline-Puffer (RAM)
    def _puffern(self, uid):
        jetzt = datetime.now()
        t0 = self._zuletzt.get(uid)
        if t0 and (jetzt - t0).total_seconds() < self.sperrzeit_lokal:
            return {"status": "gesperrt", "typ": None, "ts": t0.strftime("%Y-%m-%d %H:%M:%S"), "uid": uid,
                    "name": ""}
        self._zuletzt[uid] = jetzt
        with self._lock, open(self.puffer_datei, "a") as f:
            f.write(json.dumps({"uid": uid, "ts": jetzt.isoformat(timespec="seconds")}) + "\n")
        return {"status": "offline", "ts": jetzt.strftime("%Y-%m-%d %H:%M:%S"), "uid": uid}

    def offen(self):
        try:
            with open(self.puffer_datei) as f:
                return sum(1 for z in f if z.strip())
        except FileNotFoundError:
            return 0

    def _sync_schleife(self):
        while True:
            try:
                p = self._anfrage("/api/v1/ping")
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
        with self._lock:
            try:
                with open(self.puffer_datei) as f:
                    eintraege = [json.loads(z) for z in f if z.strip()]
            except FileNotFoundError:
                return
            rest = []
            for i, e in enumerate(eintraege):
                try:
                    self._anfrage("/api/v1/stempeln", e)
                except urllib.error.HTTPError as ex:
                    if ex.code == 400:           # vom Server abgelehnt (z. B. zu alt) -> verwerfen
                        continue
                    rest = eintraege[i:]
                    break
                except Exception:
                    rest = eintraege[i:]
                    break
            with open(self.puffer_datei, "w") as f:
                f.writelines(json.dumps(e) + "\n" for e in rest)

    def schliessen(self):
        pass


def backend_erzeugen(cfg):
    if cfg["allgemein"].get("modus", "server") == "client":
        return RemoteBackend(cfg)
    return LokalBackend(cfg)


# --------------------------------------------------------------------------- Kartenleser
class Leser(threading.Thread):
    """RC522 abfragen; ruft karte(uid) und status(text) auf (aus diesem Thread!)."""

    def __init__(self, cfg, karte, status):
        super().__init__(daemon=True)
        self.cfg, self.karte, self.status_cb = cfg, karte, status
        self._lauf = True

    def run(self):
        hw = self.cfg["hardware"]
        reader = None
        letzte_uid, zuletzt = None, 0.0
        while self._lauf:
            if reader is None:
                try:
                    from zeit.rfid_mfrc522 import RC522
                    reader = RC522(int(hw["spi_bus"]), int(hw["spi_device"]), int(hw["rst_gpio"]))
                    self.status_cb(t("terminal.leser_bereit", version=f"0x{reader.version():02X}"))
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
        self._lauf = False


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
