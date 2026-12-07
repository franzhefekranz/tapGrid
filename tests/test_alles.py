# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Tests ohne Hardware:  python3 -m pytest tests  oder  python3 tests/test_alles.py"""
import io
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

TMP = tempfile.mkdtemp()
Path(TMP, "config.ini").write_text(f"[allgemein]\ndatenbank = {TMP}/t.db\n[web]\nhttps = nein\n"
                                  f"[client]\npuffer = {TMP}/puffer.jsonl\n")
os.environ["ZEIT_CONFIG"] = f"{TMP}/config.ini"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from werkzeug.security import generate_password_hash  # noqa: E402

from zeit import calc, db  # noqa: E402


def setup_db():
    """Testdatenbank mit fünf Benutzern (admin, hr, max, eva, sam – Passwort ``geheim123``) und einem Terminal."""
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
    """Mit dem Flask-Testclient als ``name`` anmelden (CSRF-Token von der Anmeldeseite holen)."""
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
    ping = c.get("/api/v1/ping", headers=h).get_json()
    assert ping["terminal"] == "Werkstatt" and ping["stundenformat"] in ("dezimal", "hhmm")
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
    assert be.puffer_datei == f"{TMP}/puffer.jsonl"
    e = be.stempeln("04FFFF01")
    assert e["status"] == "offline" and be.offen() == 1, e
    assert be.stempeln("04FFFF01")["status"] == "gesperrt"      # offline-Doppelbuchungsschutz
    with open(be.puffer_datei, "a") as f:                       # halbe Zeile wie nach einem Stromausfall
        f.write('{"uid": "04FF')
    assert be.offen() == 1
    assert ("RAM" in be.status()) != be.puffer_dauerhaft
    be._zuletzt.clear()
    assert be.stempeln("04FFFF01")["status"] == "offline" and be.offen() == 2   # neue Zeile trotz halber
    lines = open(be.puffer_datei).read().splitlines()
    assert lines[1] == '{"uid": "04FF' and json.loads(lines[2])["uid"] == "04FFFF01"
    with open(be.puffer_datei, "w") as f:                       # zurück auf eine Buchung
        f.write(lines[0] + "\n")
    assert kern.meldung_aus_ergebnis(e).art == "offline"
    # ohne sichere Uhr gepuffert: nach dem ersten Ping über die Serverzeit datiert (gleicher Start) …
    import time as _time
    with open(be.puffer_datei, "a") as f:
        f.write("\n" + json.dumps({"uid": "04A1B2C3", "ts": "2001-01-01T00:00:00", "sicher": False,
                            "boot": be._boot, "mono": _time.monotonic() - 120}) + "\n")
    be.url = f"http://127.0.0.1:{srv.server_port}"
    be._ref = (datetime.now(), _time.monotonic())
    be._nachreichen()
    assert be.offen() == 0 and not os.path.exists(be.puffer_datei + ".neu")
    nach = con.execute("SELECT * FROM bookings WHERE notiz='offline nachgereicht'").fetchall()
    assert len(nach) == 2 and {n["terminal"] for n in nach} == {"Werkstatt"}
    ts_max = con.execute("SELECT ts FROM bookings b JOIN users u ON u.id=b.user_id "
                         "WHERE u.rfid_uid='04A1B2C3' ORDER BY b.id DESC").fetchone()[0]
    assert abs((datetime.fromisoformat(ts_max) - (datetime.now() - timedelta(seconds=120))).total_seconds()) < 5
    # … nach einem Neustart dagegen nicht mehr: dann mit Hinweis „Uhrzeit unsicher“
    with open(be.puffer_datei, "a") as f:
        f.write(json.dumps({"uid": "05050505", "ts": (datetime.now() - timedelta(hours=1)).isoformat(timespec="seconds"),
                            "sicher": False, "boot": "anderer-start", "mono": 5.0}) + "\n")
    be._nachreichen()
    assert be.offen() == 0
    assert con.execute("SELECT count(*) FROM bookings WHERE notiz LIKE '%unsicher%'").fetchone()[0] == 1
    e2 = be.stempeln("DEAD0001")
    assert e2["status"] == "unbekannt" and kern.meldung_aus_ergebnis(e2).art == "fehler"
    srv.shutdown()


def test_puffer_ort():
    from terminal import kern
    assert kern.puffer_ort("/dev/shm/x.jsonl") == ("/dev/shm/x.jsonl", False)
    assert kern.dateisystem("/dev/shm") == "tmpfs" and kern.dateisystem("/proc/self") == "proc"
    datei, dauerhaft = kern.puffer_ort(f"{TMP}/p/x.jsonl")
    assert datei == f"{TMP}/p/x.jsonl" and dauerhaft == (kern.dateisystem(TMP) not in kern.FLUECHTIG)
    if kern.dateisystem("/var/lib") in kern.FLUECHTIG:           # wie auf dem Client mit Overlay
        assert kern.puffer_ort(kern.PUFFER_STANDARD) == (kern.PUFFER_RAM, False)
    if os.geteuid() != 0:
        assert kern.puffer_ort("/proc/nicht/da.jsonl") == (kern.PUFFER_RAM, False)


