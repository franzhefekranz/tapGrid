#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Bilder für die Bedienungsanleitung in einer Sprache erzeugen.

    python3 tools/screenshots.py en          # -> docs/anleitung/bilder/en/bild*.png
    python3 tools/screenshots.py de fr       # mehrere Sprachen
    python3 tools/screenshots.py en --nur-diagramme   # nur Aufbau-Bild und Schaltplan (ohne Chrome)

Legt eine Testdatenbank mit erfundenen Mitarbeitern an (Texte aus i18n/texte.csv, Bereich „demo“),
startet die Weboberfläche lokal und fotografiert alle Seiten mit Chrome. Die Terminalbilder
(Touch-Display und LCD 1602) werden im Design des Terminal-Programms nachgestellt.

Voraussetzungen (nur auf dem PC, der die Bilder erzeugt):
    pip install playwright   und Google Chrome oder Chromium   (Pfad notfalls in CHROME angeben)
"""
import html
import os
import random
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime, timedelta
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
ZIEL = WURZEL / "docs" / "anleitung" / "bilder"
PW = "demo1234"
BREITE, HOEHE = 1600, 888


def chrome_pfad():
    """Pfad von Chrome/Chromium oder ``None`` (dann werden nur die Diagramme erzeugt)."""
    for k in (os.environ.get("CHROME"), "google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        if k and shutil.which(k):
            return shutil.which(k)
    return None


# --------------------------------------------------------------------------- Testdaten
def krank_tag(heute: date) -> date:
    """Montag der Vorwoche – an diesem Tag ist in den Testdaten ein Mitarbeiter krank."""
    return heute - timedelta(days=heute.weekday() + 7)


def testdaten(dbdatei: Path, sprache: str):
    """Testdatenbank mit erfundenen Mitarbeitern, Buchungen, Anträgen, Abwesenheiten und einem Handy in der
    gewünschten Sprache anlegen; gibt die IDs der Beispielpersonen zurück.

    """
    os.environ["ZEIT_CONFIG"] = str(dbdatei.with_suffix(".ini"))
    from werkzeug.security import generate_password_hash
    from zeit import db, i18n
    i18n.setze_standard(sprache)
    t = i18n.t
    con = db.connect(dbdatei)
    db.init(con)
    for k, v in (("firma", t("demo.firma")), ("sprache", sprache), ("bundesland", "BY")):
        db.set_setting(con, k, v)
    heute = date.today()
    start = heute.replace(day=1) - timedelta(days=62)
    pw = generate_password_hash(PW)
    leute = [("9000", "Anna", "Admin", "admin", "admin", None),
             ("1001", "Max", "Mustermann", "max", "mitarbeiter", "04A1B2C3"),
             ("1002", "Erika", "Musterfrau", "erika", "mitarbeiter", "04D5E6F7"),
             ("1003", "Jonas", "Becker", "jonas", "mitarbeiter", "04C0FFEE"),
             ("1004", "Lena", "Berger", "lena", "selbst", "04BEEF01"),
             ("1005", "Tim", "Schneider", "tim", "mitarbeiter", None),
             ("2001", "Hanna", "Personal", "hr", "hr", "0499AABB")]
    for nr, vn, nn, un, rolle, uid in leute:
        con.execute("INSERT INTO users(personalnr, vorname, nachname, username, pw_hash, role, rfid_uid, eintritt, "
                    "pw_aendern, soll_woche_min) VALUES (?,?,?,?,?,?,?,?,0,?)",
                    (nr, vn, nn, un, pw, rolle, uid, start.isoformat(), 1200 if un == "erika" else 2400))
    con.execute("UPDATE users SET arbeitstage='1,2,3' WHERE username='erika'")
    ids = {r["username"]: r["id"] for r in con.execute("SELECT id, username FROM users")}
    random.seed(7)
    jetzt = datetime.now()
    for un in ("max", "erika", "jonas", "lena", "tim", "hr"):
        u = con.execute("SELECT * FROM users WHERE username=?", (un,)).fetchone()
        tage = [int(x) for x in u["arbeitstage"].split(",")]
        d = start
        while d <= heute:
            if d.isoweekday() in tage and random.random() > 0.04:
                k = datetime.combine(d, datetime.min.time()) + timedelta(hours=7, minutes=random.randint(25, 70))
                g = k + timedelta(hours=8, minutes=random.randint(20, 80)) if un != "erika" else \
                    k + timedelta(hours=6, minutes=random.randint(30, 60))
                paare = [(k, "in"), (g, "out")]
                if random.random() < 0.3:
                    p = k + timedelta(hours=4, minutes=10)
                    paare = [(k, "in"), (p, "out"), (p + timedelta(minutes=35), "in"), (g + timedelta(minutes=20), "out")]
                for ts, typ in paare:
                    if ts > jetzt:
                        continue
                    if d == heute and un in ("tim",):
                        continue
                    quelle, validiert, notiz = "terminal", 1, None
                    if un == "lena" and d >= heute - timedelta(days=4):
                        quelle, validiert, notiz = "selbst", 0, t("demo.kunde") if typ == "in" else t("demo.homeoffice")
                    con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, terminal, notiz, validiert) "
                                "VALUES (?,?,?,?,?,?,?)", (u["id"], ts.strftime("%Y-%m-%d %H:%M:%S"), typ, quelle,
                                                           t("demo.terminal_eingang") if quelle == "terminal" else None,
                                                           notiz, validiert))
            d += timedelta(days=1)
    # Max: ein vergessenes Gehen, eine Korrektur, ein offline nachgereichter Eintrag
    mo = heute.replace(day=1)
    if (heute - mo).days < 5:                  # Monatsanfang: Beispiele in den Vormonat legen
        mo = (mo - timedelta(days=1)).replace(day=1)
    while mo.weekday() != 1:
        mo += timedelta(days=1)
    if mo < heute:
        con.execute("DELETE FROM bookings WHERE user_id=? AND substr(ts,1,10)=? AND typ='out'", (ids["max"], mo.isoformat()))
    tag2 = mo + timedelta(days=1)
    if tag2 < heute:
        b = con.execute("SELECT * FROM bookings WHERE user_id=? AND substr(ts,1,10)=? AND typ='out'",
                        (ids["max"], tag2.isoformat())).fetchone()
        if b:
            con.execute("UPDATE bookings SET geloescht=1 WHERE id=?", (b["id"],))
            con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, notiz, created_by) VALUES (?,?,?,?,?,?)",
                        (ids["max"], b["ts"][:11] + "16:30:00", "out", "korrektur", t("demo.vergessen"), ids["hr"]))
    tag3 = mo + timedelta(days=2)
    if tag3 < heute:
        con.execute("UPDATE bookings SET notiz=?, terminal=? WHERE user_id=? AND substr(ts,1,10)=? AND typ='in'",
                    (t("notiz.offline"), t("demo.terminal_werkstatt"), ids["max"], tag3.isoformat()))
    # Mobil stempeln: Jonas die letzten drei Arbeitstage auf Montage in Shanghai (UTC+8), mit dem Handy gebucht
    db.set_setting(con, "mobil_aktiv", "1")
    gekoppelt = (jetzt - timedelta(days=12)).strftime("%Y-%m-%d %H:%M:%S")
    for un, handy in (("jonas", "Pixel 8"), ("erika", "iPhone 15")):
        con.execute("INSERT INTO mobile_geraete(user_id, name, schluessel, gekoppelt_am, letzte_sync, letzte_seq, "
                    "letzter_hash, uhr_abstand_ms, letzte_sync_ms) VALUES (?,?,?,?,?,0,'',0,0)",
                    (ids[un], handy, "00" * 32, gekoppelt,
                     (jetzt - timedelta(minutes=50 if un == "jonas" else 60 * 26)).strftime("%Y-%m-%d %H:%M:%S")))
    gid = con.execute("SELECT id FROM mobile_geraete WHERE user_id=?", (ids["jonas"],)).fetchone()[0]
    tage, d = [], heute - timedelta(days=1)
    while len(tage) < 3:
        if d.weekday() < 5 and d != krank_tag(heute):
            tage.append(d)
        d -= timedelta(days=1)
    for i, d in enumerate(sorted(tage)):
        con.execute("DELETE FROM bookings WHERE user_id=? AND substr(ts,1,10)=?", (ids["jonas"], d.isoformat()))
        for hh, mm, typ in ((7, 32 + i * 4, "in"), (17, 48 - i * 9, "out")):
            ort = datetime.combine(d, datetime.min.time()) + timedelta(hours=hh, minutes=mm)
            utc = ort - timedelta(hours=8)
            auffaellig = i == 1 and typ == "out"
            notiz = t("mobil.notiz") + (": " + t("mobil.grund_uhr") if auffaellig else "")
            con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, terminal, notiz, validiert, ts_utc, tz, "
                        "utc_offset, geraet_id, stichprobe) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (ids["jonas"], ort.strftime("%Y-%m-%d %H:%M:%S"), typ, "mobil",
                         t("mobil.terminal", name="Pixel 8"), notiz, 0 if auffaellig else 1,
                         utc.strftime("%Y-%m-%dT%H:%M:%S+00:00"), "Asia/Shanghai", 480, gid, 1 if i == 0 else 0))
    # Aufträge: Jonas' Tage in Shanghai sind Montageeinsätze; Stunden auf zwei Aufträge verteilt
    db.set_setting(con, "auftraege_aktiv", "1")
    de = sprache == "de"
    auftr = [("A-24017", "Abfüllanlage Inbetriebnahme" if de else "Filling line commissioning", "Shanghai Packaging Co."),
             ("A-24021", "Steuerung Umbau Linie 2" if de else "Line 2 control retrofit", "Shanghai Packaging Co."),
             ("A-24030", "Wartung Kompressor" if de else "Compressor service", "Meier Kunststoff GmbH"),
             ("A-23988", "Schaltschrank Halle 1" if de else "Control cabinet hall 1", "Becker AG")]
    for nr, bez, kunde in auftr:
        con.execute("INSERT INTO auftraege(nummer, bezeichnung, kunde, aktiv) VALUES (?,?,?,?)",
                    (nr, bez, kunde, 0 if nr == "A-23988" else 1))
    aid = {r["nummer"]: r["id"] for r in con.execute("SELECT id, nummer FROM auftraege")}
    for i, d in enumerate(sorted(tage)):
        con.execute("INSERT INTO tage(user_id, datum, montage, geaendert_von) VALUES (?,?,1,?)",
                    (ids["jonas"], d.isoformat(), ids["jonas"]))
        if i < 2:   # der letzte Tag ist noch nicht verteilt
            for nr, minuten in (("A-24017", 420 - i * 60), ("A-24021", 180 + i * 30)):
                con.execute("INSERT INTO auftrag_zeiten(user_id, datum, auftrag_id, minuten, notiz, erfasst_von) "
                            "VALUES (?,?,?,?,?,?)", (ids["jonas"], d.isoformat(), aid[nr], minuten,
                                                     ("Inbetriebnahme" if de else "Commissioning") if nr == "A-24017"
                                                     else None, ids["jonas"]))
    ids["_montage"] = sorted(tage)
    # Abwesenheiten, Feiertage, Anträge
    for d in range(3):
        tag = heute.replace(day=1) - timedelta(days=20 - d)
        if tag.weekday() < 5:
            con.execute("DELETE FROM bookings WHERE user_id=? AND substr(ts,1,10)=?", (ids["max"], tag.isoformat()))
            con.execute("INSERT OR IGNORE INTO absences(user_id, datum, art) VALUES (?,?, 'urlaub')", (ids["max"], tag.isoformat()))
    krank = krank_tag(heute)
    con.execute("DELETE FROM bookings WHERE user_id=? AND substr(ts,1,10)=?", (ids["jonas"], krank.isoformat()))
    con.execute("INSERT OR IGNORE INTO absences(user_id, datum, art) VALUES (?,?, 'krank')", (ids["jonas"], krank.isoformat()))
    con.execute("INSERT OR IGNORE INTO absences(user_id, datum, art) VALUES (?,?, 'urlaub')", (ids["tim"], heute.isoformat()))
    j = heute.year
    con.execute("INSERT OR REPLACE INTO holidays(datum, name, halbtag) VALUES (?,?,1)", (f"{j}-12-24", t("demo.heiligabend")))
    con.execute("INSERT OR REPLACE INTO holidays(datum, name, halbtag) VALUES (?,?,1)", (f"{j}-12-31", t("demo.silvester")))
    gestern = heute - timedelta(days=1 if heute.weekday() else 3)
    con.execute("INSERT INTO requests(user_id, art, datum, zeit, typ, begruendung) VALUES (?,?,?,?,?,?)",
                (ids["max"], "buchung", gestern.isoformat(), "07:40", "in", t("demo.karte_vergessen")))
    urlaub = heute + timedelta(days=30)
    con.execute("INSERT INTO requests(user_id, art, datum, datum_bis, typ, begruendung) VALUES (?,?,?,?,?,?)",
                (ids["max"], "abwesenheit", urlaub.isoformat(), (urlaub + timedelta(days=9)).isoformat(), "urlaub",
                 t("demo.urlaub")))
    con.execute("INSERT INTO requests(user_id, art, datum, datum_bis, typ, begruendung, status, bearbeiter_id, "
                "bearbeitet_am, antwort) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (ids["max"], "abwesenheit", (heute - timedelta(days=25)).isoformat(),
                 (heute - timedelta(days=23)).isoformat(), "urlaub", "", "genehmigt", ids["hr"],
                 (heute - timedelta(days=40)).strftime("%Y-%m-%d 10:12:00"), t("demo.genehmigt")))
    con.execute("INSERT INTO requests(user_id, art, datum, zeit, typ, begruendung) VALUES (?,?,?,?,?,?)",
                (ids["erika"], "buchung", gestern.isoformat(), "13:05", "out", t("demo.arzt")))
    # unbekannte Karten, Terminals, Protokoll
    con.execute("INSERT INTO unknown_cards(uid, last_seen, terminal) VALUES ('04E1A2B3C4', ?, ?)",
                (jetzt.strftime("%Y-%m-%d %H:%M:%S"), t("demo.terminal_eingang")))
    con.execute("INSERT INTO unknown_cards(uid, last_seen, terminal) VALUES ('0477A1B2', ?, ?)",
                ((jetzt - timedelta(hours=3)).strftime("%Y-%m-%d %H:%M:%S"), t("demo.terminal_werkstatt")))
    db.terminal_anlegen(con, t("demo.terminal_lager"))
    con.execute("UPDATE terminals SET last_seen=?, ip='192.168.178.61', info='v2.0 terminal-lager'",
                ((jetzt - timedelta(seconds=40)).strftime("%Y-%m-%d %H:%M:%S"),))
    for aktion, details, wer in (("login", "", "hr"), ("buchung_geaendert", "MA 2: out -> out 16:30", "hr"),
                                 ("export", "pdf Mustermann_Max", "max"), ("antrag_genehmigt", "#3 MA 2", "hr"),
                                 ("karte_zugeordnet", "04D5E6F7 -> MA 3", "hr"), ("einstellungen", "firma, sprache", "admin"),
                                 ("backup", "", "admin"), ("login", "", "admin")):
        db.audit(con, ids[wer], aktion, details)
    con.commit()
    con.close()
    ids["_korrektur"] = tag2.isoformat()
    return ids


# --------------------------------------------------------------------------- Server
def freier_port():
    """Freien TCP-Port auf 127.0.0.1 ermitteln."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def server_starten(dbdatei: Path, port: int):
    """Weboberfläche mit der Testdatenbank in einem eigenen Prozess starten (ohne HTTPS) und warten, bis sie antwortet.

    """
    ini = dbdatei.with_suffix(".ini")
    ini.write_text(f"[allgemein]\ndatenbank = {dbdatei}\n[web]\nhttps = nein\nsecret_key = screenshots\n",
                   encoding="utf-8")
    env = dict(os.environ, ZEIT_CONFIG=str(ini), PYTHONPATH=str(WURZEL))
    proc = subprocess.Popen([sys.executable, "-c", f"from web.app import app; app.run(port={port})"],
                            cwd=WURZEL, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", port), 0.2).close()
            return proc
        except OSError:
            time.sleep(0.2)
    proc.kill()
    sys.exit("Weboberfläche startet nicht")


# --------------------------------------------------------------------------- Terminal-Bilder (nachgestellt)
TERMINAL_CSS = """
body{margin:0;font-family:'DejaVu Sans',sans-serif;background:#fff}
.t{width:800px;height:480px;position:relative;background:#10161d;color:#e8edf2;overflow:hidden}
.kopf{position:absolute;top:14px;left:24px;right:24px;display:flex;justify-content:space-between;color:#8fa1b3;font-size:18px}
.uhr{position:absolute;top:110px;width:100%;text-align:center;font-size:120px;font-weight:300;color:#fff}
.datum{position:absolute;top:262px;width:100%;text-align:center;font-size:28px;color:#b9c6d3}
.hinweis{position:absolute;top:360px;left:50%;transform:translateX(-50%);white-space:nowrap;font-size:26px;color:#fff;
 background:#1f6feb;border-radius:14px;padding:12px 24px}
.status{position:absolute;bottom:12px;width:100%;text-align:center;font-size:15px;color:#6f8193}
.m{display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;padding:30px;box-sizing:border-box}
__MELDUNGSFARBEN__
.mt{font-size:36px;font-weight:600}.mg{font-size:72px;font-weight:700;margin:6px 0}.mx{font-size:26px;white-space:pre-line}
.raster{display:grid;grid-template-columns:400px 400px;gap:6px;width:806px}
.raster .t{width:400px;height:240px}.raster .mt{font-size:18px}.raster .mg{font-size:30px;margin:3px 0;white-space:nowrap}.raster .mx{font-size:13px}
.lcds{display:grid;grid-template-columns:repeat(2,auto);gap:18px 22px;padding:14px;width:max-content}
.lcd{background:#0b3f8f;border:10px solid #1c2633;border-radius:6px;padding:8px 10px;font-family:'DejaVu Sans Mono',monospace;
 color:#e6f1ff;font-size:26px;line-height:1.25;letter-spacing:4px;white-space:pre;box-shadow:inset 0 0 18px #00153a}
.cap{font-size:13px;color:#555;margin-top:5px;font-family:'DejaVu Sans',sans-serif;letter-spacing:0}
.mp{line-height:0;margin-bottom:10px}.raster .mp svg{width:64px;height:64px}.raster .mp{margin-bottom:4px}
"""
# Meldungsfarben aus terminal/farben.py – wie am echten Touch-Display
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from terminal import farben as _farben  # noqa: E402
TERMINAL_CSS = TERMINAL_CSS.replace("__MELDUNGSFARBEN__", "".join(
    f".{art}{{background:{hg};color:{schrift}}}" for art, (hg, schrift) in _farben.MELDUNG.items()))


def _e(s):
    """HTML-Sonderzeichen maskieren."""
    return html.escape(str(s))


def terminal_seiten(sprache):
    """HTML-Nachbildungen des Touch-Terminals (Ruhe, Kommen, Gehen, Fehler) und des LCD 1602 in der Sprache erzeugen –
    im Design von ``terminal/terminal.py``.

    """
    from terminal import kern, piktogramme
    from zeit import i18n
    i18n.zuruecksetzen()
    i18n.setze_standard(sprache)
    t = i18n.t
    n = datetime.now().replace(hour=7, minute=42, second=8)
    firma, name = t("demo.firma"), t("demo.terminal_eingang")

    def ruhe(status):
        """Ruheseite mit Statuszeile."""
        return (f'<div class="t"><div class="kopf"><span>{_e(firma)}</span><span>{_e(name)}  ·  tapGrid</span></div>'
                f'<div class="uhr">{n:%H:%M:%S}</div><div class="datum">{_e(i18n.wochentag(n.weekday(), True))}, '
                f'{_e(i18n.datum(n))}</div><div class="hinweis">▼  {_e(t("terminal.karte_vorhalten"))}  ▼</div>'
                f'<div class="status">{_e(status)}</div></div>')

    def meldung(m, cls=""):
        """Meldungsseite in der Farbe der Art, mit Piktogramm wie am Terminal."""
        bild = f'<div class="mp">{piktogramme.svg(m.piktogramm, 140)}</div>' if m.piktogramm else ""
        gross = "" if m.piktogramm and m.gross.strip() in ("✖", "⚠", "?") else f'<div class="mg">{_e(m.gross)}</div>'
        return (f'<div class="t m {m.art} {cls}">{bild}<div class="mt">{_e(m.titel)}</div>{gross}'
                f'<div class="mx">{_e(m.text)}</div></div>')

    erg = {"name": "Max Mustermann", "heute_min": 0, "saldo_min": 361}
    m_k = kern.meldung_aus_ergebnis(dict(erg, status="ok", typ="in", ts="2026-01-01 07:42:00"))
    m_g = kern.meldung_aus_ergebnis(dict(erg, status="ok", typ="out", ts="2026-01-01 16:31:00", heute_min=484, saldo_min=365))
    m_s = kern.meldung_aus_ergebnis(dict(erg, status="gesperrt", typ="in", ts="2026-01-01 07:42:00"))
    m_u = kern.meldung_aus_ergebnis({"status": "unbekannt", "uid": "04E1A2B3C4"})
    m_o = kern.meldung_aus_ergebnis({"status": "offline", "ts": "2026-01-01 07:42:00", "uid": "04A1B2C3"})
    bereit = t("terminal.leser_bereit", version="0x92") + " · " + t("terminal.status_lokal")
    offline = t("terminal.leser_bereit", version="0x92") + " · " + t("terminal.status_offline", n=1, fehler="URLError")
    lcd_ruhe = (kern._lcd_zeile(f"{i18n.wochentag(n.weekday())} {i18n.datum(n, 'datum_kurz')}", f"{n:%H:%M}"),
                t("lcd.karte_vorhalten"))
    lcd_off = (lcd_ruhe[0], t("lcd.server_offline_kurz"))
    lcd = [(lcd_ruhe, "lcd.cap.ruhe"), (m_k.lcd[0], "lcd.cap.kommen1"), (m_k.lcd[1], "lcd.cap.kommen2"),
           (m_o.lcd[0], "lcd.cap.offline"), (m_u.lcd[0], "lcd.cap.unbekannt"), (lcd_off, "lcd.cap.server_offline")]
    lcd_html = "".join(f'<div><div class="lcd">{_e(a[:16].ljust(16))}\n{_e(b[:16].ljust(16))}</div>'
                       f'<div class="cap">{_e(t(c))}</div></div>' for (a, b), c in lcd)
    return {
        "bild02": ruhe(bereit),
        "bild03": f'<div class="raster">{meldung(m_k)}{meldung(m_g)}{meldung(m_s)}{meldung(m_u)}</div>',
        "bild3a": meldung(m_o),
        "bild3b": f'<div class="lcds">{lcd_html}</div>',
        "_bild02_offline": ruhe(offline),
    }


# --------------------------------------------------------------------------- Fotografieren
def fotografieren(sprache: str, ziel: Path):
    """Alle Seiten der Weboberfläche und die Terminal-Nachbildungen mit Playwright/Chrome fotografieren und als
    ``bild*.png`` speichern.

    """
    from playwright.sync_api import sync_playwright
    from zeit import i18n
    tmp = Path(tempfile.mkdtemp())
    dbdatei = tmp / "screens.db"
    ids = testdaten(dbdatei, sprache)
    port = freier_port()
    proc = server_starten(dbdatei, port)
    basis = f"http://127.0.0.1:{port}"
    heute = date.today()
    monat = heute.strftime("%Y-%m")
    ziel.mkdir(parents=True, exist_ok=True)
    loc = i18n.t("sprache.code_html", sprache)
    try:
        with sync_playwright() as p:
            kw = {"executable_path": chrome_pfad()} if chrome_pfad() else {}
            b = p.chromium.launch(args=["--no-sandbox"], **kw)
            ctx = b.new_context(viewport={"width": BREITE, "height": HOEHE}, locale=loc)
            pg = ctx.new_page()

            def foto(name, url=None, voll=False, max_h=1100, element=None):
                if url:
                    pg.goto(basis + url)
                pg.wait_for_load_state("networkidle")
                pfad = ziel / f"{name}.png"
                if element:
                    pg.locator(element).first.screenshot(path=str(pfad))
                elif voll:
                    h = min(max_h, pg.evaluate("document.documentElement.scrollHeight"))
                    pg.set_viewport_size({"width": BREITE, "height": h})
                    pg.screenshot(path=str(pfad))
                    pg.set_viewport_size({"width": BREITE, "height": HOEHE})
                else:
                    pg.screenshot(path=str(pfad))
                print("  ", pfad)

            def anmelden(name):
                pg.goto(basis + "/logout")
                pg.goto(basis + f"/sprache/{sprache}")
                pg.fill("input[name=username]", name)
                pg.fill("input[name=password]", PW)
                pg.click("button")
                pg.goto(basis + f"/sprache/{sprache}?next=/")

            pg.goto(basis + f"/sprache/{sprache}?next=/login")
            foto("bild01", "/login", voll=True, max_h=711)
            anmelden("max")
            foto("bild04", "/", voll=True, max_h=700)
            foto("bild05", f"/zeiten?monat={ids['_korrektur'][:7]}")
            foto("bild06", element="form[action$='/export']")
            foto("bild07", "/antraege", voll=True, max_h=900)
            foto("bild08", "/passwort", voll=True, max_h=640)
            anmelden("lena")
            foto("bild8a", "/erfassen", voll=True, max_h=1000)
            anmelden("hr")
            foto("bild09", "/")
            foto("bild10", "/v/anwesenheit")
            foto("bild11", "/v/mitarbeiter")
            foto("bild12", "/v/mitarbeiter/neu")
            foto("bild13", "/v/karten")
            foto("bild14", f"/zeiten?user={ids['erika']}&monat={monat}", voll=True, max_h=711)
            foto("bild15", f"/v/tag/{ids['max']}/{ids['_korrektur']}", voll=True, max_h=1020)
            foto("bild16", "/v/antraege")
            foto("bild17", f"/v/feiertage?jahr={heute.year}", voll=True, max_h=960)
            foto("bild17a", "/v/validierung", voll=True, max_h=930)
            # Mobil stempeln: HR erzeugt einen Kopplungscode für Max, Max koppelt sein Handy und stempelt
            pg.goto(basis + "/v/mobil")
            pg.select_option("select[name=user]", str(ids["max"]))
            pg.fill("input[name=name]", "Galaxy S24")
            pg.click("button[value=koppeln]")
            code = pg.locator("div[style*=monospace]").first.inner_text().replace(" ", "")
            foto("bild17b", voll=True, max_h=1150)
            handy = b.new_context(viewport={"width": 390, "height": 760}, device_scale_factor=2, is_mobile=True,
                                  has_touch=True, locale=loc)
            hp = handy.new_page()
            hp.goto(basis + f"/sprache/{sprache}?next=/mobil/")
            hp.goto(basis + "/mobil/")
            hp.wait_for_selector("#koppeln:not([hidden])")
            hp.fill("#code", code[:4] + " " + code[4:])
            hp.set_viewport_size({"width": 390, "height": 330})
            hp.screenshot(path=str(ziel / "bild22.png"))
            hp.set_viewport_size({"width": 390, "height": 760})
            hp.click("#koppeln_knopf")
            hp.wait_for_selector("#stempeln:not([hidden])")
            hp.wait_for_function("document.getElementById('verbindung').className === 'ok'")
            naechste = "gehen" if hp.evaluate("document.getElementById('naechste').textContent") == \
                i18n.t("mobil.naechste_gehen", sprache) else "kommen"
            hp.click(f"#{naechste}")
            hp.wait_for_function("document.getElementById('offen_n').textContent === '0'")
            hp.wait_for_timeout(300)
            hp.screenshot(path=str(ziel / "bild23.png"))
            # ohne Netz: Buchung bleibt auf dem Handy
            handy.set_offline(True)
            hp.click("#gehen" if naechste == "kommen" else "#kommen")
            hp.wait_for_function("document.getElementById('offen_n').textContent === '1'")
            hp.wait_for_timeout(4500)
            hp.screenshot(path=str(ziel / "bild24.png"), full_page=True)
            print("  ", ziel / "bild22.png", "bild23.png", "bild24.png")
            handy.close()
            # Montageeinsatz und Aufträge: Jonas verteilt seinen Tag, HR wertet aus
            anmelden("jonas")
            foto("bild25", f"/tag/{ids['_montage'][0].isoformat()}", voll=True, max_h=1000)
            anmelden("hr")
            foto("bild26", "/v/auftraege", voll=True, max_h=900)
            von = min(ids["_montage"]).replace(day=1)
            foto("bild27", f"/v/auftraege/auswertung?von={von}&bis={heute}", voll=True, max_h=1000)
            anmelden("admin")
            foto("bild18", f"/v/mitarbeiter/{ids['hr']}")
            foto("bild19", "/v/mitarbeiter")
            foto("bild20", "/a/einstellungen")
            foto("bild21", "/a/protokoll", voll=True, max_h=577)
            pg.goto(basis + "/a/terminals")
            pg.fill("input[name=name]", i18n.t("demo.terminal_werkstatt", sprache))
            pg.click("button[value=neu]")
            foto("bild21a")
            # Terminal-Bilder (1,5-fache Auflösung: 800 × 480 -> 1200 × 720)
            pg = b.new_context(device_scale_factor=1.5, locale=loc).new_page()
            seiten = terminal_seiten(sprache)
            for name, inhalt in seiten.items():
                if name.startswith("_"):
                    continue
                pg.set_content(f"<html><head><style>{TERMINAL_CSS}</style></head><body>"
                               f"<div id='x' style='display:inline-block'>{inhalt}</div></body></html>")
                pg.locator("#x").screenshot(path=str(ziel / f"{name}.png"), scale="device")
                print("  ", ziel / f"{name}.png")
            b.close()
    finally:
        proc.terminate()
        shutil.rmtree(tmp, ignore_errors=True)


# --------------------------------------------------------------------------- Aufbau und Schaltplan
def aufbau_svg(sprache) -> str:
    """Architekturbild als SVG, Beschriftung aus i18n/texte.csv (Schlüssel aufbau.*)."""
    from zeit import i18n
    t = lambda k: html.escape(i18n.t("aufbau." + k, sprache))   # noqa: E731
    halo = 'paint-order="stroke" stroke="#fff" stroke-width="6" stroke-linejoin="round"'

    def box(x, y, w, h, rand, fuell, zeilen):
        """Kasten mit Rahmenfarbe und mehreren Textzeilen (Titel, normal, klein)."""
        o = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{fuell}" stroke="{rand}" stroke-width="3"/>']
        y0 = y + h / 2 - (len(zeilen) - 1) * 16
        for i, (txt, art) in enumerate(zeilen):
            gr, gew, fa = {"t": (21, "bold", "#000"), "n": (20, "normal", "#111"), "k": (17, "normal", "#555")}[art]
            o.append(f'<text x="{x + w / 2}" y="{y0 + i * 32 + 7}" text-anchor="middle" font-size="{gr}" '
                     f'font-weight="{gew}" fill="{fa}">{txt}</text>')
        return "".join(o)

    def zeile(x, y, w, txt):
        """Grauer Balken mit Text im Serverkasten."""
        return (f'<rect x="{x}" y="{y}" width="{w}" height="50" rx="6" fill="#fff" stroke="#9fb3d6" stroke-width="1.5"/>'
                f'<text x="{x + w / 2}" y="{y + 32}" text-anchor="middle" font-size="20">{txt}</text>')

    g, gf = "#1b7f3a", "#f2f8f3"
    o = ['<svg xmlns="http://www.w3.org/2000/svg" width="1650" height="840" viewBox="0 0 1650 840" '
         'font-family="DejaVu Sans, Arial, sans-serif">',
         '<defs><marker id="p" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
         '<path d="M0,0 L10,5 L0,10 Z" fill="#555"/></marker></defs>',
         '<rect width="1650" height="840" fill="#fff"/>',
         f'<text x="30" y="45" font-size="30" font-weight="bold">{t("titel")}</text>',
         box(60, 105, 345, 120, g, gf, [(t("client"), "t"), (t("client_touch"), "n"), (t("client_touch_x"), "k")]),
         box(60, 360, 345, 120, g, gf, [(t("client"), "t"), (t("client_lcd"), "n"), (t("client_lcd_x"), "k")]),
         box(60, 615, 345, 120, "#888", "#f5f5f5", [(t("pcs"), "t"), (t("browser"), "n")]),
         '<rect x="570" y="225" width="510" height="405" rx="14" fill="#eef3fb" stroke="#1f5fbf" stroke-width="3"/>',
         f'<text x="825" y="270" text-anchor="middle" font-size="28" font-weight="bold">{t("server")}</text>',
         f'<text x="825" y="300" text-anchor="middle" font-size="18" fill="#555">{t("server_x")}</text>',
         zeile(607, 322, 435, "nginx · HTTPS :443"), zeile(607, 385, 435, t("web")), zeile(607, 448, 435, t("db")),
         zeile(607, 511, 210, t("zeit")), zeile(832, 511, 210, t("spiegel")),
         box(1245, 285, 345, 135, "#6b2fa3", "#f6effb", [(t("extern"), "t"), ("PostgreSQL / MariaDB", "n"),
                                                         (t("extern_x"), "k")]),
         box(1245, 510, 345, 105, "#9a6700", "#fff8e6", [(t("ntp"), "t"), (t("ntp_x"), "k")]),
         '<g fill="none" stroke="#555" stroke-width="3">',
         '<path d="M405,165 C500,165 500,345 603,345" marker-end="url(#p)"/>',
         '<path d="M405,420 C500,420 500,352 603,352" marker-end="url(#p)"/>',
         '<path d="M405,675 C560,675 520,360 603,360" marker-end="url(#p)"/>',
         '<path d="M1045,537 L1140,537 C1195,537 1185,353 1240,353" marker-end="url(#p)"/>',
         '<path d="M1417,617 C1417,700 760,700 712,572" stroke-dasharray="9 7" marker-end="url(#p)"/></g>',
         f'<g font-size="17" fill="#333"><text x="232" y="300" text-anchor="middle">HTTPS + Token ⟶</text>'
         f'<text x="420" y="705" {halo}>HTTPS</text><text x="1088" y="563" font-size="15">{t("echtzeit")}</text>'
         f'<text x="1080" y="712" {halo}>NTP</text></g>',
         f'<text x="30" y="795" font-size="17" fill="#555">{t("fuss")}</text>',
         '</svg>']
    return "\n".join(o)


VARIANTEN_TEXTE = {
    "de": {
        "titel": "Aufbauvarianten",
        "A": "A  Raspberry Pi als Server", "A_x": "auch selbst Terminal",
        "B": "B  PC als Server", "B_x": "Windows oder Linux",
        "C": "C  Server nur für Handys", "C_x": "PC oder Pi, ohne Terminal",
        "srv_pi": "Server-Pi", "srv_pi_x": "Datenbank · Web · RC522 + Display",
        "srv_pc": "Server-PC", "srv_pc_x": "Datenbank · Web · opt. USB-Leser",
        "srv_c": "Server", "srv_c_x": "Datenbank · Weboberfläche",
        "pi": "Pi-Terminal", "pi_x": "Touch, LCD oder Farbdisplay",
        "esp": "ESP32-Terminal", "esp_x": "WLAN, LCD oder Farbdisplay",
        "handy": "Handys", "handy_opt": "optional", "handy_x": "Web-App, im Firmen-WLAN",
        "browser": "Browser", "browser_x": "Verwaltung, Auswertung",
        "fuss": "Alle Geräte buchen über dieselbe HTTPS-Schnittstelle; Varianten lassen sich mischen "
                "(z. B. PC-Server mit Pi- und ESP32-Terminals und Handys).",
    },
    "en": {
        "titel": "Setup variants",
        "A": "A  Raspberry Pi as server", "A_x": "can be a terminal itself",
        "B": "B  PC as server", "B_x": "Windows or Linux",
        "C": "C  Server for phones only", "C_x": "PC or Pi, no terminal",
        "srv_pi": "Server Pi", "srv_pi_x": "database · web · RC522 + display",
        "srv_pc": "Server PC", "srv_pc_x": "database · web · opt. USB reader",
        "srv_c": "Server", "srv_c_x": "database · web interface",
        "pi": "Pi terminal", "pi_x": "touch, LCD or colour display",
        "esp": "ESP32 terminal", "esp_x": "Wi-Fi, LCD or colour display",
        "handy": "Phones", "handy_opt": "optional", "handy_x": "web app, on company Wi-Fi",
        "browser": "Browser", "browser_x": "administration, reports",
        "fuss": "All devices book through the same HTTPS interface; variants can be mixed "
                "(e.g. PC server with Pi and ESP32 terminals and phones).",
    },
}


def varianten_svg(sprache) -> str:
    """Bild e_varianten: drei Aufbauvarianten A, B, C nebeneinander."""
    t = VARIANTEN_TEXTE.get(sprache, VARIANTEN_TEXTE["en"]).get

    def kasten(x, y, w, h, rand, fuell, titel, unter, gestrichelt=False, extra=""):
        """Gerätekasten mit Titel und Unterzeile; gestrichelt für optionale Geräte."""
        d = ' stroke-dasharray="10 7"' if gestrichelt else ""
        o = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fuell}" stroke="{rand}" '
             f'stroke-width="3"{d}/>',
             f'<text x="{x + w / 2}" y="{y + 34}" text-anchor="middle" font-size="22" font-weight="bold">{titel}'
             f'{extra}</text>',
             f'<text x="{x + w / 2}" y="{y + 62}" text-anchor="middle" font-size="16" fill="#555">{unter}</text>']
        return "".join(o)

    def pfeil(x1, y1, x2, y2, gestrichelt=False):
        """Pfeil zum Server; gestrichelt für optionale Verbindungen."""
        d = ' stroke-dasharray="9 7"' if gestrichelt else ""
        return (f'<path d="M{x1},{y1} L{x2},{y2}" fill="none" stroke="#555" stroke-width="3"{d} '
                f'marker-end="url(#p)"/>')

    def feld(x0, k, srv, srv_x, terminals, handy_optional):
        """Feld einer Variante: Titel, Server in der Mitte, Terminals oben (falls vorhanden), Handys und Browser unten.

        """
        o = [f'<rect x="{x0}" y="80" width="560" height="560" rx="18" fill="#fafafa" stroke="#ccc" stroke-width="2"/>',
             f'<text x="{x0 + 25}" y="122" font-size="26" font-weight="bold">{t(k)}</text>',
             f'<text x="{x0 + 25}" y="150" font-size="18" fill="#555">{t(k + "_x")}</text>']
        sx, sy = x0 + 115, 330
        o.append(kasten(sx, sy, 330, 80, "#1f5fbf", "#eef3fb", t(srv), t(srv_x)))
        if terminals:
            o.append(kasten(x0 + 25, 185, 240, 80, "#2e7d32", "#eef7ee", t("pi"), t("pi_x")))
            o.append(kasten(x0 + 295, 185, 240, 80, "#2e7d32", "#eef7ee", t("esp"), t("esp_x")))
            o.append(pfeil(x0 + 145, 267, sx + 115, sy - 4))
            o.append(pfeil(x0 + 415, 267, sx + 215, sy - 4))
        hy = 500
        extra = f' <tspan font-size="16" font-weight="normal" fill="#9a6700">({t("handy_opt")})</tspan>' \
            if handy_optional else ""
        o.append(kasten(x0 + 25, hy, 240, 80, "#9a6700", "#fff8e6", t("handy"), t("handy_x"),
                        gestrichelt=handy_optional, extra=extra))
        o.append(kasten(x0 + 295, hy, 240, 80, "#888", "#f5f5f5", t("browser"), t("browser_x")))
        o.append(pfeil(x0 + 145, hy - 2, sx + 115, sy + 84, gestrichelt=handy_optional))
        o.append(pfeil(x0 + 415, hy - 2, sx + 215, sy + 84))
        return "".join(o)

    o = ['<svg xmlns="http://www.w3.org/2000/svg" width="1800" height="720" viewBox="0 0 1800 720" '
         'font-family="DejaVu Sans, sans-serif">',
         '<defs><marker id="p" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
         '<path d="M0,0 L10,5 L0,10 z" fill="#555"/></marker></defs>',
         '<rect width="1800" height="720" fill="white"/>',
         f'<text x="30" y="50" font-size="30" font-weight="bold">{t("titel")}</text>',
         feld(20, "A", "srv_pi", "srv_pi_x", True, True),
         feld(620, "B", "srv_pc", "srv_pc_x", True, True),
         feld(1220, "C", "srv_c", "srv_c_x", False, False),
         f'<text x="30" y="690" font-size="18" fill="#555">{t("fuss")}</text>',
         '</svg>']
    return "\n".join(o)


