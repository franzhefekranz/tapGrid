# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""SQLite-Datenbank: Schema, Verbindung, Einstellungen und die zentrale Buchungslogik.

Die Datenbank liegt nur auf dem Server (Pi mit SSD oder PC). Weboberfläche und ein lokales
Terminal am Server greifen direkt darauf zu; alle anderen Terminals (Pi-Clients, ESP32, PC-Clients)
und die Handys buchen über die HTTP-API des Servers und schreiben selbst nichts in eine Datenbank.

Wichtige Festlegungen:

* **WAL-Modus** (Write-Ahead-Log): Weboberfläche, Terminal und Spiegel-Dienst können gleichzeitig
  lesen, während einer schreibt. ``busy_timeout`` lässt kurze Schreibsperren abwarten statt
  sofort einen Fehler zu werfen.
* **Zeitstempel** sind lokale Zeit als Text ``'YYYY-MM-DD HH:MM:SS'``. So sortieren sie als Text
  richtig und sind in jeder SQL-Konsole lesbar. Nur mobile Buchungen tragen zusätzlich UTC,
  Zeitzone und UTC-Abstand (Spalten ``ts_utc``, ``tz``, ``utc_offset``), weil das Handy in
  einer anderen Zeitzone sein kann.
* **Nichts wird gelöscht:** Buchungen erhalten beim Löschen ``geloescht = 1``, jede Änderung
  landet zusätzlich in der Tabelle ``audit``.
* **Rollen** sind gestaffelt (``ROLLEN_RANG``): mitarbeiter < selbst < hr < admin. „selbst“ darf
  eigene Zeiten nachtragen; diese bleiben ``validiert = 0``, bis HR sie bestätigt.

Tabellen:

==============  ==============================================================
users           Mitarbeiter mit Login, Rolle, Karten-UID, Sollzeit, Urlaub
bookings        Kommen/Gehen-Buchungen (Terminal, Web, Antrag, Handy)
absences        Abwesenheiten je Tag (Urlaub, krank, …), auch halbe Tage
holidays        Feiertage (aus calc.feiertage befüllt)
requests        Anträge der Mitarbeiter (Buchung oder Abwesenheit) und HR-Antwort
audit           Protokoll aller Änderungen und Anmeldungen
settings        Schlüssel/Wert-Einstellungen (Firma, Bundesland, Sperrzeit …)
terminals       angemeldete Client-Terminals mit gehashtem Token
mobile_geraete  gekoppelte Handys mit HMAC-Schlüssel und Kettenstand
unknown_cards   zuletzt gelesene, keinem Mitarbeiter zugeordnete Karten
==============  ==============================================================
"""
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from . import config, i18n, kartennummer

ROLLEN = ("mitarbeiter", "selbst", "hr", "admin")
ROLLEN_RANG = {"mitarbeiter": 0, "selbst": 1, "hr": 2, "admin": 3}
ABWESENHEITEN = ("urlaub", "krank", "sonder", "schule", "gleitzeit")   # Namen: i18n abw.<art>
# Abwesenheiten, die als Arbeitszeit gutgeschrieben werden (Soll erfüllt)
GUTSCHRIFT = {"urlaub", "krank", "sonder", "schule"}


def rollen_namen() -> dict:
    """Rollen mit ihren übersetzten Anzeigenamen, z. B. ``{'hr': 'Personalabteilung', …}``."""
    return {r: i18n.t("rolle." + r) for r in ROLLEN}


def abw_name(art: str) -> str:
    """Anzeigename einer Abwesenheitsart; unbekannte (frühere, frei eingetragene) Arten bleiben wie sie sind."""
    return i18n.t("abw." + art) if art in ABWESENHEITEN else art


def abwesenheiten() -> dict:
    """Alle Abwesenheitsarten mit Anzeigenamen, für Auswahllisten in der Weboberfläche."""
    return {a: abw_name(a) for a in ABWESENHEITEN}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    personalnr    TEXT,
    vorname       TEXT NOT NULL,
    nachname      TEXT NOT NULL,
    username      TEXT NOT NULL UNIQUE,
    pw_hash       TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'mitarbeiter' CHECK (role IN ('mitarbeiter','selbst','hr','admin')),
    rfid_uid      TEXT UNIQUE,
    aktiv         INTEGER NOT NULL DEFAULT 1,
    soll_woche_min INTEGER NOT NULL DEFAULT 2400,
    arbeitstage   TEXT NOT NULL DEFAULT '1,2,3,4,5',
    urlaub_tage   REAL NOT NULL DEFAULT 30,
    eintritt      TEXT NOT NULL DEFAULT (date('now','localtime')),
    uebertrag_min INTEGER NOT NULL DEFAULT 0,
    pw_aendern    INTEGER NOT NULL DEFAULT 1,
    sprache       TEXT,                    -- NULL = Browser / Systemstandard
    created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS bookings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    ts         TEXT NOT NULL,
    typ        TEXT NOT NULL CHECK (typ IN ('in','out')),
    quelle     TEXT NOT NULL DEFAULT 'terminal',
    terminal   TEXT,
    notiz      TEXT,
    geloescht  INTEGER NOT NULL DEFAULT 0,
    validiert  INTEGER NOT NULL DEFAULT 1,   -- 0 = selbst erfasst, wartet auf HR
    validiert_von INTEGER,
    validiert_am  TEXT,
    created_by INTEGER,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    ts_utc     TEXT,      -- mobile Buchung: Zeitpunkt in UTC (ts ist dann die Ortszeit am Einsatzort)
    tz         TEXT,      -- mobile Buchung: Zeitzone des Handys, z. B. Asia/Shanghai
    utc_offset INTEGER,   -- mobile Buchung: Abstand Ortszeit – UTC in Minuten
    geraet_id  INTEGER,   -- mobile Buchung: gekoppeltes Handy
    stichprobe INTEGER,   -- mobile Buchung: 0 = von HR noch nicht angesehen, 1 = angesehen
    auftrag_id INTEGER    -- beim Kommen gewählter Auftrag (Handy); der Block bis zum Gehen zählt dafür
);
CREATE INDEX IF NOT EXISTS idx_bookings_user_ts ON bookings(user_id, ts);
CREATE TABLE IF NOT EXISTS absences (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    datum      TEXT NOT NULL,
    art        TEXT NOT NULL,
    halbtag    INTEGER NOT NULL DEFAULT 0,
    notiz      TEXT,
    created_by INTEGER,
    UNIQUE(user_id, datum)
);
CREATE TABLE IF NOT EXISTS holidays (
    datum TEXT PRIMARY KEY,
    name  TEXT NOT NULL,
    halbtag INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS requests (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users(id),
    art           TEXT NOT NULL,           -- buchung | abwesenheit
    datum         TEXT NOT NULL,
    datum_bis     TEXT,
    zeit          TEXT,
    typ           TEXT,                    -- in/out bzw. Abwesenheitsart
    begruendung   TEXT,
    status        TEXT NOT NULL DEFAULT 'offen',
    bearbeiter_id INTEGER,
    bearbeitet_am TEXT,
    antwort       TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS audit (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    user_id INTEGER,
    aktion  TEXT NOT NULL,
    details TEXT
);
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS terminals (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL UNIQUE,
    token_hash TEXT NOT NULL,
    aktiv      INTEGER NOT NULL DEFAULT 1,
    last_seen  TEXT,
    ip         TEXT,
    info       TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS mobile_geraete (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users(id),
    name          TEXT NOT NULL,
    code_hash     TEXT,              -- Kopplungscode (einmalig, befristet)
    code_bis      TEXT,
    schluessel    TEXT,              -- HMAC-Schlüssel (hex), nach der Kopplung gesetzt
    aktiv         INTEGER NOT NULL DEFAULT 1,
    gekoppelt_am  TEXT,
    letzte_sync   TEXT,
    letzte_seq    INTEGER NOT NULL DEFAULT 0,
    letzter_hash  TEXT NOT NULL DEFAULT '',
    uhr_abstand_ms INTEGER,          -- Serveruhr minus Handyuhr bei der letzten Verbindung
    letzte_sync_ms INTEGER,          -- Serverzeit (ms seit 1970, UTC) der letzten Verbindung
    info          TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS unknown_cards (
    uid       TEXT PRIMARY KEY,
    last_seen TEXT NOT NULL,
    terminal  TEXT
);
-- Angaben zu einem Arbeitstag, die nicht an einer Buchung hängen
CREATE TABLE IF NOT EXISTS tage (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users(id),
    datum        TEXT NOT NULL,
    montage      INTEGER NOT NULL DEFAULT 0,   -- Montageeinsatz: keine automatische Pause abziehen
    notiz        TEXT,
    geaendert_von INTEGER,
    geaendert_am TEXT,
    UNIQUE (user_id, datum)
);
-- Aufträge (Kunden-, Projekt- oder Montageaufträge), denen Arbeitsstunden zugeordnet werden
CREATE TABLE IF NOT EXISTS auftraege (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    nummer      TEXT NOT NULL UNIQUE,
    bezeichnung TEXT,
    kunde       TEXT,
    aktiv       INTEGER NOT NULL DEFAULT 1,   -- 0 = abgeschlossen: keine neuen Zuordnungen
    created_at  TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
-- Stunden eines Mitarbeiters an einem Tag für einen Auftrag (nachträglich zugeordnet)
CREATE TABLE IF NOT EXISTS auftrag_zeiten (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    datum       TEXT NOT NULL,
    auftrag_id  INTEGER NOT NULL REFERENCES auftraege(id),
    minuten     INTEGER NOT NULL CHECK (minuten > 0),
    notiz       TEXT,
    erfasst_von INTEGER,
    erfasst_am  TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    buchung_id  INTEGER     -- gesetzt = automatisch aus einem gestempelten Block (Kommen mit Auftrag)
);
CREATE INDEX IF NOT EXISTS idx_auftrag_zeiten_tag ON auftrag_zeiten(user_id, datum);
CREATE INDEX IF NOT EXISTS idx_auftrag_zeiten_auftrag ON auftrag_zeiten(auftrag_id, datum);
"""