def test_anzeige_ohne_desktop():
    from terminal import anzeige
    tc = {"drehung": "180", "mauszeiger": "nein"}
    env = {}
    assert anzeige.einrichten(tc, env, "linux", "/dev/dri/card1", True) == "eglfs"
    assert env["QT_QPA_EGLFS_ROTATION"] == "180" and env["QT_QPA_EGLFS_HIDECURSOR"] == "1"
    assert env["QT_QPA_EVDEV_TOUCHSCREEN_PARAMETERS"] == "rotate=180"
    env = {}
    assert anzeige.einrichten({"drehung": "270"}, env, "linux", "/dev/dri/card0", False) == "linuxfb"
    assert env["QT_QPA_PLATFORM"] == "linuxfb:rotation=270"
    env = {}
    assert anzeige.einrichten({}, env, "linux", "", None) == "linuxfb" and "ROTATION" not in str(env)
    assert anzeige.einrichten({}, {"DISPLAY": ":0"}, "linux", "/dev/dri/card1", True) == ""
    assert anzeige.einrichten({}, {"WAYLAND_DISPLAY": "w"}, "linux", "/dev/dri/card1", True) == ""
    assert anzeige.einrichten({}, {"QT_QPA_PLATFORM": "offscreen"}, "linux") == ""
    d = Path(TMP, "drm")
    for name, st in (("card0-Writeback-1", "disconnected"), ("card1-DSI-1", "connected")):
        (d / name).mkdir(parents=True)
        (d / name / "status").write_text(st + "\n")
    assert anzeige.drm_karte(str(d)) == "/dev/dri/card1"
    leer = Path(TMP, "drm_leer")                   # nur GPU ohne Ausgang (Server ohne Display)
    (leer / "card0-HDMI-A-1").mkdir(parents=True)
    (leer / "card0-HDMI-A-1" / "status").write_text("disconnected\n")
    assert anzeige.drm_karte(str(leer)) == ""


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

