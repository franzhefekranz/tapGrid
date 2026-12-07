# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Aufträge, Stundenzuordnung und Montageeinsätze.

Arbeitszeit wird wie bisher gestempelt (Kommen/Gehen). Danach – am selben Abend oder Tage später –
verteilt der Mitarbeiter oder HR in der Weboberfläche die Nettozeit eines Tages auf Aufträge.
Die Zuordnung ist eine eigene Tabelle (``auftrag_zeiten``) und verändert keine Buchung und keinen
Saldo; sie dient nur der Auswertung je Auftrag (Nachkalkulation, Abrechnung).

Aufträge pflegt HR in tapGrid (Nummer, Bezeichnung, Kunde) oder liest sie als CSV aus einem
ERP- oder Warenwirtschaftssystem ein (:func:`csv_import`). Abgeschlossene Aufträge (``aktiv = 0``)
bleiben mit ihren Stunden erhalten, nehmen aber keine neuen Zuordnungen an.

Montageeinsatz: Ein Tag eines Mitarbeiters kann als Montageeinsatz markiert werden (Tabelle
``tage``). An solchen Tagen zieht :func:`zeit.calc.auswertung` keine automatische Pause ab.
Die Pausenpflicht nach § 4 ArbZG gilt trotzdem; der Betrieb regelt, wie sie dort erfasst wird.
"""
import csv
import io
import re
from datetime import date, datetime, timedelta

from zeit import db

# Spaltennamen, die beim CSV-Import erkannt werden (klein geschrieben, ohne Leer- und Sonderzeichen)
_SPALTEN = {
    "nummer": ("nummer", "auftragsnummer", "auftrag", "auftragsnr", "nr", "number", "ordernumber", "order", "orderno",
               "projekt", "projektnummer", "project"),
    "bezeichnung": ("bezeichnung", "beschreibung", "titel", "name", "description", "title"),
    "kunde": ("kunde", "kundenname", "customer", "client"),
    "aktiv": ("aktiv", "status", "offen", "active", "open"),
}
_NEIN = {"0", "nein", "no", "false", "geschlossen", "abgeschlossen", "erledigt", "closed", "done", "inaktiv", "inactive"}


# ------------------------------------------------------------------ Hilfen
def minuten_lesen(text: str):
    """Dauer aus einer Eingabe lesen: ``2:30``, ``2,5``, ``2.5`` oder ``150m`` → Minuten (int); ungültig → ``None``.

    Eine Zahl ohne Einheit gilt als Stunden (``3`` = 3 h), weil Stunden so üblicherweise eingetragen werden.
    """
    t = str(text or "").strip().lower().replace(" ", "").replace("h", "")
    if not t:
        return None
    m = re.fullmatch(r"(\d{1,2}):([0-5]\d)", t)
    if m:
        wert = int(m.group(1)) * 60 + int(m.group(2))
    elif re.fullmatch(r"\d+m(in)?", t):
        wert = int(re.match(r"\d+", t).group())
    elif re.fullmatch(r"\d+([.,]\d+)?", t):
        wert = round(float(t.replace(",", ".")) * 60)
    else:
        return None
    return wert if 0 < wert <= 24 * 60 else None


def _schluessel(spalte: str) -> str:
    """Spaltenüberschrift vereinfachen: klein, nur Buchstaben und Ziffern."""
    return re.sub(r"[^a-z0-9]", "", spalte.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue"))


# ------------------------------------------------------------------ Aufträge
def auftraege(con, nur_aktiv=False):
    """Alle Aufträge, offene zuerst, dann nach Nummer; mit Summe der zugeordneten Minuten."""
    sql = ("SELECT a.*, COALESCE(SUM(z.minuten), 0) AS minuten FROM auftraege a "
           "LEFT JOIN auftrag_zeiten z ON z.auftrag_id = a.id "
           + ("WHERE a.aktiv = 1 " if nur_aktiv else "") +
           "GROUP BY a.id ORDER BY a.aktiv DESC, a.nummer")
    return con.execute(sql).fetchall()


def anlegen(con, nummer, bezeichnung="", kunde="", aktiv=True):
    """Auftrag anlegen; gibt die ID zurück. Wirft ``ValueError`` bei leerer oder doppelter Nummer."""
    nummer = str(nummer or "").strip()
    if not nummer:
        raise ValueError("nummer")
    if con.execute("SELECT 1 FROM auftraege WHERE nummer=?", (nummer,)).fetchone():
        raise ValueError("doppelt")
    cur = con.execute("INSERT INTO auftraege(nummer, bezeichnung, kunde, aktiv) VALUES (?,?,?,?)",
                      (nummer, (bezeichnung or "").strip(), (kunde or "").strip(), 1 if aktiv else 0))
    return cur.lastrowid


def csv_import(con, inhalt: bytes):
    """Auftragsliste aus CSV einlesen (Export eines ERP, Excel „CSV UTF-8“ oder „CSV (Trennzeichen-getrennt)“).

    Erkennt Trennzeichen und Kodierung (über :func:`zeit.i18n.csv_lesen`-Regeln), eine Kopfzeile mit
    üblichen Spaltennamen (Nummer/Auftragsnummer/Order, Bezeichnung/Description, Kunde/Customer,
    Status/Aktiv) oder – ohne erkennbare Kopfzeile – die Reihenfolge Nummer; Bezeichnung; Kunde.
    Neue Nummern werden angelegt, vorhandene aktualisiert (Bezeichnung, Kunde, Status, sofern die
    Spalte vorhanden ist). Nichts wird gelöscht.

    Rückgabe: ``{"neu": n, "geaendert": n, "unveraendert": n, "fehler": [zeilennummern]}``.
    """
    for kodierung in ("utf-8-sig", "cp1252"):
        try:
            text = inhalt.decode(kodierung)
            break
        except UnicodeDecodeError:
            continue
    zeilen = [z for z in text.splitlines() if z.strip()]
    if not zeilen:
        return {"neu": 0, "geaendert": 0, "unveraendert": 0, "fehler": []}
    try:
        trenner = csv.Sniffer().sniff(zeilen[0], delimiters=";,\t|").delimiter
    except csv.Error:
        trenner = ";"
    daten = list(csv.reader(io.StringIO("\n".join(zeilen)), delimiter=trenner))
    kopf = [_schluessel(s) for s in daten[0]]
    zuordnung = {}
    for feld, namen in _SPALTEN.items():
        for i, k in enumerate(kopf):
            if k in namen and feld not in zuordnung:
                zuordnung[feld] = i
    if "nummer" in zuordnung:
        daten = daten[1:]
    else:                               # keine Kopfzeile: feste Reihenfolge
        zuordnung = {"nummer": 0, "bezeichnung": 1, "kunde": 2}
    erg = {"neu": 0, "geaendert": 0, "unveraendert": 0, "fehler": []}
    start = 2 if len(daten) < len(zeilen) else 1
    for nr, z in enumerate(daten, start=start):
        def wert(feld):
            i = zuordnung.get(feld)
            return z[i].strip() if i is not None and i < len(z) else None
        nummer = wert("nummer")
        if not nummer:
            erg["fehler"].append(nr)
            continue
        aktiv_text = wert("aktiv")
        aktiv = None if aktiv_text is None or aktiv_text == "" else _schluessel(aktiv_text) not in _NEIN
        alt = con.execute("SELECT * FROM auftraege WHERE nummer=?", (nummer,)).fetchone()
        if not alt:
            anlegen(con, nummer, wert("bezeichnung") or "", wert("kunde") or "", True if aktiv is None else aktiv)
            erg["neu"] += 1
            continue
        neu = {"bezeichnung": wert("bezeichnung"), "kunde": wert("kunde"),
               "aktiv": None if aktiv is None else int(aktiv)}
        neu = {k: v for k, v in neu.items() if v is not None and v != alt[k]}
        if neu:
            con.execute(f"UPDATE auftraege SET {', '.join(k + '=?' for k in neu)} WHERE id=?",
                        (*neu.values(), alt["id"]))
            erg["geaendert"] += 1
        else:
            erg["unveraendert"] += 1
    return erg


# ------------------------------------------------------------------ Stundenzuordnung
def tag_zuordnungen(con, user_id, datum: date):
    """Zuordnungen eines Mitarbeiters an einem Tag mit Auftragsnummer und -bezeichnung."""
    return con.execute(
        "SELECT z.*, a.nummer, a.bezeichnung, a.kunde, a.aktiv FROM auftrag_zeiten z "
        "JOIN auftraege a ON a.id = z.auftrag_id WHERE z.user_id=? AND z.datum=? ORDER BY z.id",
        (user_id, datum.isoformat())).fetchall()


def zuordnen(con, user_id, datum: date, auftrag_id, minuten, notiz, von_user_id):
    """Stunden eines Tages einem Auftrag zuordnen; gibt die neue ID zurück.

    Wirft ``ValueError`` bei unbekanntem oder abgeschlossenem Auftrag, ungültiger Dauer oder einem Tag
    in der Zukunft. Ob mehr zugeordnet wird als gearbeitet wurde, prüft die Weboberfläche (Hinweis).
    """
    a = con.execute("SELECT * FROM auftraege WHERE id=?", (auftrag_id,)).fetchone()
    if not a or not a["aktiv"]:
        raise ValueError("auftrag")
    if not isinstance(minuten, int) or not 0 < minuten <= 24 * 60:
        raise ValueError("minuten")
    if datum > date.today():
        raise ValueError("zukunft")
    cur = con.execute("INSERT INTO auftrag_zeiten(user_id, datum, auftrag_id, minuten, notiz, erfasst_von) "
                      "VALUES (?,?,?,?,?,?)", (user_id, datum.isoformat(), a["id"], minuten,
                                               (notiz or "").strip() or None, von_user_id))
    return cur.lastrowid


def aus_buchungen(con, user_id, datum: date) -> int:
    """Automatische Zuordnungen eines Tages aus den Buchungen neu berechnen; gibt die Zahl der Blöcke zurück.

    Ein Block beginnt mit einem „Kommen“, das einen Auftrag trägt (am Handy gewählt), und endet mit dem
    nächsten „Gehen“ – auch nach Mitternacht; er zählt zum Tag des Kommens. Seine Dauer wird über die
    echten Zeitpunkte (``ts_utc``) gerechnet, sodass Zeitzonen keine Rolle spielen. Die automatischen
    Zeilen (``buchung_id`` gesetzt) werden jedes Mal komplett ersetzt; so stimmen sie auch nach einer
    Korrektur, Ablehnung oder Löschung von Buchungen. Von Hand eingetragene Zuordnungen bleiben unberührt.
    Commit macht der Aufrufer.
    """
    con.execute("DELETE FROM auftrag_zeiten WHERE user_id=? AND datum=? AND buchung_id IS NOT NULL",
                (user_id, datum.isoformat()))
    rows = con.execute("SELECT * FROM bookings WHERE user_id=? AND geloescht=0 AND ts>=? AND ts<? ORDER BY ts, id",
                       (user_id, datum.isoformat(), (datum + timedelta(days=2)).isoformat())).fetchall()

    def zeit(r):
        if r["ts_utc"]:
            return datetime.fromisoformat(r["ts_utc"]).astimezone().replace(tzinfo=None)
        return datetime.fromisoformat(r["ts"])

    n = 0
    for i, r in enumerate(rows):
        if r["typ"] != "in" or not r["auftrag_id"] or r["ts"][:10] != datum.isoformat():
            continue
        ende = rows[i + 1] if i + 1 < len(rows) else None
        if ende is None or ende["typ"] != "out":
            continue                                    # Block noch offen oder Gehen fehlt
        minuten = int(round((zeit(ende) - zeit(r)).total_seconds() / 60))
        if minuten <= 0:
            continue
        con.execute("INSERT INTO auftrag_zeiten(user_id, datum, auftrag_id, minuten, buchung_id) VALUES (?,?,?,?,?)",
                    (user_id, datum.isoformat(), r["auftrag_id"], min(minuten, 24 * 60), r["id"]))
        n += 1
    return n


def montage(con, user_id, datum: date) -> bool:
    """Ist der Tag als Montageeinsatz markiert?"""
    r = con.execute("SELECT montage FROM tage WHERE user_id=? AND datum=?", (user_id, datum.isoformat())).fetchone()
    return bool(r and r["montage"])


def montage_setzen(con, user_id, datum: date, an: bool, von_user_id):
    """Montageeinsatz für einen Tag setzen oder entfernen (Commit und Protokoll macht der Aufrufer)."""
    con.execute("INSERT INTO tage(user_id, datum, montage, geaendert_von, geaendert_am) VALUES (?,?,?,?,?) "
                "ON CONFLICT(user_id, datum) DO UPDATE SET montage=excluded.montage, "
                "geaendert_von=excluded.geaendert_von, geaendert_am=excluded.geaendert_am",
                (user_id, datum.isoformat(), 1 if an else 0, von_user_id, db.now_str()))


# ------------------------------------------------------------------ Auswertung
def auswertung(con, von: date, bis: date, auftrag_id=None, user_id=None):
    """Zugeordnete Stunden im Zeitraum, wahlweise für einen Auftrag und/oder Mitarbeiter.

    Rückgabe: ``{"zeilen": [...], "je_auftrag": [...], "je_mitarbeiter": [...], "summe": minuten}``.
    zeilen: jede Zuordnung mit Datum, Mitarbeiter, Auftrag, Minuten, Notiz (für Export und Nachweis).
    je_auftrag / je_mitarbeiter: Summen zum schnellen Überblick.
    """
    bed, werte = ["z.datum BETWEEN ? AND ?"], [von.isoformat(), bis.isoformat()]
    if auftrag_id:
        bed.append("z.auftrag_id=?")
        werte.append(auftrag_id)
    if user_id:
        bed.append("z.user_id=?")
        werte.append(user_id)
    wo = " AND ".join(bed)
    zeilen = con.execute(
        "SELECT z.*, a.nummer, a.bezeichnung, a.kunde, u.vorname, u.nachname, u.personalnr "
        "FROM auftrag_zeiten z JOIN auftraege a ON a.id=z.auftrag_id JOIN users u ON u.id=z.user_id "
        f"WHERE {wo} ORDER BY z.datum, u.nachname, u.vorname, a.nummer", werte).fetchall()
    je_auftrag = con.execute(
        "SELECT a.id, a.nummer, a.bezeichnung, a.kunde, SUM(z.minuten) AS minuten, COUNT(DISTINCT z.user_id) AS personen "
        f"FROM auftrag_zeiten z JOIN auftraege a ON a.id=z.auftrag_id WHERE {wo} "
        "GROUP BY a.id ORDER BY a.nummer", werte).fetchall()
    je_mitarbeiter = con.execute(
        "SELECT u.id, u.vorname, u.nachname, SUM(z.minuten) AS minuten "
        f"FROM auftrag_zeiten z JOIN users u ON u.id=z.user_id WHERE {wo} "
        "GROUP BY u.id ORDER BY u.nachname, u.vorname", werte).fetchall()
    return {"zeilen": zeilen, "je_auftrag": je_auftrag, "je_mitarbeiter": je_mitarbeiter,
            "summe": sum(r["minuten"] for r in zeilen)}