DEFAULT_SETTINGS = {
    "firma": "Meine Firma GmbH",
    "bundesland": "BY",
    "pausenabzug": "1",           # gesetzliche Pause automatisch abziehen
    "offen_max_stunden": "16",    # 'Kommen' älter als X h ohne 'Gehen' gilt als vergessen
    "begruessung": "",            # leer = Standardtext in der Sprache des Terminals
    "sprache": "de",              # Standardsprache: Terminals, Exporte, Web ohne eigene Wahl
    "sperrzeit_sekunden": "60",   # gleiche Karte so lange nicht erneut buchen (alle Terminals)
    "mobil_aktiv": "0",           # Mobil stempeln (Handy) erlaubt
    "mobil_max_tage": "30",       # mobile Buchungen älter als X Tage gehen zur Prüfung an HR
    "mobil_max_stunden": "14",    # längere Arbeitsblöcke gehen zur Prüfung an HR
    "stundenformat": "dezimal",   # Stunden als 7,75 (dezimal) oder 7:45 (hhmm); Uhrzeiten immer hh:mm
    "auftraege_aktiv": "0",       # Stunden Aufträgen zuordnen (Menü „Aufträge“)
    "einzelplatz": "0",           # eine Person (Selbstständige): keine Vier-Augen-Sperren, schlankes Menü
    "montage_mitarbeiter": "1",   # Mitarbeiter dürfen eigene Tage als Montageeinsatz markieren
}


def db_path() -> Path:
    """Pfad der Datenbankdatei aus ``config.ini`` (``[allgemein] datenbank``)."""
    return Path(config.load()["allgemein"]["datenbank"])


def connect(path=None) -> sqlite3.Connection:
    """Verbindung öffnen und für tapGrid einstellen.

    ``row_factory = sqlite3.Row`` erlaubt Zugriff über Spaltennamen (``row["vorname"]``).
    WAL, Fremdschlüssel und 5 s Wartezeit bei Sperren werden je Verbindung gesetzt, weil SQLite
    diese PRAGMAs (außer WAL) nicht dauerhaft speichert. Der Ordner wird bei Bedarf angelegt.
    """
    p = Path(path) if path else db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p, timeout=10, detect_types=0)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=5000")
    return con


def _spalten(con, tabelle):
    """Menge der Spaltennamen einer Tabelle (für Migrationen)."""
    return {r["name"] for r in con.execute(f"PRAGMA table_info({tabelle})")}


