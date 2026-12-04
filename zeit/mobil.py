# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Mobil stempeln: Kopplung von Handys und Prüfung der dort gepufferten Buchungen.

Das Handy speichert jede Buchung ohne Netz und überträgt sie, sobald es wieder im Firmen-WLAN ist.
Jede Buchung trägt eine laufende Nummer, den Fingerabdruck der vorigen (Kette) und eine Signatur
(HMAC-SHA256 mit dem Geräteschlüssel aus der Kopplung). Der Server prüft:

  Signatur      – Eintrag unverändert und von diesem Handy?
  Kette         – nichts gelöscht, eingefügt oder umsortiert?
  Uhr           – Abstand Handyuhr/Serveruhr seit der letzten Verbindung gleich geblieben?
                  (Zeitzonenwechsel zählen nicht: gerechnet wird in UTC)
  Zeitraum      – nicht vor der letzten Übertragung, nicht in der Zukunft, nicht zu alt
  Plausibilität – Kommen/Gehen im Wechsel, Arbeitsblock nicht zu lang

Unauffällige Buchungen werden übernommen und für die Stichprobe durch HR gekennzeichnet;
auffällige werden ebenfalls eingetragen, aber als „nicht validiert“ mit Begründung (Prüfliste).

Die Signatur verhindert nicht, dass jemand die Uhr des Handys kurz verstellt und vor der nächsten
Übertragung zurückstellt – das lässt sich nur mit Firmenhandys mit gesperrter Uhrzeit ausschließen.
"""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from zeit import db, i18n

CODE_GUELTIG_H = 24
UHR_TOLERANZ_MS = 2 * 60 * 1000        # so weit darf sich der Uhrabstand zwischen zwei Verbindungen ändern
ZUKUNFT_MS = 5 * 60 * 1000


def code_erzeugen(con, user_id: int, name: str) -> str:
    """Neues Gerät anlegen; gibt den einmaligen Kopplungscode zurück (8 Zeichen, 24 h gültig)."""
    code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8))
    bis = (datetime.now() + timedelta(hours=CODE_GUELTIG_H)).strftime("%Y-%m-%d %H:%M:%S")
    con.execute("INSERT INTO mobile_geraete(user_id, name, code_hash, code_bis) VALUES (?,?,?,?)",
                (user_id, name, db.token_hash(code.upper()), bis))
    return code


def koppeln(con, code: str, handy_ms: int, info: str = ""):
    """Kopplungscode einlösen. Gibt (gerät, schlüssel_hex) zurück oder (None, Fehlertext)."""
    code = (code or "").strip().upper().replace(" ", "").replace("-", "")
    g = con.execute("SELECT * FROM mobile_geraete WHERE code_hash=? AND aktiv=1", (db.token_hash(code),)).fetchone()
    if g is None or (g["code_bis"] and g["code_bis"] < db.now_str()):
        return None, i18n.t("mobil.fehler_code")
    user = con.execute("SELECT * FROM users WHERE id=? AND aktiv=1", (g["user_id"],)).fetchone()
    if user is None:
        return None, i18n.t("mobil.fehler_code")
    schluessel = secrets.token_hex(32)
    jetzt = server_ms()
    con.execute("UPDATE mobile_geraete SET schluessel=?, code_hash=NULL, code_bis=NULL, gekoppelt_am=?, "
                "letzte_seq=0, letzter_hash='', uhr_abstand_ms=?, letzte_sync_ms=?, letzte_sync=?, info=? WHERE id=?",
                (schluessel, db.now_str(), jetzt - int(handy_ms), jetzt, db.now_str(), info[:200], g["id"]))
    return con.execute("SELECT * FROM mobile_geraete WHERE id=?", (g["id"],)).fetchone(), schluessel


def server_ms() -> int:
    return int(datetime.now(timezone.utc).timestamp() * 1000)


def kanonisch(e: dict) -> str:
    """Signierter Text eines Eintrags – identisch zur Handy-Seite (mobil.js)."""
    return "|".join(str(e.get(k, "")) for k in ("seq", "typ", "ms", "tz", "offset", "vorher", "quelle", "tag"))


def signatur(schluessel_hex: str, e: dict) -> str:
    return hmac.new(bytes.fromhex(schluessel_hex), kanonisch(e).encode("utf-8"), hashlib.sha256).hexdigest()


def fingerabdruck(e: dict) -> str:
    return hashlib.sha256((kanonisch(e) + "|" + str(e.get("mac", ""))).encode("utf-8")).hexdigest()


def _ortszeit(utc_ms: int, offset_min: int) -> datetime:
    return (datetime.fromtimestamp(utc_ms / 1000, timezone.utc) + timedelta(minutes=offset_min)).replace(tzinfo=None)


def _letzte_buchung(con, user_id: int, utc_ms: int):
    """Letzte Buchung des Mitarbeiters vor diesem Zeitpunkt (alle Quellen, in UTC verglichen)."""
    vor = datetime.fromtimestamp(utc_ms / 1000, timezone.utc)
    kandidaten = con.execute(
        "SELECT * FROM bookings WHERE user_id=? AND geloescht=0 ORDER BY id DESC LIMIT 200", (user_id,)).fetchall()
    beste, beste_zeit = None, None
    for b in kandidaten:
        if b["ts_utc"]:
            z = datetime.fromisoformat(b["ts_utc"])
        else:
            z = datetime.fromisoformat(b["ts"]).astimezone(timezone.utc)    # Serverzeit -> UTC
        if z < vor and (beste_zeit is None or z > beste_zeit):
            beste, beste_zeit = b, z
    return beste, beste_zeit


def uebertragen(con, geraet, eintraege: list, handy_jetzt_ms: int) -> dict:
    """Gepufferte Einträge prüfen und eintragen. Gibt {"bis_seq", "neu", "pruefen"} zurück.

    Einträge mit seq <= letzte_seq wurden schon übernommen (Antwort ging verloren) und werden
    nur bestätigt. Die Einträge müssen nach seq sortiert sein.
    """
    jetzt = server_ms()
    abstand = jetzt - int(handy_jetzt_ms)
    uhr_verstellt = (geraet["uhr_abstand_ms"] is not None
                     and abs(abstand - geraet["uhr_abstand_ms"]) > UHR_TOLERANZ_MS)
    max_tage = db.get_int(con, "mobil_max_tage", 30)
    max_std = db.get_int(con, "mobil_max_stunden", 14)
    seq, vorher = geraet["letzte_seq"], geraet["letzter_hash"]
    letzte_ms = None
    neu = pruefen = 0
    terminal = i18n.t("mobil.terminal", name=geraet["name"])
    for e in sorted(eintraege, key=lambda x: int(x.get("seq", 0))):
        try:
            e_seq, e_ms, e_off = int(e["seq"]), int(e["ms"]), int(e["offset"])
            typ = e["typ"]
            assert typ in ("in", "out") and -14 * 60 <= e_off <= 14 * 60
        except (KeyError, ValueError, TypeError, AssertionError):
            continue
        if e_seq <= geraet["letzte_seq"]:
            continue                                        # schon übernommen
        gruende = []
        if not geraet["schluessel"] or not hmac.compare_digest(signatur(geraet["schluessel"], e), str(e.get("mac", ""))):
            gruende.append(i18n.t("mobil.grund_signatur"))
        if e_seq != seq + 1 or str(e.get("vorher", "")) != vorher:
            gruende.append(i18n.t("mobil.grund_kette"))
        if uhr_verstellt:
            gruende.append(i18n.t("mobil.grund_uhr"))
        # Zeitpunkt nach Serveruhr (Handyuhr mit dem aktuellen Abstand korrigiert)
        utc_ms = e_ms + abstand
        if geraet["letzte_sync_ms"] is not None and utc_ms < geraet["letzte_sync_ms"] - UHR_TOLERANZ_MS:
            gruende.append(i18n.t("mobil.grund_vor_sync"))
        if utc_ms > jetzt + ZUKUNFT_MS:
            gruende.append(i18n.t("mobil.grund_zukunft"))
        if utc_ms < jetzt - max_tage * 86400000:
            gruende.append(i18n.t("mobil.grund_alt", tage=max_tage))
        if letzte_ms is not None and e_ms < letzte_ms:
            gruende.append(i18n.t("mobil.grund_reihenfolge"))
        letzte, letzte_zeit = _letzte_buchung(con, geraet["user_id"], utc_ms)
        if letzte is not None and letzte["typ"] == typ:
            gruende.append(i18n.t("mobil.grund_wechsel"))
        if (typ == "out" and letzte is not None and letzte["typ"] == "in"
                and (utc_ms / 1000 - letzte_zeit.timestamp()) > max_std * 3600):
            gruende.append(i18n.t("mobil.grund_lang", std=max_std))
        ort = _ortszeit(utc_ms, e_off)
        utc_iso = datetime.fromtimestamp(utc_ms / 1000, timezone.utc).isoformat(timespec="seconds")
        notiz = i18n.t("mobil.notiz") + (": " + "; ".join(gruende) if gruende else "")
        con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, terminal, notiz, validiert, ts_utc, tz, "
                    "utc_offset, geraet_id, stichprobe) VALUES (?,?,?,?,?,?,?,?,?,?,?,0)",
                    (geraet["user_id"], ort.strftime("%Y-%m-%d %H:%M:%S"), typ, "mobil", terminal, notiz,
                     0 if gruende else 1, utc_iso, str(e.get("tz", ""))[:64], e_off, geraet["id"]))
        neu += 1
        pruefen += 1 if gruende else 0
        seq, vorher, letzte_ms = e_seq, fingerabdruck(e), e_ms
    con.execute("UPDATE mobile_geraete SET letzte_seq=?, letzter_hash=?, uhr_abstand_ms=?, letzte_sync_ms=?, "
                "letzte_sync=? WHERE id=?", (max(seq, geraet["letzte_seq"]), vorher, abstand, jetzt, db.now_str(),
                                             geraet["id"]))
    if neu:
        db.audit(con, None, "mobil_uebertragen", f"Gerät {geraet['id']} ({geraet['name']}): {neu} Buchungen, "
                                                 f"{pruefen} zur Prüfung")
    return {"bis_seq": max(seq, geraet["letzte_seq"]), "neu": neu, "pruefen": pruefen}


def ortszeit_text(b) -> str:
    """„08:00 Shanghai (UTC+8)“ für mobile Buchungen, sonst ""."""
    if not b["tz"] and b["utc_offset"] is None:
        return ""
    off = b["utc_offset"] or 0
    h, m = divmod(abs(off), 60)
    utc = f"UTC{'+' if off >= 0 else '-'}{h}" + (f":{m:02d}" if m else "")
    ort = (b["tz"] or "").split("/")[-1].replace("_", " ")
    return f"{ort} ({utc})" if ort else utc