def test_mobil(con):
    """Handy koppeln, offline gepufferte Buchungen übertragen, Manipulation erkennen, Zeitzonen."""
    from web.app import app
    from zeit import mobil
    c = app.test_client()
    pw = generate_password_hash("geheim123")
    con.execute("INSERT INTO users(vorname,nachname,username,pw_hash,role,eintritt,pw_aendern) "
                "VALUES ('Mia','Test','mia',?,'mitarbeiter','2026-01-01',0)", (pw,))
    con.commit()
    mia = con.execute("SELECT * FROM users WHERE username='mia'").fetchone()
    assert c.post("/api/mobil/koppeln", json={"code": "X"}).status_code == 403          # ausgeschaltet
    db.set_setting(con, "mobil_aktiv", "1")
    con.commit()
    tok = login(c, "hr")
    r = c.post("/v/mobil", data={"csrf": tok, "aktion": "koppeln", "user": mia["id"], "name": "Pixel Mia"})
    code = re.search(r'monospace">([A-Z0-9]{4} [A-Z0-9]{4})<', r.get_data(as_text=True)).group(1)
    assert c.get("/ca.crt").status_code in (200, 404)
    assert c.get("/mobil/").status_code == 200 and c.get("/mobil/sw.js").headers["Service-Worker-Allowed"] == "/mobil/"
    assert c.post("/api/mobil/koppeln", json={"code": "FALSCH12", "ms": mobil.server_ms()}).status_code == 400
    jetzt = mobil.server_ms()
    k = c.post("/api/mobil/koppeln", json={"code": code.lower(), "ms": jetzt}).get_json()
    assert k["name"] == "Mia Test" and len(k["schluessel"]) == 64
    assert c.post("/api/mobil/koppeln", json={"code": code, "ms": jetzt}).status_code == 400   # nur einmal
    gid, key = k["geraet"], k["schluessel"]
    # Kopplung gestern, seitdem offline
    con.execute("UPDATE mobile_geraete SET letzte_sync_ms=letzte_sync_ms-86400000 WHERE id=?", (gid,))
    con.commit()
    kette = {"seq": 0, "hash": ""}

    def eintrag(typ, ms, tz="Asia/Shanghai", off=480, aendern=None):
        e = {"seq": kette["seq"] + 1, "typ": typ, "ms": ms, "tz": tz, "offset": off, "vorher": kette["hash"],
             "quelle": "knopf", "tag": ""}
        e["mac"] = mobil.signatur(key, e)
        kette["seq"], kette["hash"] = e["seq"], mobil.fingerabdruck(e)
        if aendern:
            e.update(aendern)
        return e

    def sync(eintraege, versatz_ms=0, mac=None):
        ms = mobil.server_ms() + versatz_ms
        m = mac or mobil.signatur(key, {"seq": "sync", "typ": gid, "ms": ms})
        return c.post("/api/mobil/sync", json={"geraet": gid, "ms": ms, "mac": m, "eintraege": eintraege})

    h = 3600000
    jetzt = mobil.server_ms()
    e1, e2 = eintrag("in", jetzt - 5 * h), eintrag("out", jetzt - 2 * h)       # Montage in Shanghai, 3 h
    erg = sync([e1, e2]).get_json()
    assert erg["neu"] == 2 and erg["pruefen"] == 0 and erg["bis_seq"] == 2, erg
    assert sync([e1, e2]).get_json()["neu"] == 0                                # doppelt gesendet -> nur bestätigt
    rows = con.execute("SELECT * FROM bookings WHERE user_id=? ORDER BY id", (mia["id"],)).fetchall()
    assert all(r["validiert"] == 1 and r["stichprobe"] == 0 and r["quelle"] == "mobil" for r in rows)
    ort = datetime.fromtimestamp(e1["ms"] / 1000, timezone.utc).replace(tzinfo=None) + timedelta(hours=8)
    assert rows[0]["ts"] == ort.strftime("%Y-%m-%d %H:%M:%S"), (rows[0]["ts"], ort)  # Ortszeit Shanghai
    assert mobil.ortszeit_text(rows[0]) == "Shanghai (UTC+8)"
    d0 = date.fromisoformat(rows[0]["ts"][:10])
    aw = calc.auswertung(con, mia, d0 - timedelta(days=1), d0 + timedelta(days=1))
    assert round(sum(t["brutto"] for t in aw["tage"])) == 180, [t["brutto"] for t in aw["tage"]]
    # Manipulation: Zeit nach dem Signieren geändert, Eintrag gelöscht (Lücke), Uhr verstellt
    e3 = eintrag("in", jetzt - 90 * 60, aendern={"ms": jetzt - 120 * 60})
    eintrag("out", jetzt - 60 * 60)                                             # geht "verloren"
    e5 = eintrag("in", jetzt - 30 * 60)
    erg = sync([e3, e5]).get_json()
    assert erg["neu"] == 2 and erg["pruefen"] == 2, erg
    n3, n5 = con.execute("SELECT notiz, validiert FROM bookings WHERE user_id=? ORDER BY id DESC LIMIT 2",
                         (mia["id"],)).fetchall()[::-1]
    assert "Signatur" in n3["notiz"] and n3["validiert"] == 0, n3["notiz"]
    assert "Lücke" in n5["notiz"] and "gleiche Buchungsart" in n5["notiz"], n5["notiz"]
    e6 = eintrag("out", jetzt - 10 * 60)
    erg = sync([e6], versatz_ms=-15 * 60000).get_json()                         # Handyuhr 15 min zurück
    assert erg["pruefen"] == 1
    assert "verstellt" in con.execute("SELECT notiz FROM bookings WHERE user_id=? ORDER BY id DESC",
                                      (mia["id"],)).fetchone()["notiz"]
    # falsche Signatur der Anfrage, gesperrtes Handy
    assert sync([], mac="00" * 32).status_code == 401
    tok = login(c, "hr")
    c.post("/v/mobil", data={"csrf": tok, "aktion": "sperren", "gid": gid})
    assert sync([]).status_code == 403
    c.post("/v/mobil", data={"csrf": tok, "aktion": "freigeben", "gid": gid})
    assert sync([]).status_code == 200
    # Stichprobe: HR sieht die neuen mobilen Buchungen und markiert sie als angesehen
    r = c.get("/v/mobil").get_data(as_text=True)
    assert "Shanghai (UTC+8)" in r and "Pixel Mia" in r
    ids = [r_["id"] for r_ in con.execute("SELECT id FROM bookings WHERE user_id=?", (mia["id"],))]
    c.post("/v/mobil", data={"csrf": tok, "aktion": "angesehen", "bid": ids})
    assert con.execute("SELECT count(*) FROM bookings WHERE user_id=? AND stichprobe=0", (mia["id"],)).fetchone()[0] == 0
    assert c.get(f"/v/tag/{mia['id']}/{d0}").status_code == 200
    r = c.get(f"/export?von={d0 - timedelta(days=1)}&bis={d0 + timedelta(days=1)}&format=csv&user={mia['id']}")
    assert r.status_code == 200 and "Shanghai (UTC+8)" in r.get_data(as_text=True), r.get_data(as_text=True)[:300]
    assert c.get(f"/export?von={d0}&bis={d0}&format=pdf&user={mia['id']}").status_code == 200


