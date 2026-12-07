#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Echtzeit-Spiegelung der lokalen SQLite-Datenbank in eine externe Datenbank.

Ablauf:
  * Trigger in SQLite schreiben jede Änderung (Einfügen, Ändern, Löschen) als Eintrag in die
    Tabelle sync_outbox – auch wenn der Spiegel-Dienst gerade nicht läuft. Nichts geht verloren.
  * Dieser Dienst liest die Outbox etwa jede Sekunde, holt den aktuellen Datensatz und schreibt ihn
    per UPSERT (bzw. DELETE) in die externe Datenbank. Erst nach erfolgreichem Commit dort werden die
    Outbox-Einträge entfernt. Ist die externe Datenbank nicht erreichbar, wird später nachgeholt.
  * Beim ersten Start (oder mit --voll) werden alle Tabellen vollständig übertragen.

Ziele ([spiegel] typ):  postgresql (python3-psycopg2) | mariadb (python3-pymysql) | sqlite (Datei, z. B. NAS)
Passwort-Hashes, Terminal-Token und der Sitzungsschlüssel werden NICHT gespiegelt.

  python3 -m zeit.spiegel            # Dienst (systemd/tapgrid-spiegel.service)
  python3 -m zeit.spiegel --voll     # einmal alles übertragen
  python3 -m zeit.spiegel --status   # Rückstand anzeigen
  python3 -m zeit.spiegel --aus      # Trigger entfernen (Spiegelung abschalten)