def migrieren(con: sqlite3.Connection) -> None:
    """Ältere Datenbanken auf den aktuellen Stand bringen (idempotent, beliebig oft aufrufbar).

    Neue Spalten werden mit ``ALTER TABLE … ADD COLUMN`` ergänzt. Die CHECK-Bedingung der Rolle
    lässt sich in SQLite nicht ändern; für die Rolle „selbst“ wird ``users`` deshalb einmalig
    unter neuem Namen angelegt, umkopiert und umbenannt. Fremdschlüssel sind dabei kurz aus,
    weil ``bookings`` auf ``users`` verweist.
    """
    for spalte, typ in (("ts_utc", "TEXT"), ("tz", "TEXT"), ("utc_offset", "INTEGER"), ("geraet_id", "INTEGER"),
                        ("stichprobe", "INTEGER"), ("auftrag_id", "INTEGER")):
        if spalte not in _spalten(con, "bookings"):
            con.execute(f"ALTER TABLE bookings ADD COLUMN {spalte} {typ}")
    if "validiert" not in _spalten(con, "bookings"):
        con.execute("ALTER TABLE bookings ADD COLUMN validiert INTEGER NOT NULL DEFAULT 1")
        con.execute("ALTER TABLE bookings ADD COLUMN validiert_von INTEGER")
        con.execute("ALTER TABLE bookings ADD COLUMN validiert_am TEXT")
    if _spalten(con, "auftrag_zeiten") and "buchung_id" not in _spalten(con, "auftrag_zeiten"):
        con.execute("ALTER TABLE auftrag_zeiten ADD COLUMN buchung_id INTEGER")
    sql = con.execute("SELECT sql FROM sqlite_master WHERE name='users'").fetchone()["sql"]
    if "sprache" not in _spalten(con, "users"):
        con.execute("ALTER TABLE users ADD COLUMN sprache TEXT")
        sql = con.execute("SELECT sql FROM sqlite_master WHERE name='users'").fetchone()["sql"]
    if "'selbst'" not in sql:
        # CHECK-Bedingung lässt sich in SQLite nicht ändern -> Tabelle neu aufbauen
        neu = sql.replace("CHECK (role IN ('mitarbeiter','hr','admin'))",
                          "CHECK (role IN ('mitarbeiter','selbst','hr','admin'))").replace(
            "CREATE TABLE users", "CREATE TABLE users_neu", 1)
        con.commit()
        con.execute("PRAGMA foreign_keys=OFF")
        con.execute(neu)
        con.execute("INSERT INTO users_neu SELECT * FROM users")
        con.execute("DROP TABLE users")
        con.execute("ALTER TABLE users_neu RENAME TO users")
        con.commit()
        con.execute("PRAGMA foreign_keys=ON")


def init(con: sqlite3.Connection) -> None:
    """Tabellen anlegen, migrieren, Indizes anlegen und fehlende Standard-Einstellungen eintragen.

    Reihenfolge ist wichtig: Erst die Tabellen (ohne Index), dann die Migration und erst danach die
    Indizes – ein Index auf eine Spalte, die eine alte Datenbank noch nicht hat, würde sonst scheitern.
    Vorhandene Einstellungen werden nie überschrieben (``INSERT OR IGNORE``).
    """
    con.executescript(SCHEMA.split("CREATE INDEX")[0])   # Tabellen (ohne Index, falls Spalte fehlt)
    migrieren(con)
    con.executescript(SCHEMA)
    for k, v in DEFAULT_SETTINGS.items():
        con.execute("INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)", (k, v))
    con.commit()


def get_setting(con, key, default=None):
    """Einstellung lesen; fehlt sie in der Datenbank, gilt der Wert aus ``DEFAULT_SETTINGS`` bzw. ``default``."""
    row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else DEFAULT_SETTINGS.get(key, default)


# frühere Vorgabe der Begrüßung – gilt wie „leer“, damit jedes Terminal seine Sprache zeigt
_ALTE_BEGRUESSUNG = "Bitte Karte vorhalten"


def begruessung(con) -> str:
    """Eigene Begrüßung aus den Einstellungen oder '' – dann zeigt das Terminal den Standardtext seiner Sprache."""
    text = (get_setting(con, "begruessung") or "").strip()
    return "" if text == _ALTE_BEGRUESSUNG else text


def get_int(con, key, default=0):
    """Einstellung als ganze Zahl; ungültige Einträge (Tippfehler in der Weboberfläche) fallen auf die Vorgabe zurück.

    """
    try:
        return int(float(get_setting(con, key, default)))
    except (TypeError, ValueError):
        return int(DEFAULT_SETTINGS.get(key, default))