def diagramme(sprache, ziel: Path):
    """e_aufbau.png und e_schaltplan.png für eine Sprache (braucht rsvg-convert)."""
    ziel.mkdir(parents=True, exist_ok=True)
    svg = ziel / "e_aufbau.svg"
    svg.write_text(aufbau_svg(sprache), encoding="utf-8")
    subprocess.run(["rsvg-convert", "-o", str(ziel / "e_aufbau.png"), str(svg)], check=True)
    svg.unlink()
    import esp32_ablauf                                 # Programmablaufplan der ESP32-Firmware
    esp32_ablauf.erzeugen(sprache, ziel)
    svg = ziel / "e_varianten.svg"
    svg.write_text(varianten_svg(sprache), encoding="utf-8")
    subprocess.run(["rsvg-convert", "-o", str(ziel / "e_varianten.png"), str(svg)], check=True)
    svg.unlink()
    alt = Path.cwd()
    try:
        os.chdir(WURZEL / "schaltplan")
        sys.path.insert(0, str(WURZEL / "schaltplan"))
        import fritzing_erzeugen
        fritzing_erzeugen.uebersicht(sprache, str(ziel / "e_schaltplan.svg"))
    finally:
        os.chdir(alt)
    (ziel / "e_schaltplan.svg").unlink()
    # ESP32-Schaltplan
    import esp32_uebersicht
    esp32_uebersicht.uebersicht(sprache, str(ziel / "e_esp32_schaltplan.svg"))
    (ziel / "e_esp32_schaltplan.svg").unlink()
    # Gehäusezuschnitte mit Gravurtexten in dieser Sprache
    for variante, name, breite in (("dsi", "e_gehaeuse_zuschnitt", 1176), ("lcd", "e_gehaeuse_lcd", 1079),
                                   ("esp32", "e_gehaeuse_esp32", 1079), ("tft", "e_gehaeuse_tft", 1079)):
        svg = ziel / f"{name}.svg"
        subprocess.run([sys.executable, str(WURZEL / "gehaeuse" / "gehaeuse.py"), "--variante", variante,
                        "--sprache", sprache, "--out", str(svg)], check=True, stdout=subprocess.DEVNULL)
        subprocess.run(["rsvg-convert", "-w", str(breite), "-b", "white", "-o", str(ziel / f"{name}.png"), str(svg)],
                       check=True)
        svg.unlink()
    # Lage des RC522 in den Gehäusen (Maßzeichnung)
    sys.path.insert(0, str(WURZEL / "gehaeuse"))
    import rc522_masse
    svg = ziel / "e_rc522_masse.svg"
    svg.write_text(rc522_masse.zeichnung(sprache), encoding="utf-8")
    subprocess.run(["rsvg-convert", "-o", str(ziel / "e_rc522_masse.png"), str(svg)], check=True)
    svg.unlink()
    # Farbdisplay ST7789: Vorschau der Bildschirme
    sys.path.insert(0, str(WURZEL))
    from terminal import st7789
    st7789.vorschau(sprache, ziel / "e_st7789.png")
    kicad_bilder(sprache, ziel)
    print("  ", ziel, "e_st7789, e_rc522_masse, e_aufbau, e_varianten, e_esp32_ablauf, e_schaltplan, e_esp32_schaltplan, e_gehaeuse_*, e_kicad_*")


