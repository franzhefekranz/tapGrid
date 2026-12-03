# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Tests ohne Hardware:  python3 -m pytest tests  oder  python3 tests/test_alles.py"""
import os
import re
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

TMP = tempfile.mkdtemp()
Path(TMP, "config.ini").write_text(f"[allgemein]\ndatenbank = {TMP}/t.db\n[web]\nhttps = nein\n"
                                  f"[client]\npuffer = {TMP}/puffer.jsonl\n")
os.environ["ZEIT_CONFIG"] = f"{TMP}/config.ini"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from werkzeug.security import generate_password_hash  # noqa: E402

from zeit import calc, db  # noqa: E402


def setup_db():
    con = db.connect()
    db.init(con)
    pw = generate_password_hash("geheim123")
    for un, rolle, uid in (("admin", "admin", None), ("hr", "hr", "AA01"), ("max", "mitarbeiter", "04A1B2C3"),
                           ("eva", "mitarbeiter", "04FFFF01"), ("sam", "selbst", "05050505")):
        con.execute("INSERT INTO users(vorname,nachname,username,pw_hash,role,rfid_uid,eintritt,pw_aendern) "
                    "VALUES (?,?,?,?,?,?,?,0)", (un.title(), "Test", un, pw, rolle, uid, "2026-01-01"))
    con.commit()
    return con


def test_feiertage():
    assert calc.ostersonntag(2026) == date(2026, 4, 5)
    assert calc.ostersonntag(2027) == date(2027, 3, 28)
    f = calc.gesetzliche_feiertage(2026, "BY")
    assert f[date(2026, 6, 4)] == "Fronleichnam"
    assert date(2026, 10, 31) not in f
    assert calc.gesetzliche_feiertage(2026, "SN")[date(2026, 11, 18)] == "Buß- und Bettag"


def test_pause():
    assert calc.gesetzliche_pause(6 * 60) == 0
    assert calc.gesetzliche_pause(6 * 60 + 1) == 30
    assert calc.gesetzliche_pause(9 * 60 + 1) == 45


def test_stempeln_und_auswertung(con):
    u = con.execute("SELECT * FROM users WHERE username='max'").fetchone()
    t0 = datetime(2026, 11, 30, 7, 30)   # Montag
    assert db.stempeln(con, "04a1b2c3", "T", jetzt=t0).typ == "in"
    assert db.stempeln(con, "04A1B2C3", "T", jetzt=t0 + timedelta(seconds=20)).status == "gesperrt"
    assert db.stempeln(con, "04A1B2C3", "T", jetzt=t0 + timedelta(hours=4)).typ == "out"
    assert db.stempeln(con, "04A1B2C3", "T", jetzt=t0 + timedelta(hours=4, minutes=15)).typ == "in"
    assert db.stempeln(con, "04A1B2C3", "T", jetzt=t0 + timedelta(hours=8, minutes=45)).typ == "out"
    assert db.stempeln(con, "DEADBEEF", "T", jetzt=t0).status == "unbekannt"
    aw = calc.auswertung(con, u, date(2026, 11, 30), date(2026, 11, 30), jetzt=datetime(2026, 12, 1, 12))
    t = aw["tage"][0]
    assert round(t["brutto"]) == 510 and round(t["pause"]) == 15 and t["abzug"] == 15, t
    assert round(t["netto"]) == 495 and round(t["soll"]) == 480 and round(t["diff"]) == 15
    # vergessenes Gehen -> nächster Tag wieder Kommen
    assert db.stempeln(con, "04FFFF01", jetzt=datetime(2026, 11, 2, 8)).typ == "in"
    assert db.stempeln(con, "04FFFF01", jetzt=datetime(2026, 11, 3, 8)).typ == "in"
    eva = con.execute("SELECT * FROM users WHERE username='eva'").fetchone()
    aw = calc.auswertung(con, eva, date(2026, 11, 2), date(2026, 11, 2), jetzt=datetime(2026, 11, 4))
    assert aw["tage"][0]["fehler"], aw["tage"][0]