def set_setting(con, key, value):
    """Einstellung schreiben (anlegen oder ersetzen). Commit macht der Aufrufer."""
    con.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, str(value)))


def audit(con, user_id, aktion, details=""):
    """Eintrag ins Änderungsprotokoll.

    user_id: wer es getan hat (``None`` für Terminals und Systemvorgänge); aktion: kurzer
    Schlüssel wie ``buchung_geaendert``; details: lesbarer Text mit den Einzelheiten.
    Commit macht der Aufrufer, damit Änderung und Protokoll in derselben Transaktion landen.
    """
    con.execute("INSERT INTO audit(user_id, aktion, details) VALUES (?,?,?)", (user_id, aktion, details))


def now_str() -> str:
    """Aktuelle lokale Zeit im Speicherformat ``YYYY-MM-DD HH:MM:SS``."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def normalize_uid(uid: str) -> str:
    """Karten-UID vereinheitlichen: nur Hex-Ziffern, Großbuchstaben (``'04:a2:1f'`` → ``'04A21F'``)."""
    return "".join(ch for ch in str(uid).upper() if ch in "0123456789ABCDEF")


# --------------------------------------------------------------------------- Buchen
class BuchungsErgebnis:
    """Ergebnis von :func:`stempeln`, wird vom Terminal angezeigt bzw. von der API als JSON geliefert.

    status: ``ok`` (gebucht), ``unbekannt`` (Karte keinem Mitarbeiter zugeordnet), ``inaktiv``
    (Mitarbeiter deaktiviert) oder ``gesperrt`` (dieselbe Karte innerhalb der Sperrzeit erneut).
    user: Datenbankzeile des Mitarbeiters oder ``None``; typ: ``in``/``out``; ts: Buchungszeit;
    uid: die tatsächlich erkannte UID (nach Formatumrechnung); text: kurzer Anzeigetext.
    """
    def __init__(self, status, user=None, typ=None, ts=None, uid=None, text=""):
        self.status = status   # ok | unbekannt | inaktiv | gesperrt
        self.user = user
        self.typ = typ
        self.ts = ts
        self.uid = uid
        self.text = text


def letzte_buchung(con, user_id):
    """Jüngste nicht gelöschte Buchung eines Mitarbeiters oder ``None``."""
    return con.execute(
        "SELECT * FROM bookings WHERE user_id=? AND geloescht=0 ORDER BY ts DESC, id DESC LIMIT 1",
        (user_id,)).fetchone()


def ist_anwesend(con, user_id, jetzt=None) -> bool:
    """Ist der Mitarbeiter gerade eingestempelt?

    Ja, wenn die letzte Buchung ein „Kommen“ ist und nicht älter als ``offen_max_stunden``
    (Standard 16 h). Ein älteres offenes „Kommen“ gilt als vergessenes „Gehen“ – die nächste
    Karte bucht dann wieder „Kommen“ statt einer 30-Stunden-Schicht.
    """
    jetzt = jetzt or datetime.now()
    last = letzte_buchung(con, user_id)
    if not last or last["typ"] != "in":
        return False
    max_h = get_int(con, "offen_max_stunden", 16)
    return jetzt - datetime.fromisoformat(last["ts"]) < timedelta(hours=max_h)


def stempeln(con, uid: str, terminal: str = "", sperrzeit: int = 60, jetzt=None,
             nachgereicht: bool = False, uhr_unsicher: bool = False, uid_format: str = "auto") -> BuchungsErgebnis:
    """Karte gelesen → automatisch Kommen oder Gehen buchen (Umschaltlogik).

    Ablauf:

    1. UID deuten: USB-Leser liefern dieselbe Karte je nach Modell hexadezimal, dezimal oder mit
       umgekehrter Bytefolge. :func:`kartennummer.kandidaten` liefert alle Deutungen, die erste,
       die einem Mitarbeiter gehört, gewinnt.
    2. Unbekannte Karte → in ``unknown_cards`` merken (HR kann sie dort einem Mitarbeiter zuweisen).
    3. Deaktivierter Mitarbeiter → keine Buchung.
    4. Sperrzeit: Liegt die letzte Buchung weniger als ``sperrzeit`` Sekunden zurück, wird nicht
       gebucht (Karte zu lange vorgehalten oder zweimal getippt).
    5. Anwesend → „Gehen“, sonst „Kommen“ (:func:`ist_anwesend`).

    jetzt: Buchungszeitpunkt. Normal die Serverzeit; bei Buchungen, die ein Client während eines
    Netzausfalls zwischengespeichert hat, dessen Zeitstempel (``nachgereicht=True``).
    uhr_unsicher: Der Client hatte beim Puffern keine verlässliche Uhrzeit (keine RTC, kein NTP);
    die Buchung erhält dann einen deutlichen Hinweis in der Notiz.
    uid_format: ``auto`` oder ein festes Format des Lesers (siehe ``zeit.kartennummer``).
    """
    jetzt = jetzt or datetime.now()
    user = None
    deutungen = kartennummer.kandidaten(uid, uid_format) or [""]
    for k in deutungen:                    # USB-Leser tippen die UID oft dezimal/rückwärts
        user = con.execute("SELECT * FROM users WHERE rfid_uid=?", (k,)).fetchone()
        if user is not None:
            uid = k
            break
    else:
        uid = deutungen[0]
    if user is None:
        con.execute("INSERT INTO unknown_cards(uid, last_seen, terminal) VALUES (?,?,?) "
                    "ON CONFLICT(uid) DO UPDATE SET last_seen=excluded.last_seen, terminal=excluded.terminal",
                    (uid, jetzt.strftime("%Y-%m-%d %H:%M:%S"), terminal))
        con.commit()
        return BuchungsErgebnis("unbekannt", uid=uid, text=i18n.t("terminal.karte_unbekannt"))
    if not user["aktiv"]:
        return BuchungsErgebnis("inaktiv", user=user, uid=uid, text=i18n.t("terminal.karte_gesperrt"))

    last = letzte_buchung(con, user["id"])
    if last is not None:
        delta = (jetzt - datetime.fromisoformat(last["ts"])).total_seconds()
        if 0 <= delta < sperrzeit:
            return BuchungsErgebnis("gesperrt", user=user, typ=last["typ"], ts=last["ts"], uid=uid,
                                    text=i18n.t("terminal.schon_gebucht"))
    typ = "out" if ist_anwesend(con, user["id"], jetzt) else "in"
    ts = jetzt.strftime("%Y-%m-%d %H:%M:%S")
    notiz = None
    if nachgereicht:
        notiz = i18n.t("notiz.offline_unsicher" if uhr_unsicher else "notiz.offline")
    con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, terminal, notiz) VALUES (?,?,?,?,?,?)",
                (user["id"], ts, typ, "terminal", terminal, notiz))
    con.commit()
    return BuchungsErgebnis("ok", user=user, typ=typ, ts=ts, uid=uid,
                            text=i18n.t("typ." + typ))


# --------------------------------------------------------------------------- Terminals (Clients)
def token_hash(token: str) -> str:
    """SHA-256 eines Terminal-Tokens (hex). In der Datenbank steht nur dieser Hash, nie das Token selbst."""
    import hashlib
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def terminal_anlegen(con, name: str) -> str:
    """Legt ein Terminal an und gibt das Zugangs-Token zurück.

    Das Token (24 Byte Zufall, URL-sicher) wird nur einmal angezeigt; gespeichert wird nur sein
    Hash. Geht es verloren, legt man das Terminal neu an.
    """
    import secrets
    token = secrets.token_urlsafe(24)
    con.execute("INSERT INTO terminals(name, token_hash) VALUES (?,?)", (name, token_hash(token)))
    return token


def terminal_pruefen(con, token: str, ip: str = "", info: str = ""):
    """Token eines Clients prüfen; gibt die Terminalzeile zurück oder ``None``.

    Bei Erfolg werden „zuletzt gesehen“, IP-Adresse und Info (Version, Leser) aktualisiert –
    die Weboberfläche zeigt damit unter **Terminals**, welche Geräte online sind.
    """
    if not token:
        return None
    t = con.execute("SELECT * FROM terminals WHERE token_hash=? AND aktiv=1", (token_hash(token),)).fetchone()
    if t is not None:
        con.execute("UPDATE terminals SET last_seen=?, ip=?, info=COALESCE(NULLIF(?,''), info) WHERE id=?",
                    (now_str(), ip, info, t["id"]))
        con.commit()
    return t