def kicad_bilder(sprache, ziel: Path):
    """KiCad-Schaltpläne (SVG-Export des Workflows „KiCad-Schaltpläne“) als PNG, Rand weggeschnitten."""
    from PIL import Image, ImageOps
    export = WURZEL / "schaltplan" / "kicad" / "export"
    for name in ("tapgrid_pi", "tapgrid_esp32", "tapgrid_esp32c3",
                 "tapgrid_pi_st7789", "tapgrid_esp32_st7789", "tapgrid_esp32c3_st7789"):
        svg = export / (name + ("" if sprache == "de" else "_" + sprache) + ".svg")
        if not svg.exists():
            continue
        png = ziel / f"e_kicad_{name.split('_', 1)[1]}.png"
        subprocess.run(["rsvg-convert", "-w", "2600", "-b", "white", "-o", str(png), str(svg)], check=True)
        bild = Image.open(png).convert("RGB")
        maske = ImageOps.invert(bild.convert("L").point(lambda v: 255 if v > 235 else 0))
        x0, y0, x1, y1 = maske.getbbox()
        bild.crop((max(x0 - 30, 0), max(y0 - 30, 0), x1 + 30, y1 + 30)).save(png, optimize=True)


def main():
    """Kommandozeile: Sprachen (Standard: alle), ``--nur-diagramme`` ohne Chrome."""
    from zeit import i18n
    sprachen = [a for a in sys.argv[1:] if not a.startswith("--")] or list(i18n.sprachen())
    for s in sprachen:
        if not i18n.gueltig(s):
            sys.exit(f"Sprache {s} gibt es nicht in i18n/texte.csv")
        print(f"Sprache {s}:")
        diagramme(s, ZIEL / s)
        if "--nur-diagramme" not in sys.argv:
            fotografieren(s, ZIEL / s)


if __name__ == "__main__":
    main()