def login(c, name):
    c.get("/logout")
    r = c.get("/login")
    tok = re.search(r'name="csrf" value="([0-9a-f]+)"', r.get_data(as_text=True)).group(1)
    r = c.post("/login", data={"username": name, "password": "geheim123", "csrf": tok})
    assert r.status_code == 302, r.get_data(as_text=True)[:400]
    r = c.get("/passwort")   # nach Login gibt es ein neues CSRF-Token
    return re.search(r'name="csrf" value="([0-9a-f]+)"', r.get_data(as_text=True)).group(1)


def test_web(con):
    from web.app import app
    app.config["TESTING"] = True
    c = app.test_client()
    ids = {r["username"]: r["id"] for r in con.execute("SELECT id, username FROM users")}

    tok = login(c, "max")
    for url in ("/", "/zeiten", "/zeiten?monat=2026-11", "/antraege", "/passwort"):
        assert c.get(url).status_code == 200, url
    assert c.get(f"/zeiten?user={ids['eva']}").status_code == 403
    for url in ("/v/mitarbeiter", "/v/anwesenheit", "/v/antraege", "/a/einstellungen", "/a/protokoll"):
        assert c.get(url).status_code == 403, url
    for fmt in ("csv", "xlsx", "pdf"):
        r = c.get(f"/export?von=2026-11-01&bis=2026-11-30&format={fmt}")
        assert r.status_code == 200 and len(r.data) > 100, fmt
    assert c.get("/export?von=2026-11-01&bis=2026-11-30&user=alle").status_code == 403
    r = c.post("/antraege", data={"csrf": tok, "art": "buchung", "datum": "2026-11-27", "zeit": "07:45",
                                  "typ": "in", "begruendung": "Karte vergessen"})
    assert r.status_code == 302
    assert c.post("/antraege", data={"art": "buchung"}).status_code == 400   # ohne CSRF

    tok = login(c, "hr")
    for url in ("/v/mitarbeiter", "/v/anwesenheit", "/v/antraege", "/v/karten", "/v/feiertage",
                f"/zeiten?user={ids['max']}", f"/v/tag/{ids['max']}/2026-11-30", "/v/mitarbeiter/neu"):
        assert c.get(url).status_code == 200, url
    assert c.get(f"/v/mitarbeiter/{ids['admin']}").status_code == 403         # HR darf Admin nicht bearbeiten
    assert c.get("/a/einstellungen").status_code == 403
    r = c.post("/v/mitarbeiter/neu", data={"csrf": tok, "vorname": "Neu", "nachname": "Ling", "username": "neu",
                                          "passwort": "startpass1", "role": "admin", "soll_woche": "40"})
    assert r.status_code == 403                                                  # HR darf keine Admins anlegen
    r = c.post("/v/mitarbeiter/neu", data={"csrf": tok, "vorname": "Neu", "nachname": "Ling", "username": "neu",
                                          "passwort": "startpass1", "role": "mitarbeiter", "soll_woche": "20",
                                          "arbeitstage": ["1", "2", "3"], "rfid_uid": "DEADBEEF", "aktiv": "1"})
    assert r.status_code == 302
    assert con.execute("SELECT count(*) FROM unknown_cards WHERE uid='DEADBEEF'").fetchone()[0] == 0
    rid = con.execute("SELECT id FROM requests").fetchone()[0]
    assert c.post("/v/antraege", data={"csrf": tok, "rid": rid, "aktion": "genehmigen"}).status_code == 302
    assert con.execute("SELECT count(*) FROM bookings WHERE quelle='antrag'").fetchone()[0] == 1
    bid = con.execute("SELECT id FROM bookings WHERE user_id=? AND geloescht=0 ORDER BY ts DESC", (ids["max"],)).fetchone()[0]
    r = c.post(f"/v/tag/{ids['max']}/2026-11-30", data={"csrf": tok, "aktion": "aendern", "bid": bid,
                                                        "zeit": "16:30", "typ": "out", "grund": "Test"})
    assert r.status_code == 302
    assert con.execute("SELECT geloescht FROM bookings WHERE id=?", (bid,)).fetchone()[0] == 1
    r = c.post("/v/abwesenheit", data={"csrf": tok, "user": ids["eva"], "von": "2026-12-21", "bis": "2027-01-08",
                                       "art": "urlaub"})
    assert r.status_code == 302
    n = con.execute("SELECT count(*) FROM absences WHERE user_id=?", (ids["eva"],)).fetchone()[0]
    assert n == 12, n   # 15 Werktage minus 25.12., 1.1., 6.1. (Bayern)
    for fmt in ("csv", "xlsx", "pdf"):
        assert c.get(f"/export?von=2026-11-01&bis=2026-11-30&format={fmt}&user=alle").status_code == 200

    tok = login(c, "admin")
    for url in ("/a/einstellungen", "/a/protokoll", f"/v/mitarbeiter/{ids['hr']}", "/a/backup"):
        assert c.get(url).status_code == 200, url
    assert c.post("/a/einstellungen", data={"csrf": tok, "firma": "ACME", "bundesland": "NW",
                                            "offen_max_stunden": "14", "begruessung": "Hallo"}).status_code == 302
    assert db.get_setting(con, "firma") == "ACME"
    print("Protokolleinträge:", con.execute("SELECT count(*) FROM audit").fetchone()[0])