def test_kartennummer(con):
    """USB-Leser: dezimal/rückwärts getippte UIDs finden dieselbe Karte; kern-Funktionen vorhanden."""
    from zeit import kartennummer as kn
    assert kn.umrechnen("3569595041") == "A1B2C3D4"                 # dezimal, rückwärts (auto)
    assert kn.umrechnen("2712847316", "dez") == "A1B2C3D4"
    assert kn.umrechnen("d4:c3:b2:a1", "hex_umgekehrt") == "A1B2C3D4"
    assert kn.umrechnen("04a1b2c3") == "04A1B2C3"                   # 8 Ziffern/Buchstaben = Hex
    assert kn.umrechnen("12345678") == "12345678"                   # 8 Ziffern bleiben Hex (4 Byte)
    assert kn.kandidaten("A1B2C3D4") == ["A1B2C3D4", "D4C3B2A1"]
    seven = "04112233445566"
    assert kn.umrechnen(str(int.from_bytes(bytes.fromhex(seven)[::-1], "big"))) == seven   # 7-Byte-UID (NTAG)
    pw = generate_password_hash("geheim123")
    con.execute("INSERT INTO users(vorname,nachname,username,pw_hash,role,rfid_uid,eintritt,pw_aendern) "
                "VALUES ('Udo','Usb','udo',?,'mitarbeiter','A1B2C3D4','2026-01-01',0)", (pw,))
    con.commit()
    for roh in ("3569595041", "2712847316", "a1b2c3d4", "D4C3B2A1"):   # alle Leser-Schreibweisen
        e = db.stempeln(con, roh, "PC", sperrzeit=0)
        assert e.status == "ok" and e.user["username"] == "udo" and e.uid == "A1B2C3D4", (roh, e.status, e.uid)
    e = db.stempeln(con, "1234567890", "PC")
    assert e.status == "unbekannt" and e.uid == kn.umrechnen("1234567890")
    # alle in den Terminals benutzten kern.*-Namen existieren (Leser, backend_erzeugen, lcd_erzeugen …)
    import re as _re
    from terminal import kern
    for datei in (Path(__file__).resolve().parent.parent / "terminal").glob("*.py"):
        for name in _re.findall(r"kern\.([A-Za-z_]+)", datei.read_text(encoding="utf-8")):
            assert hasattr(kern, name), f"{datei.name}: kern.{name} fehlt"
    from zeit import config
    cfg = config.load()
    cfg["terminal"]["uid_format"] = "dez"
    assert kern.uid_aufbereiten(cfg, " 2712847316 ") == "A1B2C3D4"


def test_st7789():
    """Farbdisplay: RGB565-Umwandlung, Bildschirme, Befehlsfolge des Treibers (mit Attrappen statt Hardware)."""
    import types
    from PIL import Image
    from terminal import st7789
    rot = Image.new("RGB", (2, 1), (255, 0, 0))
    assert st7789.rgb565(rot) == b"\xf8\x00\xf8\x00"
    a = st7789.Farbanzeige()
    from datetime import datetime as _dt
    assert a.bild_ruhe(_dt(2026, 12, 7, 7, 42), "Mo 07.12.", "Karte vorhalten", False).size == (240, 280)
    assert a.bild_meldung("kommen", "KOMMEN  07:42", "Guten Morgen, Max", "Heute: 0:00 h").getpixel((5, 5)) == (26, 127, 55)
    # Treiber mit Attrappen für spidev und gpiozero: Befehle und Fenster mit Panel-Versatz prüfen
    gesendet = []

    class Spi:
        def open(self, *a): pass
        def writebytes(self, b): gesendet.append(("cmd", bytes(b)))
        def writebytes2(self, b): gesendet.append(("data", bytes(b)))
        def close(self): pass

    class Pin:
        def __init__(self, *a): self.value = 0
        def on(self): self.value = 1
        def off(self): self.value = 0
        def close(self): pass

    alt = {k: sys.modules.get(k) for k in ("spidev", "gpiozero")}
    sys.modules["spidev"] = types.SimpleNamespace(SpiDev=Spi)
    sys.modules["gpiozero"] = types.SimpleNamespace(DigitalOutputDevice=Pin)
    try:
        import time as _t
        schlafen, _t.sleep = _t.sleep, lambda s: None
        try:
            tr = st7789.ST7789(drehung=0)
            gesendet.clear()
            tr.bild(Image.new("RGB", (240, 280), (0, 0, 255)))
        finally:
            _t.sleep = schlafen
    finally:
        for k, v in alt.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    assert gesendet[0] == ("cmd", bytes([st7789.CASET])) and gesendet[1] == ("data", bytes([0, 0, 0, 239]))
    assert gesendet[3] == ("data", bytes([0, 20, 1, 43]))            # Zeilen 20 … 299 (Versatz 20)
    assert len(gesendet[-1][1]) == 240 * 280 * 2 and gesendet[-1][1][:2] == b"\x00\x1f"
    quer = st7789.Farbanzeige(breite=280, hoehe=240)
    assert quer.bild_ruhe(_dt(2026, 12, 7, 7, 42), "Mo", "x").size == (280, 240)


