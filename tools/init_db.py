#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Datenbank anlegen und ersten Administrator erstellen.

    python3 tools/init_db.py                 # fragt Benutzername/Passwort ab
    python3 tools/init_db.py --demo          # zusätzlich Demo-Mitarbeiter + Buchungen (nur zum Testen!)
"""
import argparse
import getpass
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from werkzeug.security import generate_password_hash  # noqa: E402

from zeit import db  # noqa: E402


def main():
    """Datenbank anlegen/migrieren und einen Administrator anlegen (Benutzername und Passwort werden abgefragt, wenn
    sie nicht übergeben wurden).

    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--admin", default=None, help="Benutzername des Admins")
    ap.add_argument("--passwort", default=None)
    ap.add_argument("--demo", action="store_true", help="Demo-Daten anlegen")
    ap.add_argument("--db", default=None, help="Pfad zur Datenbank (sonst aus config.ini)")
    a = ap.parse_args()

    con = db.connect(a.db)
    db.init(con)
    print("Datenbank:", a.db or db.db_path())
    if con.execute("SELECT count(*) FROM users WHERE role='admin'").fetchone()[0] == 0:
        name = a.admin or input("Benutzername Administrator [admin]: ").strip() or "admin"
        pw = a.passwort or getpass.getpass("Passwort (min. 8 Zeichen): ")
        if len(pw) < 8:
            sys.exit("Passwort zu kurz.")
        con.execute("INSERT INTO users(vorname, nachname, username, pw_hash, role, pw_aendern, soll_woche_min) "
                    "VALUES ('System','Administrator',?,?,'admin',0,0)", (name.lower(), generate_password_hash(pw)))
        con.commit()
        print(f"Administrator '{name}' angelegt.")
    else:
        print("Es existiert bereits ein Administrator.")
    if a.demo:
        demo(con)


def demo(con):
    """Demo-Daten: drei Mitarbeiter (Passwort ``demo1234``) mit Karten und Buchungen der letzten Wochen – nur zum
    Ausprobieren.

    """
    pw = generate_password_hash("demo1234")
    leute = [("1001", "Max", "Mustermann", "max", "mitarbeiter", "04A1B2C3"),
             ("1002", "Erika", "Musterfrau", "erika", "mitarbeiter", "04D5E6F7"),
             ("2001", "Hanna", "Personal", "hr", "hr", "0499AABB")]
    start = date.today().replace(day=1) - timedelta(days=40)
    for nr, vn, nn, un, rolle, uid in leute:
        con.execute("INSERT OR IGNORE INTO users(personalnr, vorname, nachname, username, pw_hash, role, rfid_uid, "
                    "eintritt, pw_aendern) VALUES (?,?,?,?,?,?,?,?,0)", (nr, vn, nn, un, pw, rolle, uid, start.isoformat()))
    random.seed(1)
    for u in con.execute("SELECT * FROM users WHERE role!='admin'").fetchall():
        d = start
        while d < date.today():
            if d.weekday() < 5 and random.random() > 0.05:
                k = datetime.combine(d, datetime.min.time()) + timedelta(hours=7, minutes=random.randint(30, 75))
                g = k + timedelta(hours=8, minutes=random.randint(15, 75))
                for ts, typ in ((k, "in"), (g, "out")):
                    con.execute("INSERT INTO bookings(user_id, ts, typ, terminal) VALUES (?,?,?,'Demo')",
                                (u["id"], ts.strftime("%Y-%m-%d %H:%M:%S"), typ))
            d += timedelta(days=1)
    con.commit()
    print("Demo-Daten angelegt: Benutzer max / erika / hr, Passwort demo1234")


if __name__ == "__main__":
    main()