def test_migration():
    """Datenbank im alten Format (3 Rollen, ohne Validierung) wird beim Start umgebaut."""
    import sqlite3
    alt = Path(TMP, "alt.db")
    c = sqlite3.connect(alt)
    alt_schema = db.SCHEMA.replace("'mitarbeiter','selbst','hr','admin'", "'mitarbeiter','hr','admin'")
    alt_schema = alt_schema.replace("""    validiert  INTEGER NOT NULL DEFAULT 1,   -- 0 = selbst erfasst, wartet auf HR
    validiert_von INTEGER,
    validiert_am  TEXT,
""", "")
    c.executescript(alt_schema)
    c.execute("INSERT INTO users(vorname,nachname,username,pw_hash,role) VALUES ('A','B','x','h','hr')")
    c.execute("INSERT INTO bookings(user_id,ts,typ) VALUES (1,'2026-11-02 08:00:00','in')")
    c.commit(); c.close()
    con = db.connect(alt)
    db.init(con)
    con.execute("UPDATE users SET role='selbst' WHERE id=1")
    assert con.execute("SELECT validiert FROM bookings").fetchone()[0] == 1
    con.close()


def test_selbst_und_validierung(con):
    from web.app import app
    c = app.test_client()
    ids = {r["username"]: r["id"] for r in con.execute("SELECT id, username FROM users")}
    tok = login(c, "max")
    assert c.get("/erfassen").status_code == 403              # normaler Mitarbeiter darf nicht
    tok = login(c, "sam")
    assert c.get("/erfassen").status_code == 200
    assert c.post("/erfassen", data={"csrf": tok, "aktion": "neu", "datum": "2026-11-30", "zeit": "08:00",
                                     "typ": "in", "notiz": "Außentermin"}).status_code == 302
    assert c.post("/erfassen", data={"csrf": tok, "aktion": "neu", "datum": "2026-11-30", "zeit": "16:30",
                                     "typ": "out"}).status_code == 302
    rows = con.execute("SELECT * FROM bookings WHERE user_id=? ORDER BY ts", (ids["sam"],)).fetchall()
    assert len(rows) == 2 and all(r["validiert"] == 0 for r in rows)
    # Pausenabzug wurde in test_web per Einstellungsformular ausgeschaltet -> 8:30 netto
    aw = calc.auswertung(con, con.execute("SELECT * FROM users WHERE id=?", (ids["sam"],)).fetchone(),
                         date(2026, 11, 30), date(2026, 11, 30))
    assert aw["summe"]["unvalidiert"] == 2 and round(aw["summe"]["netto"]) == 510, (aw["summe"], aw["tage"][0]["bloecke"])
    # eigenen Eintrag ändern ist erlaubt, solange nicht validiert
    assert c.post("/erfassen", data={"csrf": tok, "aktion": "aendern", "bid": rows[1]["id"], "zeit": "16:45",
                                     "typ": "out", "datum": "2026-11-30"}).status_code == 302
    assert c.get("/v/validierung").status_code == 403
    tok = login(c, "hr")
    r = c.get("/v/validierung")
    assert r.status_code == 200 and "Außentermin" in r.get_data(as_text=True)
    c.post("/v/validierung", data={"csrf": tok, "aktion": "validieren", "bid": [rows[0]["id"]]})
    c.post("/v/validierung", data={"csrf": tok, "aktion": "ablehnen", "bid": [rows[1]["id"]], "grund": "zu spät"})
    a, b = [con.execute("SELECT * FROM bookings WHERE id=?", (x["id"],)).fetchone() for x in rows]
    assert a["validiert"] == 1 and a["validiert_von"] == ids["hr"] and b["geloescht"] == 1
    # HR korrigiert eigene Buchungen nicht selbst
    assert c.get(f"/v/tag/{ids['hr']}/2026-11-30").status_code == 302
    tok = login(c, "sam")
    assert c.post("/erfassen", data={"csrf": tok, "aktion": "loeschen", "bid": a["id"],
                                     "datum": "2026-11-30"}).status_code == 302
    assert con.execute("SELECT count(*) FROM bookings WHERE id=?", (a["id"],)).fetchone()[0] == 1   # validiert -> bleibt