def test_auftraege_und_montage(con):
    """Montageeinsatz ohne Pausenabzug, Aufträge (anlegen, CSV-Import), Stundenzuordnung, Auswertung, Rechte."""
    from web.app import app
    from zeit import auftraege
    c = app.test_client()
    ids = {r["username"]: r["id"] for r in con.execute("SELECT id, username FROM users")}
    alt_pause = db.get_setting(con, "pausenabzug")
    db.set_setting(con, "pausenabzug", "1")
    db.set_setting(con, "auftraege_aktiv", "1")
    db.set_setting(con, "montage_mitarbeiter", "1")
    eva = con.execute("SELECT * FROM users WHERE id=?", (ids["eva"],)).fetchone()
    tag = date(2026, 11, 25)
    for ts, typ in (("07:00", "in"), ("15:30", "out")):
        con.execute("INSERT INTO bookings(user_id, ts, typ, quelle) VALUES (?,?,?,'terminal')",
                    (eva["id"], f"{tag} {ts}:00", typ))
    con.commit()
    t0 = calc.auswertung(con, eva, tag, tag)["tage"][0]
    assert t0["brutto"] == 510 and t0["abzug"] == 30 and t0["netto"] == 480 and not t0["montage"]

    # Dauer-Eingaben
    assert [auftraege.minuten_lesen(x) for x in ("2:30", "2,5", "1.5h", "45m", "3", "0", "abc", "25")] == \
        [150, 150, 90, 45, 180, None, None, None]

    # HR: Aufträge anlegen und per CSV importieren (Kopfzeile mit ERP-Namen, Semikolon, Windows-1252)
    tok = login(c, "hr")
    assert c.post("/v/auftraege", data={"csrf": tok, "aktion": "neu", "nummer": "A-1001",
                                        "bezeichnung": "Heizung Müller", "kunde": "Müller"}).status_code == 302
    csv_daten = ("Auftragsnr;Beschreibung;Kunde;Status\r\nA-1001;Heizung Müller EG;Müller;offen\r\n"
                 "A-1002;Lüftung Halle 3;Schmidt GmbH;offen\r\nA-0999;Altauftrag;Meier;erledigt\r\n;ohne Nummer;;\r\n")
    r = c.post("/v/auftraege", data={"csrf": tok, "aktion": "import",
                                     "datei": (io.BytesIO(csv_daten.encode("cp1252")), "auftraege.csv")},
               content_type="multipart/form-data")
    assert r.status_code == 302
    a = {r["nummer"]: r for r in con.execute("SELECT * FROM auftraege")}
    assert a["A-1001"]["bezeichnung"] == "Heizung Müller EG" and a["A-1002"]["kunde"] == "Schmidt GmbH"
    assert a["A-0999"]["aktiv"] == 0 and len(a) == 3
    # ohne Kopfzeile, Komma getrennt
    erg = auftraege.csv_import(con, "B-1,Wartung,Kunde X\nB-2,Service,Kunde Y\n".encode())
    assert erg["neu"] == 2, erg
    con.commit()

    # Mitarbeiterin: eigener Tag – Montage und Zuordnung
    tok = login(c, "eva")
    assert c.get("/v/auftraege").status_code == 403
    assert c.get(f"/tag/{tag}").status_code == 200
    assert c.get(f"/tag/{tag}?user={ids['max']}").status_code == 403
    assert c.post(f"/tag/{tag}", data={"csrf": tok, "aktion": "montage", "montage": "1"}).status_code == 302
    t1 = calc.auswertung(con, eva, tag, tag)["tage"][0]
    assert t1["montage"] and t1["abzug"] == 0 and t1["netto"] == 510
    for nr, dauer in (("A-1001", "5:30"), ("A-1002", "3")):
        assert c.post(f"/tag/{tag}", data={"csrf": tok, "aktion": "zuordnen", "auftrag": a[nr]["id"],
                                           "dauer": dauer, "notiz": "Montage"}).status_code == 302
    # abgeschlossener Auftrag, ungültige Dauer und Zukunft werden abgelehnt
    for daten in ({"auftrag": a["A-0999"]["id"], "dauer": "1"}, {"auftrag": a["A-1001"]["id"], "dauer": "x"}):
        c.post(f"/tag/{tag}", data={"csrf": tok, "aktion": "zuordnen", **daten})
    zukunft = date.today() + timedelta(days=3)
    c.post(f"/tag/{zukunft}", data={"csrf": tok, "aktion": "zuordnen", "auftrag": a["A-1001"]["id"], "dauer": "1"})
    assert con.execute("SELECT COUNT(*) FROM auftrag_zeiten").fetchone()[0] == 2
    t2 = calc.auswertung(con, eva, tag, tag)["tage"][0]
    assert t2["auftrag_min"] == 510
    seite = c.get(f"/zeiten?monat={tag:%Y-%m}").get_data(as_text=True)
    assert "🔧" in seite and "8,50" in seite      # Stunden dezimal (Standard)
    # Montage am eigenen Tag nicht erlaubt, wenn ausgeschaltet
    db.set_setting(con, "montage_mitarbeiter", "0")
    con.commit()
    assert c.post(f"/tag/{tag}", data={"csrf": tok, "aktion": "montage"}).status_code == 403
    # Export der Monatszeiten nennt den Montageeinsatz
    assert "Montageeinsatz".encode() in c.get(f"/export?von={tag}&bis={tag}&format=csv").data

    # HR: Auswertung und Export, Zuordnung entfernen
    tok = login(c, "hr")
    r = c.get(f"/v/auftraege/auswertung?von=2026-11-01&bis=2026-11-30")
    assert r.status_code == 200 and "A-1002" in r.get_data(as_text=True)
    aw = auftraege.auswertung(con, date(2026, 11, 1), date(2026, 11, 30), a["A-1001"]["id"])
    assert aw["summe"] == 330 and len(aw["je_mitarbeiter"]) == 1
    r = c.get("/v/auftraege/auswertung?von=2026-11-01&bis=2026-11-30&format=csv")
    assert r.status_code == 200 and b"A-1001" in r.data and b"5,50" in r.data
    r = c.get("/v/auftraege/auswertung?von=2026-11-01&bis=2026-11-30&format=xlsx")
    assert r.status_code == 200 and r.data[:2] == b"PK"
    zid = con.execute("SELECT id FROM auftrag_zeiten WHERE auftrag_id=?", (a["A-1002"]["id"],)).fetchone()[0]
    assert c.post(f"/tag/{tag}?user={ids['eva']}", data={"csrf": tok, "aktion": "entfernen",
                                                        "zid": zid}).status_code == 302
    assert c.post(f"/tag/{tag}?user={ids['eva']}", data={"csrf": tok, "aktion": "montage"}).status_code == 302
    assert calc.auswertung(con, eva, tag, tag)["tage"][0]["abzug"] == 30
    assert c.post("/v/auftraege", data={"csrf": tok, "aktion": "abschliessen",
                                        "id": a["A-1001"]["id"]}).status_code == 302
    assert con.execute("SELECT aktiv FROM auftraege WHERE nummer='A-1001'").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM audit WHERE aktion LIKE 'auftrag%' OR aktion='montage'").fetchone()[0] >= 6
    db.set_setting(con, "pausenabzug", alt_pause)
    db.set_setting(con, "montage_mitarbeiter", "1")
    con.commit()


