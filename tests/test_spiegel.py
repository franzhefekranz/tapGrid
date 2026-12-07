# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Test der Echtzeit-Spiegelung: SQLite-Ziel immer; PostgreSQL, wenn ein Server erreichbar ist
(ohne psycopg2 über psql, damit die erzeugten SQL-Befehle echt gegen PostgreSQL geprüft werden).

   PG_TEST="-h /tmp/pg -p 5499 -U pg -d zeit" python3 tests/test_spiegel.py
"""
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

T = tempfile.mkdtemp()
Path(T, "c.ini").write_text(f"[allgemein]\ndatenbank={T}/lokal.db\n[spiegel]\naktiv=ja\ntyp=sqlite\ndatei={T}/ziel.db\n")
os.environ["ZEIT_CONFIG"] = f"{T}/c.ini"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from zeit import config, db, spiegel  # noqa: E402


class PsqlZiel(spiegel.PostgresZiel):
    """Wie PostgresZiel, aber über das Kommandozeilenprogramm psql (Test ohne psycopg2)."""

    def __init__(self, c, args):
        super().__init__(c)
        self.args = args.split()
        self.kaputt = False

    def _lit(self, v):
        if v is None:
            return "NULL"
        if isinstance(v, (int, float)):
            return repr(v)
        return "'" + str(v).replace("'", "''") + "'"

    def _sql(self, sql, params):
        teile = sql.split("%s")
        return teile[0] + "".join(self._lit(p) + t for p, t in zip(params, teile[1:]))

    def verbinden(self):
        if self.kaputt:
            raise ConnectionError("Ziel absichtlich nicht erreichbar")
        self.con, self.buf = True, []

    def ausfuehren(self, sql, params=()):
        s = self._sql(sql, params)
        if s.lstrip().upper().startswith("SELECT"):
            out = subprocess.run(["psql", *self.args, "-At", "-v", "ON_ERROR_STOP=1", "-c", s],
                                 capture_output=True, text=True, check=True).stdout
            rows = [tuple(z.split("|")) for z in out.splitlines() if z]
            return type("C", (), {"fetchall": lambda self_: rows})()
        self.buf.append(s)

    def commit(self):
        if self.buf:
            skript = "BEGIN;\n" + ";\n".join(self.buf) + ";\nCOMMIT;"
            subprocess.run(["psql", *self.args, "-q", "-v", "ON_ERROR_STOP=1"], input=skript,
                           capture_output=True, text=True, check=True)
        self.buf = []

    def rollback(self):
        self.buf = []

    def abfrage(self, sql):
        return subprocess.run(["psql", *self.args, "-At", "-c", sql], capture_output=True, text=True,
                              check=True).stdout.strip()


def daten(con):
    """Beispieldaten mit Sonderzeichen (Apostroph im Namen) und geheimen Spalten."""
    con.execute("INSERT INTO users(vorname,nachname,username,pw_hash,role,rfid_uid) VALUES "
                "('Max','O''Brien','max','GEHEIM','mitarbeiter','04A1')")
    con.execute("INSERT INTO bookings(user_id,ts,typ) VALUES (1,'2026-12-01 07:30:00','in')")
    con.commit()


def pruefe(s, zaehle, wert):
    """Gemeinsamer Ablauf für jedes Ziel: Erstübertragung, Einfügen, Ändern, Löschen, neue Spalte, geheime Spalten
    bleiben draußen.

    """
    cfgs = config.load()
    # 1. Erstübertragung
    n = s.voll()
    assert n > 5, n
    assert zaehle("bookings") == 1 and wert("SELECT nachname FROM users WHERE id=1") == "O'Brien"
    # Geheimes bleibt draußen
    assert "pw_hash" not in s.ziel.vorhandene_spalten("users")
    assert wert("SELECT count(*) FROM settings WHERE key='secret_key'") == "0"
    # 2. Live-Änderungen
    s.lokal.execute("INSERT INTO bookings(user_id,ts,typ) VALUES (1,'2026-12-01 16:00:00','out')")
    s.lokal.execute("UPDATE users SET nachname='Becker' WHERE id=1")
    s.lokal.commit()
    assert s.rueckstand() == 2
    s.schritt()
    assert s.rueckstand() == 0 and zaehle("bookings") == 2 and wert("SELECT nachname FROM users WHERE id=1") == "Becker"
    # 3. Löschen
    s.lokal.execute("DELETE FROM bookings WHERE typ='out'")
    s.lokal.commit()
    s.schritt()
    assert zaehle("bookings") == 1
    # 4. Status-Einstellungen des Spiegels erzeugen keine Outbox-Einträge
    db.set_setting(s.lokal, "spiegel_status", "ok|x|0")
    s.lokal.commit()
    assert s.rueckstand() == 0
    # 5. Neue Spalte in SQLite -> wird im Ziel ergänzt
    s.lokal.execute("ALTER TABLE bookings ADD COLUMN geraet TEXT")
    s.lokal.execute("UPDATE bookings SET geraet='T1'")
    s.lokal.commit()
    s.schema.clear()
    s.ziel.schliessen()
    s.schritt()
    assert wert("SELECT geraet FROM bookings") == "T1"


def main():
    # --- SQLite-Ziel
    """SQLite-Ziel immer testen, PostgreSQL nur mit ``PG_TEST``."""
    cfg = config.load()
    lokal = db.connect()
    db.init(lokal)
    daten(lokal)
    s = spiegel.Spiegel(cfg, lokal=lokal)
    zc = lambda: sqlite3.connect(f"{T}/ziel.db")  # noqa: E731
    pruefe(s, lambda t: zc().execute(f"SELECT count(*) FROM {t}").fetchone()[0],
           lambda q: str(zc().execute(q).fetchone()[0]))
    # Ausfall: Ziel nicht erreichbar -> Outbox bleibt, später nachgeholt
    s.ziel.schliessen()
    s.ziel.c = dict(s.ziel.c, datei="/nicht/vorhanden/ziel.db")
    s.lokal.execute("INSERT INTO bookings(user_id,ts,typ) VALUES (1,'2026-12-02 07:00:00','in')")
    s.lokal.commit()
    try:
        s.schritt()
        raise AssertionError("hätte fehlschlagen müssen")
    except sqlite3.OperationalError:
        s.ziel.schliessen()
    assert s.rueckstand() == 1
    s.ziel.c = dict(s.ziel.c, datei=f"{T}/ziel.db")
    s.schritt()
    assert s.rueckstand() == 0 and zc().execute("SELECT count(*) FROM bookings").fetchone()[0] == 2
    print("SQLite-Ziel OK")

    # --- PostgreSQL-Ziel (echter Server)
    pg = os.environ.get("PG_TEST")
    if not pg:
        print("PostgreSQL übersprungen (PG_TEST nicht gesetzt)")
        return
    lokal2 = db.connect(f"{T}/lokal2.db")
    db.init(lokal2)
    daten(lokal2)
    z = PsqlZiel(dict(cfg["spiegel"]), pg)
    for t in spiegel.TABELLEN:
        z.abfrage(f'DROP TABLE IF EXISTS "{t}"')
    s2 = spiegel.Spiegel(cfg, lokal=lokal2, ziel=z)
    pruefe(s2, lambda t: int(z.abfrage(f'SELECT count(*) FROM "{t}"')),
           lambda q: z.abfrage(q.replace("settings", '"settings"').replace("key=", '"key"=')))
    z.kaputt = True
    z.schliessen()
    s2.lokal.execute("INSERT INTO bookings(user_id,ts,typ) VALUES (1,'2026-12-03 07:00:00','in')")
    s2.lokal.commit()
    try:
        s2.schritt()
        raise AssertionError("hätte fehlschlagen müssen")
    except ConnectionError:
        pass
    assert s2.rueckstand() == 1
    z.kaputt = False
    s2.schritt()
    assert s2.rueckstand() == 0 and int(z.abfrage('SELECT count(*) FROM "bookings"')) == 2
    print("Spalten in PostgreSQL:", z.abfrage("SELECT string_agg(column_name||':'||data_type, ', ') FROM "
                                              "information_schema.columns WHERE table_name='bookings'"))
    print("PostgreSQL-Ziel OK")


if __name__ == "__main__":
    main()