def test_api_und_client(con):
    import threading
    from werkzeug.serving import make_server
    from web.app import app
    c = app.test_client()
    tok = login(c, "admin")
    r = c.post("/a/terminals", data={"csrf": tok, "aktion": "neu", "name": "Werkstatt"})
    token = re.search(r"token = ([A-Za-z0-9_-]+)", r.get_data(as_text=True)).group(1)
    assert c.post("/api/v1/stempeln", json={"uid": "04A1B2C3"}).status_code == 401
    h = {"Authorization": "Bearer " + token}
    assert c.get("/api/v1/ping", headers=h).get_json()["terminal"] == "Werkstatt"
    j = c.post("/api/v1/stempeln", json={"uid": "05050505"}, headers=h).get_json()
    assert j["status"] == "ok" and j["typ"] in ("in", "out") and "saldo_min" in j
    assert c.post("/api/v1/stempeln", json={"uid": "05050505", "ts": "2020-01-01T08:00:00"}, headers=h).status_code == 400
    # echter HTTP-Client (wie auf dem Terminal) gegen laufenden Server
    srv = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    from zeit import config
    from terminal import kern
    cfg = config.load()
    cfg["allgemein"]["modus"] = "client"
    cfg["client"]["server_url"] = "http://127.0.0.1:1"          # erst nicht erreichbar
    cfg["client"]["token"] = token
    be = kern.RemoteBackend(cfg)
    e = be.stempeln("04FFFF01")
    assert e["status"] == "offline" and be.offen() == 1, e
    assert be.stempeln("04FFFF01")["status"] == "gesperrt"      # offline-Doppelbuchungsschutz
    assert kern.meldung_aus_ergebnis(e).art == "offline"
    be.url = f"http://127.0.0.1:{srv.server_port}"
    be._nachreichen()
    assert be.offen() == 0
    nach = con.execute("SELECT * FROM bookings WHERE notiz='offline nachgereicht'").fetchall()
    assert len(nach) == 1 and nach[0]["terminal"] == "Werkstatt"
    e2 = be.stempeln("DEAD0001")
    assert e2["status"] == "unbekannt" and kern.meldung_aus_ergebnis(e2).art == "fehler"
    srv.shutdown()