def test_mobil_auftraege_datei_einzelplatz(con):
    """Auftrag beim Stempeln am Handy, automatische Zuordnung je Block, Datei-Import, CORS, Einzelplatz."""
    import json as _json
    from web.app import app
    from zeit import mobil
    c = app.test_client()
    con.execute("INSERT INTO users(vorname,nachname,username,pw_hash,role,eintritt,pw_aendern) "
                "VALUES ('Otto','Monteur','otto',?,'mitarbeiter','2026-01-01',0)", (generate_password_hash("geheim123"),))
    db.set_setting(con, "mobil_aktiv", "1")
    db.set_setting(con, "auftraege_aktiv", "1")
    con.commit()
    otto = con.execute("SELECT * FROM users WHERE username='otto'").fetchone()
    tok = login(c, "hr")
    r = c.post("/v/mobil", data={"csrf": tok, "aktion": "koppeln", "user": otto["id"], "name": "Handy Otto"})
    code = re.search(r'monospace">([A-Z0-9]{4} [A-Z0-9]{4})<', r.get_data(as_text=True)).group(1)
    k = c.post("/api/mobil/koppeln", json={"code": code, "ms": mobil.server_ms()}).get_json()
    gid, key = k["geraet"], k["schluessel"]
    con.execute("UPDATE mobile_geraete SET letzte_sync_ms=letzte_sync_ms-86400000 WHERE id=?", (gid,))  # seit gestern offline
    con.commit()
    kette = {"seq": 0, "hash": ""}

    def eintrag(typ, ms, auftrag=None):
        e = {"seq": kette["seq"] + 1, "typ": typ, "ms": ms, "tz": "Europe/Berlin", "offset": 60,
             "vorher": kette["hash"], "quelle": "knopf", "tag": ""}
        if auftrag is not None:              # neue App: Feld immer da; alte App: ohne Feld
            e["auftrag"] = auftrag
        e["mac"] = mobil.signatur(key, e)
        kette["seq"], kette["hash"] = e["seq"], mobil.fingerabdruck(e)
        return e

    h, jetzt = 3600000, mobil.server_ms()
    eintraege = [eintrag("in", jetzt - 4 * h, "A-1002"), eintrag("out", jetzt - 2 * h, ""),
                 eintrag("in", jetzt - 2 * h + 1000, "B-1"), eintrag("out", jetzt - h, ""),
                 eintrag("in", jetzt - h // 2)]                                       # alte App, ohne Auftrag
    ms = mobil.server_ms()
    r = c.post("/api/mobil/sync", headers={"Origin": "https://10.0.0.5"},
               json={"geraet": gid, "ms": ms, "mac": mobil.signatur(key, {"seq": "sync", "typ": gid, "ms": ms}),
                     "eintraege": eintraege})
    erg = r.get_json()
    assert erg["neu"] == 5 and erg["pruefen"] == 0, erg
    assert r.headers["Access-Control-Allow-Origin"] == "https://10.0.0.5"
    assert any(a["nummer"] == "A-1002" for a in erg["auftraege"]) and erg["adressen"]
    assert not any(a["nummer"] == "A-1001" for a in erg["auftraege"])              # abgeschlossen
    auto = con.execute("SELECT z.minuten, a.nummer FROM auftrag_zeiten z JOIN auftraege a ON a.id=z.auftrag_id "
                       "WHERE z.user_id=? AND z.buchung_id IS NOT NULL ORDER BY z.id", (otto["id"],)).fetchall()
    assert [(r["nummer"], r["minuten"]) for r in auto] == [("A-1002", 120), ("B-1", 60)], [tuple(r) for r in auto]
    assert c.options("/api/mobil/sync", headers={"Origin": "https://10.0.0.5"}).headers.get(
        "Access-Control-Allow-Methods")

    # Datei: Gehen offline gestempelt, als Datei exportiert und am Notebook importiert
    abstand_vorher = con.execute("SELECT uhr_abstand_ms FROM mobile_geraete WHERE id=?", (gid,)).fetchone()[0]
    datei_eintraege = [eintrag("out", mobil.server_ms() + 30000, "")]                # nach der letzten Übertragung
    export_ms = jetzt + 3 * 86400000                                                  # 3 Tage später exportiert
    datei = {"format": "tapgrid-mobil-1", "geraet": gid, "ms": export_ms,
             "mac": mobil.signatur(key, {"seq": "export", "typ": gid, "ms": export_ms}), "eintraege": datei_eintraege}
    for erwartet in (1, 0):                                                           # zweiter Import: nichts neu
        r = c.post("/v/mobil", data={"csrf": tok, "aktion": "import",
                                     "datei": (io.BytesIO(_json.dumps(datei).encode()), "tapgrid.json")},
                   content_type="multipart/form-data")
        assert r.status_code == 302
        n = con.execute("SELECT COUNT(*) FROM bookings WHERE user_id=?", (otto["id"],)).fetchone()[0]
        assert n == 6, n
    assert con.execute("SELECT uhr_abstand_ms FROM mobile_geraete WHERE id=?", (gid,)).fetchone()[0] == abstand_vorher
    letzte = con.execute("SELECT * FROM bookings WHERE user_id=? ORDER BY id DESC", (otto["id"],)).fetchone()
    assert letzte["validiert"] == 1, letzte["notiz"]                                 # Uhr gilt nicht als verstellt
    falsch = dict(datei, mac="00" * 32)
    r = c.post("/v/mobil", data={"csrf": tok, "aktion": "import",
                                 "datei": (io.BytesIO(_json.dumps(falsch).encode()), "x.json")},
               content_type="multipart/form-data", follow_redirects=True)
    assert "keine gültige" in r.get_data(as_text=True)

    # Korrektur: gelöschtes Gehen -> automatische Zuordnung des Blocks entfällt
    b_out = con.execute("SELECT * FROM bookings WHERE user_id=? AND typ='out' ORDER BY ts LIMIT 1 OFFSET 1",
                        (otto["id"],)).fetchone()
    assert c.post(f"/v/tag/{otto['id']}/{b_out['ts'][:10]}", data={"csrf": tok, "aktion": "loeschen",
                                                                  "bid": b_out["id"], "grund": "Test"}).status_code == 302
    nummern = [r[0] for r in con.execute("SELECT a.nummer FROM auftrag_zeiten z JOIN auftraege a ON a.id=z.auftrag_id "
                                         "WHERE z.user_id=? AND z.buchung_id IS NOT NULL", (otto["id"],))]
    assert nummern == ["A-1002"], nummern
    assert "⏱" in c.get(f"/tag/{b_out['ts'][:10]}?user={otto['id']}").get_data(as_text=True)

    # Einzelplatz: Admin validiert eigene Buchungen, schlankes Menü
    adm = con.execute("SELECT * FROM users WHERE username='admin'").fetchone()
    con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, validiert) VALUES (?, '2026-11-20 08:00:00', 'in', "
                "'selbst', 0)", (adm["id"],))
    con.commit()
    bid = con.execute("SELECT MAX(id) FROM bookings").fetchone()[0]
    tok = login(c, "admin")
    c.post("/v/validierung", data={"csrf": tok, "aktion": "validieren", "bid": bid})
    assert con.execute("SELECT validiert FROM bookings WHERE id=?", (bid,)).fetchone()[0] == 0   # Vier-Augen
    assert 'href="/antraege"' in c.get("/").get_data(as_text=True)
    db.set_setting(con, "einzelplatz", "1")
    con.commit()
    c.post("/v/validierung", data={"csrf": tok, "aktion": "validieren", "bid": bid})
    assert con.execute("SELECT validiert FROM bookings WHERE id=?", (bid,)).fetchone()[0] == 1
    seite = c.get("/").get_data(as_text=True)
    assert 'href="/antraege"' not in seite and 'href="/a/terminals"' not in seite
    db.set_setting(con, "einzelplatz", "0")
    con.commit()


def test_stundenformat(con):
    """Stunden dezimal (Standard) oder h:mm – Einstellung wirkt auf Web, API (Terminals) und Formatierung."""
    from web.app import app
    from zeit import i18n
    i18n.setze("de")
    calc.stundenformat_setzen("dezimal")
    assert calc.fmt_min(465) == "7,75" and calc.fmt_min(-30) == "-0,50" and calc.fmt_min(384, True) == "+6,40"
    assert calc.fmt_min(0, True) == "0,00" and calc.fmt_min(None) == ""
    i18n.setze("en")
    assert calc.fmt_min(465) == "7.75"
    i18n.setze("de")
    calc.stundenformat_setzen("hhmm")
    assert calc.fmt_min(465) == "7:45" and calc.fmt_min(-30) == "-0:30" and calc.fmt_hhmm(61) == "1:01"
    calc.stundenformat_setzen("dezimal")
    c = app.test_client()
    tok = login(c, "admin")
    werte = {k: db.get_setting(con, k) for k in ("firma", "bundesland", "sprache", "offen_max_stunden",
                                                  "begruessung", "sperrzeit_sekunden", "mobil_max_tage",
                                                  "mobil_max_stunden")}
    assert c.post("/a/einstellungen", data={"csrf": tok, **werte, "stundenformat": "hhmm",
                                            "montage_mitarbeiter": "1"}).status_code == 302
    assert db.get_setting(con, "stundenformat") == "hhmm"
    c.get("/")                                         # nächste Anfrage übernimmt die Einstellung
    assert calc.STUNDEN["format"] == "hhmm"
    assert c.post("/a/einstellungen", data={"csrf": tok, **werte, "stundenformat": "dezimal",
                                            "montage_mitarbeiter": "1"}).status_code == 302
    c.get("/")
    assert calc.STUNDEN["format"] == "dezimal"


def test_farben():
    """Touch-Display, Pi-Farbdisplay und ESP32 benutzen dieselben Farben aus terminal/farben.py."""
    from terminal import farben, st7789
    # ESP32: jede Konstante F_… in der Firmware muss dem Wert aus der Tabelle entsprechen
    ino = (Path(__file__).resolve().parent.parent / "client_esp32" / "tapgrid_esp32" / "tapgrid_esp32.ino").read_text()
    gefunden = {n: int(w, 16) for n, w in re.findall(r"\b(F_[A-Z_]+) = 0x([0-9A-Fa-f]{4})", ino)}
    for name, wert in farben.esp32_konstanten().items():
        assert gefunden.get(name) == wert, f"ESP32 {name}: 0x{gefunden.get(name, 0):04X} statt 0x{wert:04X}"
    assert set(gefunden) <= set(farben.esp32_konstanten()), set(gefunden) - set(farben.esp32_konstanten())
    # Pi-Farbdisplay
    for art, (hg, schrift) in farben.MELDUNG.items():
        assert st7789.FARBEN[art] == (farben.rgb(hg), farben.rgb(schrift))
    # Touch-Display: Stylesheet ohne PyQt6 aus dem Quelltext prüfen (Farben kommen aus der Tabelle)
    quelle = (Path(__file__).resolve().parent.parent / "terminal" / "terminal.py").read_text()
    assert "farben.MELDUNG.items()" in quelle and not re.search(r"meldung_\w+\s*\{\s*background: #", quelle)



def test_piktogramme():
    """Piktogramme: Zuordnung zu den Meldungen, Bitmaps für den ESP32 aktuell, Farbdisplay zeichnet sie."""
    from terminal import kern, piktogramme as pk, st7789
    ordner = Path(__file__).resolve().parent.parent / "client_esp32" / "tapgrid_esp32"
    assert (ordner / "piktogramme.h").read_text() == pk.esp32_header(), \
        "piktogramme.h veraltet: python3 -m terminal.piktogramme > client_esp32/tapgrid_esp32/piktogramme.h"
    ino = (ordner / "tapgrid_esp32.ino").read_text()
    assert '#include "piktogramme.h"' in ino and "drawBitmap" in ino
    erwartet = {("ok", "in"): "kommen", ("ok", "out"): "gehen", ("gesperrt", "in"): "schon",
                ("offline", None): "offline", ("unbekannt", None): "unbekannt", ("inaktiv", None): "karte",
                ("kaputt", None): "warnung"}
    for (st, typ), name in erwartet.items():
        m = kern.meldung_aus_ergebnis({"status": st, "typ": typ, "name": "A B", "ts": "2026-12-07 07:42:00",
                                       "uid": "04AA"})
        assert m.piktogramm == name, (st, typ, m.piktogramm)
    for name in pk.NAMEN:
        b = pk.bitmap(name)
        assert len(b) == pk.ESP32_GROESSE * pk.ESP32_GROESSE // 8 and 0.05 < sum(bin(x).count("1") for x in b) / (len(b) * 8) < 0.6
        assert "<svg" in pk.svg(name)
    # Farbdisplay: Kommen-Bildschirm hat das Piktogramm oben in Schriftfarbe
    img = st7789.Farbanzeige().bild_meldung("kommen", "KOMMEN  07:42", "Max")
    assert img.getpixel((120, 18 + 38)) == st7789.FARBEN["kommen"][1] or img.getpixel((60, 18 + 39)) == st7789.FARBEN["kommen"][1]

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
    test_mobil(con)
    test_kartennummer(con)
    test_auftraege_und_montage(con)
    test_mobil_auftraege_datei_einzelplatz(con)
    test_stundenformat(con)
    test_st7789()
    test_farben()
    test_piktogramme()
    test_puffer_ort()
    test_anzeige_ohne_desktop()
    test_sprachen(con)
    print("ALLE TESTS OK")