"""
import argparse
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from zeit import config, db, i18n  # noqa: E402

# Tabelle -> Primärschlüssel; Spalten, die nie das Haus verlassen
TABELLEN = {
    "users": "id", "bookings": "id", "absences": "id", "holidays": "datum", "requests": "id",
    "audit": "id", "terminals": "id", "unknown_cards": "uid", "settings": "key", "mobile_geraete": "id",
    "tage": "id", "auftraege": "id", "auftrag_zeiten": "id",
}
GEHEIM = {"users": {"pw_hash"}, "terminals": {"token_hash"}, "mobile_geraete": {"schluessel", "code_hash"}}
# Einstellungen, die nicht gespiegelt werden (geheim bzw. Statusmeldungen des Spiegels selbst)
SETTINGS_FILTER = "{r}.key NOT IN ('secret_key') AND {r}.key NOT LIKE 'spiegel_%'"


# --------------------------------------------------------------------------- Trigger
def trigger_installieren(con):
    """Outbox-Tabelle und je Tabelle drei Trigger (INSERT, UPDATE, DELETE) anlegen.

    Jeder Trigger schreibt nur Tabellenname und Primärschlüssel in ``sync_outbox`` – den Inhalt holt
    der Dienst später frisch aus der Tabelle. Bei ``settings`` filtert eine WHEN-Bedingung den
    Sitzungsschlüssel und die eigenen Statuseinträge des Spiegels heraus (sonst würde jeder
    Statuseintrag einen neuen Outbox-Eintrag erzeugen). Idempotent: vorhandene Trigger werden ersetzt.
    """
    con.execute("""CREATE TABLE IF NOT EXISTS sync_outbox (
        id INTEGER PRIMARY KEY AUTOINCREMENT, tabelle TEXT NOT NULL, pk TEXT NOT NULL,
        ts TEXT NOT NULL DEFAULT (datetime('now','localtime')))""")
    for t, pk in TABELLEN.items():
        for art, ref in (("INSERT", "NEW"), ("UPDATE", "NEW"), ("DELETE", "OLD")):
            wenn = f" WHEN {SETTINGS_FILTER.format(r=ref)}" if t == "settings" else ""
            con.execute(f"DROP TRIGGER IF EXISTS spiegel_{t}_{art.lower()}")
            con.execute(f"CREATE TRIGGER spiegel_{t}_{art.lower()} AFTER {art} ON {t}{wenn} BEGIN "
                        f"INSERT INTO sync_outbox(tabelle, pk) VALUES ('{t}', {ref}.{pk}); END")
    con.commit()


def trigger_entfernen(con):
    """Alle Spiegel-Trigger löschen (``--aus``); die Outbox-Tabelle bleibt bestehen."""
    for t in TABELLEN:
        for art in ("insert", "update", "delete"):
            con.execute(f"DROP TRIGGER IF EXISTS spiegel_{t}_{art}")
    con.commit()


# --------------------------------------------------------------------------- Zielsysteme
class Ziel:
    """Gemeinsame Logik aller Zielsysteme; Unterklassen liefern Verbindung, Bezeichner-Quoting und UPSERT-Syntax.

    c: der Abschnitt ``[spiegel]`` aus ``config.ini``. Das Zielschema wird aus dem SQLite-Schema
    abgeleitet und bei neuen Spalten automatisch erweitert – nach einem tapGrid-Update muss am
    Zielsystem nichts angepasst werden.
    """
    q = '"'
    platzhalter = "%s"
    textschluessel = "TEXT"

    def __init__(self, c):
        self.c = c
        self.con = None

    def ident(self, name):
        """Tabellen- oder Spaltennamen für das Zielsystem in Anführungszeichen setzen."""
        return f"{self.q}{name}{self.q}"

    def typ(self, sqlite_typ, ist_pk):
        """SQLite-Typ in einen Typ des Zielsystems übersetzen (INTEGER → BIGINT, REAL → DOUBLE, sonst TEXT)."""
        t = (sqlite_typ or "").upper()
        if "INT" in t:
            return "BIGINT"
        if "REAL" in t:
            return "DOUBLE PRECISION"
        return self.textschluessel if ist_pk else "TEXT"

    def ausfuehren(self, sql, params=()):
        """SQL im Zielsystem ausführen und den Cursor zurückgeben."""
        cur = self.con.cursor()
        cur.execute(sql, params)
        return cur

    def vorhandene_spalten(self, tabelle):
        """Spaltennamen einer Tabelle im Zielsystem; leere Menge, wenn die Tabelle fehlt."""
        raise NotImplementedError

    def tabelle_anlegen(self, tabelle, spalten, pk):
        """Tabelle im Ziel anlegen oder fehlende Spalten ergänzen.

        spalten: ``[(name, sqlite_typ)]`` ohne geheime Spalten; pk: Name des Primärschlüssels.
        Spalten werden nie gelöscht oder geändert, damit eigene Auswertungen im Zielsystem nicht brechen.
        """
        vorhanden = self.vorhandene_spalten(tabelle)
        if not vorhanden:
            defs = ", ".join(f"{self.ident(n)} {self.typ(t, n == pk)}" for n, t in spalten)
            self.ausfuehren(f"CREATE TABLE {self.ident(tabelle)} ({defs}, PRIMARY KEY ({self.ident(pk)}))")
        else:
            for n, t in spalten:
                if n not in vorhanden:
                    self.ausfuehren(f"ALTER TABLE {self.ident(tabelle)} ADD COLUMN {self.ident(n)} {self.typ(t, False)}")

    def upsert_sql(self, tabelle, spalten, pk):
        """SQL für „einfügen oder ersetzen“ (PostgreSQL und SQLite: ``ON CONFLICT … DO UPDATE``)."""
        cols = ", ".join(self.ident(c) for c in spalten)
        ph = ", ".join([self.platzhalter] * len(spalten))
        upd = ", ".join(f"{self.ident(c)}=EXCLUDED.{self.ident(c)}" for c in spalten if c != pk)
        return (f"INSERT INTO {self.ident(tabelle)} ({cols}) VALUES ({ph}) "
                f"ON CONFLICT ({self.ident(pk)}) DO UPDATE SET {upd}")

    def upsert(self, tabelle, spalten, pk, werte):
        """Einen Datensatz einfügen oder aktualisieren."""
        self.ausfuehren(self.upsert_sql(tabelle, spalten, pk), werte)

    def loeschen(self, tabelle, pk, wert):
        """Einen Datensatz im Ziel löschen (er wurde lokal gelöscht)."""
        self.ausfuehren(f"DELETE FROM {self.ident(tabelle)} WHERE {self.ident(pk)}={self.platzhalter}", (wert,))

    def leeren(self, tabelle):
        """Alle Datensätze einer Zieltabelle löschen (vor der Vollübertragung)."""
        self.ausfuehren(f"DELETE FROM {self.ident(tabelle)}")

    def commit(self):
        """Transaktion im Ziel abschließen."""
        self.con.commit()

    def rollback(self):
        """Transaktion im Ziel verwerfen; Fehler (z. B. Verbindung schon weg) werden ignoriert."""
        try:
            self.con.rollback()
        except Exception:
            pass

    def schliessen(self):
        """Verbindung schließen; beim nächsten Schritt wird neu verbunden."""
        try:
            self.con.close()
        except Exception:
            pass
        self.con = None


class PostgresZiel(Ziel):
    """Ziel PostgreSQL über psycopg2; optional in ein eigenes Schema (``[spiegel] schema``)."""
    def verbinden(self):
        """Verbindung aufbauen (5 s Zeitlimit, SSL nach ``[spiegel] ssl``) und ggf. Schema anlegen und auswählen."""
        import psycopg2
        c = self.c
        self.con = psycopg2.connect(host=c["host"], port=int(c.get("port") or 5432), dbname=c["datenbank"],
                                    user=c["benutzer"], password=c["passwort"], connect_timeout=5,
                                    sslmode=c.get("ssl", "prefer"))
        schema = c.get("schema", "").strip()
        if schema:
            self.ausfuehren(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
            self.ausfuehren(f'SET search_path TO "{schema}"')
            self.commit()

    def vorhandene_spalten(self, tabelle):
        """Spalten über ``information_schema`` im aktuellen Schema."""
        cur = self.ausfuehren("SELECT column_name FROM information_schema.columns "
                              "WHERE table_name=%s AND table_schema=current_schema()", (tabelle,))
        return {r[0] for r in cur.fetchall()}


class MariaDBZiel(Ziel):
    """Ziel MariaDB/MySQL über PyMySQL; Bezeichner in Backticks, Text-Primärschlüssel als ``VARCHAR(191)``
    (Indexgrenze bei utf8mb4).

    """
    q = "`"
    textschluessel = "VARCHAR(191)"   # Primärschlüssel aus Text braucht feste Länge

    def typ(self, sqlite_typ, ist_pk):
        """Wie :meth:`Ziel.typ`, aber ``DOUBLE`` statt ``DOUBLE PRECISION``."""
        t = super().typ(sqlite_typ, ist_pk)
        return "DOUBLE" if t == "DOUBLE PRECISION" else t

    def verbinden(self):
        """Verbindung mit utf8mb4 (Umlaute, Emojis in Notizen) und ohne Autocommit aufbauen."""
        import pymysql
        c = self.c
        self.con = pymysql.connect(host=c["host"], port=int(c.get("port") or 3306), database=c["datenbank"],
                                   user=c["benutzer"], password=c["passwort"], connect_timeout=5,
                                   charset="utf8mb4", autocommit=False,
                                   ssl={"ssl": {}} if config.ja(c.get("ssl", "nein")) else None)

    def vorhandene_spalten(self, tabelle):
        """Spalten über ``information_schema`` in der aktuellen Datenbank."""
        cur = self.ausfuehren("SELECT column_name FROM information_schema.columns "
                              "WHERE table_name=%s AND table_schema=DATABASE()", (tabelle,))
        return {r[0] for r in cur.fetchall()}

    def upsert_sql(self, tabelle, spalten, pk):
        """UPSERT in MariaDB-Syntax (``ON DUPLICATE KEY UPDATE``)."""
        cols = ", ".join(self.ident(c) for c in spalten)
        ph = ", ".join(["%s"] * len(spalten))
        upd = ", ".join(f"{self.ident(c)}=VALUES({self.ident(c)})" for c in spalten if c != pk)
        return f"INSERT INTO {self.ident(tabelle)} ({cols}) VALUES ({ph}) ON DUPLICATE KEY UPDATE {upd}"


class SQLiteZiel(Ziel):
    """Ziel ist eine zweite SQLite-Datei, z. B. auf einem NAS – einfachste Form einer laufend aktuellen Kopie."""
    platzhalter = "?"

    def verbinden(self):
        """Zieldatei öffnen (wird angelegt, wenn sie fehlt)."""
        import sqlite3
        self.con = sqlite3.connect(self.c["datei"], timeout=10)

    def typ(self, sqlite_typ, ist_pk):
        """Typen bleiben wie in der Quelle."""
        return sqlite_typ or "TEXT"

    def vorhandene_spalten(self, tabelle):
        """Spalten über ``PRAGMA table_info``."""
        return {r[1] for r in self.ausfuehren(f'PRAGMA table_info("{tabelle}")').fetchall()}


ZIELE = {"postgresql": PostgresZiel, "mariadb": MariaDBZiel, "mysql": MariaDBZiel, "sqlite": SQLiteZiel}


# --------------------------------------------------------------------------- Spiegel
class Spiegel:
    """Der Spiegel-Dienst: liest die Outbox und überträgt die Änderungen ins Ziel.

    cfg: geladene Konfiguration; lokal/ziel: für Tests austauschbar. Beim Anlegen werden Datenbank
    und Trigger sichergestellt.
    """
    def __init__(self, cfg, lokal=None, ziel=None):
        self.c = cfg["spiegel"]
        self.lokal = lokal or db.connect()
        db.init(self.lokal)
        trigger_installieren(self.lokal)
        self.ziel = ziel or ZIELE[self.c.get("typ", "postgresql")](self.c)
        self.intervall = int(self.c.get("intervall_ms", "1000")) / 1000
        self.schema = {}
        self._lauf = True

    def _spalten(self, tabelle):
        """Spalten einer lokalen Tabelle ohne die geheimen (zwischengespeichert)."""
        if tabelle not in self.schema:
            alle = [(r["name"], r["type"]) for r in self.lokal.execute(f"PRAGMA table_info({tabelle})")]
            self.schema[tabelle] = [(n, t) for n, t in alle if n not in GEHEIM.get(tabelle, set())]
        return self.schema[tabelle]

    def _verbinden(self):
        """Zum Ziel verbinden, falls nötig, und dabei alle Zieltabellen anlegen bzw. ergänzen."""
        if self.ziel.con is None:
            self.ziel.verbinden()
            for t, pk in TABELLEN.items():
                self.ziel.tabelle_anlegen(t, self._spalten(t), pk)
            self.ziel.commit()

    def _zeile(self, tabelle, pk_wert):
        """Aktueller Inhalt eines Datensatzes: ``(spaltennamen, werte)``; werte ist ``None``, wenn er gelöscht wurde."""
        pk = TABELLEN[tabelle]
        namen = [n for n, _ in self._spalten(tabelle)]
        sql = f"SELECT {', '.join(namen)} FROM {tabelle} WHERE {pk}=?"
        if tabelle == "settings":
            sql += " AND " + SETTINGS_FILTER.format(r="settings")
        r = self.lokal.execute(sql, (pk_wert,)).fetchone()
        return namen, (tuple(r) if r else None)

    def voll(self):
        """Alle Tabellen komplett übertragen; das Ziel wird vorher geleert. Gibt die Zahl der Datensätze zurück.

        Läuft in einer einzigen Transaktion im Ziel: Scheitert sie, bleibt der alte Stand dort erhalten.
        Danach ist die Outbox erledigt und ``spiegel_voll_am`` wird gesetzt.
        """
        self._verbinden()
        anzahl = 0
        try:
            for t, pk in TABELLEN.items():
                namen = [n for n, _ in self._spalten(t)]
                self.ziel.leeren(t)
                sql = f"SELECT {', '.join(namen)} FROM {t}"
                if t == "settings":
                    sql += " WHERE " + SETTINGS_FILTER.format(r="settings")
                for r in self.lokal.execute(sql):
                    self.ziel.upsert(t, namen, pk, tuple(r))
                    anzahl += 1
            self.ziel.commit()
        except Exception:
            self.ziel.rollback()
            raise
        # Outbox ist damit erledigt
        self.lokal.execute("DELETE FROM sync_outbox")
        db.set_setting(self.lokal, "spiegel_voll_am", db.now_str())
        self.lokal.commit()
        return anzahl

    def schritt(self, limit=500):
        """Bis zu ``limit`` Outbox-Einträge übertragen; gibt die Zahl verarbeiteter Einträge zurück.

        Mehrere Änderungen desselben Datensatzes werden zusammengefasst – übertragen wird nur sein
        aktueller Stand (oder das Löschen). Die Outbox-Einträge werden erst nach dem Commit im Ziel
        entfernt; bricht die Verbindung vorher ab, wird der Block beim nächsten Mal erneut übertragen
        (UPSERT macht das unschädlich).
        """
        rows = self.lokal.execute("SELECT id, tabelle, pk FROM sync_outbox ORDER BY id LIMIT ?", (limit,)).fetchall()
        if not rows:
            return 0
        self._verbinden()
        erledigt = {}
        for r in rows:                         # pro Datensatz nur der neueste Stand zählt
            erledigt[(r["tabelle"], r["pk"])] = r["id"]
        try:
            for (t, pk_wert) in erledigt:
                if t not in TABELLEN:
                    continue
                namen, werte = self._zeile(t, pk_wert)
                if werte is None:
                    self.ziel.loeschen(t, TABELLEN[t], pk_wert)
                else:
                    self.ziel.upsert(t, namen, TABELLEN[t], werte)
            self.ziel.commit()
        except Exception:
            self.ziel.rollback()
            raise
        self.lokal.execute("DELETE FROM sync_outbox WHERE id<=?", (rows[-1]["id"],))
        self.lokal.commit()
        return len(rows)

    def rueckstand(self):
        """Zahl der noch nicht übertragenen Outbox-Einträge."""
        return self.lokal.execute("SELECT count(*) FROM sync_outbox").fetchone()[0]

    def _status(self, text):
        """Zustand für die Weboberfläche in ``settings.spiegel_status`` ablegen (``ok|zeit|rückstand`` oder
        ``fehler|seit|rückstand|meldung``).

        """
        db.set_setting(self.lokal, "spiegel_status", text)
        self.lokal.commit()

    def laufen(self):
        """Hauptschleife des Dienstes bis SIGTERM.

        Beim ersten Start Vollübertragung, danach Outbox-Schritte; ist nichts zu tun, wird
        ``intervall_ms`` gewartet. Bei einem Fehler (Ziel nicht erreichbar) wird die Verbindung
        geschlossen, der Fehler einmal ausgegeben und alle 10 s neu versucht – lokal geht dabei nichts
        verloren, die Outbox wächst nur. Alle 10 s wird der Status für die Weboberfläche aktualisiert.
        """
        try:
            signal.signal(signal.SIGTERM, lambda *_: setattr(self, "_lauf", False))
        except ValueError:                           # im Thread des eingebauten Servers (Windows)
            pass
        if not db.get_setting(self.lokal, "spiegel_voll_am"):
            try:
                n = self.voll()
                print(f"Erstübertragung: {n} Datensätze")
            except Exception as e:
                print("Erstübertragung fehlgeschlagen, neuer Versuch folgt:", e)
                self.ziel.schliessen()
        fehler_seit = None
        letzter_status = 0.0
        while self._lauf:
            try:
                if not db.get_setting(self.lokal, "spiegel_voll_am"):
                    self.voll()
                n = self.schritt()
                if fehler_seit:
                    print("Externe Datenbank wieder erreichbar")
                    fehler_seit = None
                if time.monotonic() - letzter_status > 10:
                    self._status(f"ok|{db.now_str()}|{self.rueckstand()}")
                    letzter_status = time.monotonic()
                if n == 0:
                    time.sleep(self.intervall)
            except Exception as e:
                self.ziel.rollback()
                self.ziel.schliessen()
                if not fehler_seit:
                    fehler_seit = db.now_str()
                    print("Externe Datenbank nicht erreichbar:", e)
                self._status(f"fehler|{fehler_seit}|{self.rueckstand()}|{str(e)[:200]}")
                time.sleep(10)
        self.ziel.schliessen()


def status_text(con):
    """Zustand der Spiegelung für die Weboberfläche: ``(zustand, text)`` oder ``None``, wenn sie nie lief.

    zustand: ``ok``; ``warn``, wenn der letzte Erfolg über 60 s zurückliegt (Dienst steht?);
    ``error`` mit Fehlermeldung und Rückstand.
    """
    s = db.get_setting(con, "spiegel_status")
    if not s:
        return None
    teile = s.split("|")
    if teile[0] == "ok":
        zeit = datetime.fromisoformat(teile[1])
        alt = (datetime.now() - zeit).total_seconds() > 60
        return ("warn" if alt else "ok",
                i18n.t("spiegel.alt" if alt else "spiegel.ok", zeit=i18n.datum(zeit, "datum_zeit_sek"), n=teile[2]))
    return ("error", i18n.t("spiegel.fehler", seit=teile[1], n=teile[2], fehler=teile[3] if len(teile) > 3 else ""))


def main():
    """Kommandozeile: Dienst, ``--voll``, ``--status`` oder ``--aus`` (siehe Moduldokumentation)."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--voll", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--aus", action="store_true")
    a = ap.parse_args()
    cfg = config.load()
    if a.aus:
        con = db.connect()
        trigger_entfernen(con)
        con.execute("DELETE FROM sync_outbox")
        db.set_setting(con, "spiegel_voll_am", "")
        con.commit()
        print("Spiegelung abgeschaltet (Trigger entfernt).")
        return
    if not config.ja(cfg["spiegel"].get("aktiv", "nein")):
        sys.exit("Spiegelung ist in config.ini nicht aktiviert ([spiegel] aktiv = ja).")
    s = Spiegel(cfg)
    if a.status:
        print("Rückstand:", s.rueckstand(), "| Status:", status_text(s.lokal))
    elif a.voll:
        print("Übertragen:", s.voll())
    else:
        s.laufen()


if __name__ == "__main__":
    main()