def test_lcd_kodierung():
    from terminal.lcd1602 import LCD1602
    l = LCD1602.__new__(LCD1602)
    assert l._kodiere("Grüß") == [71, 114, 0xF5, 0xE2]


def test_sprachen(con):
    """Englische Oberfläche: alle Seiten ohne deutsche Reste und ohne rohe Schlüssel."""
    from web.app import app
    from zeit import i18n
    from terminal import kern
    assert "en" in i18n.sprachen() and i18n.sprachen()["en"] == "English"
    c = app.test_client()
    ids = {r["username"]: r["id"] for r in con.execute("SELECT id, username FROM users")}
    login(c, "admin")
    assert c.get("/sprache/en?next=/").status_code == 302
    roh = re.compile(r"\b(nav|dash|allg|spalte|meld|erf|ma|tag|val|einst|term|antrag|vantrag|zeiten|export|"
                     r"karten|anw|ft|pw|prot|typ|status|quelle|abw|rolle)\.[a-z_]+\b")
    deutsch = ("Übersicht", "Anträge", "Speichern", "Abmelden", "Kommen", "Gehen", "Feiertage", "Bearbeiten", "Urlaub")
    seiten = ["/", "/zeiten?monat=2026-11", "/antraege", "/passwort", "/erfassen", "/v/mitarbeiter", "/v/anwesenheit",
              "/v/antraege", "/v/karten", "/v/feiertage?jahr=2026", "/v/validierung", f"/v/tag/{ids['max']}/2026-11-30",
              "/v/mitarbeiter/neu", f"/zeiten?user={ids['max']}&monat=2026-11", "/a/einstellungen", "/a/protokoll",
              "/a/terminals"]
    for url in seiten:
        r = c.get(url)
        assert r.status_code == 200, url
        html = re.sub(r"<[^>]+>", " ", r.get_data(as_text=True))
        html = html.replace("Deutsch", "")
        assert not roh.search(html), (url, roh.search(html).group(0))
        for w in deutsch:
            assert w not in html, (url, w)
    assert "Overview" in c.get("/").get_data(as_text=True)
    r = c.get("/export?von=2026-11-01&bis=2026-11-30&format=csv")
    kopf = r.data.decode("utf-8-sig").splitlines()[0]
    assert kopf.startswith("Employee no.,Name,Date,Day,Entries"), kopf
    for fmt in ("xlsx", "pdf"):
        assert c.get(f"/export?von=2026-11-01&bis=2026-11-30&format={fmt}").status_code == 200
    # Benutzerwahl bleibt gespeichert
    assert con.execute("SELECT sprache FROM users WHERE username='admin'").fetchone()[0] == "en"
    c.get("/sprache/de")
    assert "Übersicht" in c.get("/").get_data(as_text=True)
    # Terminal-Meldungen
    i18n.zuruecksetzen()
    i18n.setze_standard("en")
    m = kern.meldung_aus_ergebnis({"status": "ok", "typ": "in", "ts": "2026-11-30 07:42:00", "name": "Max",
                                   "heute_min": 0, "saldo_min": 361})
    assert "CLOCK IN" in m.gross and all(len(z) <= 16 for s in m.lcd for z in s), m
    i18n.setze_standard("de")
    assert kern.meldung_aus_ergebnis({"status": "unbekannt", "uid": "AB"}).titel == "Karte unbekannt"


if __name__ == "__main__":
    test_migration()
    test_lcd_kodierung()
    con = setup_db()
    test_feiertage()
    test_pause()
    test_stempeln_und_auswertung(con)
    test_web(con)
    test_selbst_und_validierung(con)
    test_api_und_client(con)
    test_sprachen(con)
    print("ALLE TESTS OK")
