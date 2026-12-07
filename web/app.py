#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Weboberfläche und HTTP-API von tapGrid (Flask).

Betrieb: unter Linux läuft die App mit waitress auf ``127.0.0.1:8080`` hinter nginx, das HTTPS
übernimmt (``tapgrid-web.service``). Unter Windows startet ``web.server`` einen eingebauten
HTTPS-Server (cheroot). Zum Entwickeln: ``python3 -m web.app`` (ohne HTTPS).

Rollen (``zeit.db.ROLLEN_RANG``, jede Rolle darf alles der Rollen darunter):

==========  ==============================================================================
mitarbeiter eigene Zeiten, Summen, Saldo, Urlaub ansehen und exportieren, Anträge stellen
selbst      darf eigene Zeiten direkt eingeben (ohne Antrag); diese Buchungen bleiben bis
            zur Validierung durch HR „nicht validiert“
hr          alle Mitarbeiter (außer Admins) verwalten, Karten zuordnen, Buchungen korrigieren,
            Abwesenheiten/Feiertage, Anträge, Validierung, Handys, Anwesenheit, Exporte
admin       zusätzlich Rollen und Admins, Einstellungen, Terminals, Protokoll, Datensicherung
==========  ==============================================================================

Aufbau der Adressen:

=================  ===========================================================
``/``              Übersicht, eigene Zeiten, Export, Anträge, Selbsterfassung
``/v/…``           Verwaltung (HR): Mitarbeiter, Tage, Anträge, Karten, Feiertage,
                   Validierung, Handys, Anwesenheit
``/a/…``           Administration: Einstellungen, Terminals, Protokoll, Sicherung
``/mobil/``        Web-App für Handys (Service Worker, Manifest)
``/api/v1/…``      API für Client-Terminals (Bearer-Token statt Sitzung)
``/api/mobil/…``   API der Handy-Web-App (HMAC-Signatur statt Sitzung)
``/ca.crt``        Stammzertifikat zum Installieren auf Handys und PCs
=================  ===========================================================

Sicherheit:

* Sitzungscookie nur über HTTPS, ``HttpOnly``, ``SameSite=Lax``; Ablauf nach ``session_minuten``.
* Jedes Formular trägt ein CSRF-Token aus der Sitzung, das bei jedem POST geprüft wird.
* Anmeldebremse: ab dem dritten Fehlversuch je Benutzername steigende Wartezeit (2^n s, max. 5 min).
* Vier-Augen-Prinzip: HR korrigiert, validiert und genehmigt nie die eigenen Zeiten.
* Buchungen werden bei Korrekturen nie überschrieben: Das Original erhält ``geloescht = 1``,
  die Korrektur ist eine neue Buchung mit Grund; alles steht zusätzlich im Protokoll.
* Sicherheits-Header (nosniff, DENY für Frames, HSTS bei HTTPS).

Alle Texte kommen über ``t()`` aus ``i18n/texte.csv``; die Sprache wird je Anfrage ermittelt
(:func:`sprache_ermitteln`).
"""
import functools
import json
import secrets
import sqlite3
import sys
import tempfile
import time
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from flask import (Flask, Response, abort, flash, g, redirect, render_template, request, send_file,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from zeit import auftraege, calc, config, db, i18n, mobil, kartennummer
from zeit.i18n import t
from web import export

cfg = config.load()
app = Flask(__name__)


def _secret_key():
    """Schlüssel zum Signieren der Sitzungscookies.

    Steht keiner in ``[web] secret_key``, wird beim ersten Start einer erzeugt und in der Tabelle
    ``settings`` gespeichert – so überleben Anmeldungen einen Neustart, und mehrere waitress-Threads
    benutzen denselben Schlüssel. Der Spiegel-Dienst überträgt ihn nicht.
    """
    k = cfg["web"]["secret_key"].strip()
    if k:
        return k
    con = db.connect()
    db.init(con)
    k = db.get_setting(con, "secret_key")
    if not k:
        k = secrets.token_hex(32)
        db.set_setting(con, "secret_key", k)
        con.commit()
    con.close()
    return k


HTTPS = config.ja(cfg["web"].get("https", "nein"))
if HTTPS:
    # nginx terminiert TLS und reicht Protokoll + Client-IP per Header weiter
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

app.config.update(
    SESSION_COOKIE_SECURE=HTTPS,
    SECRET_KEY=_secret_key(),
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=int(cfg["web"]["session_minuten"])),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

ROLLEN_RANG = db.ROLLEN_RANG
_fehlversuche = {}   # Login-Bremse: username -> (anzahl, gesperrt_bis)


# --------------------------------------------------------------------------- Infrastruktur
def get_db():
    """Datenbankverbindung der aktuellen Anfrage (einmal je Anfrage geöffnet, in ``flask.g`` gemerkt)."""
    if "con" not in g:
        g.con = db.connect()
    return g.con


@app.teardown_appcontext
def _close(_exc):
    """Verbindung am Ende der Anfrage schließen."""
    con = g.pop("con", None)
    if con is not None:
        con.close()


def aktueller_user():
    """Angemeldeter, aktiver Benutzer als Datenbankzeile oder ``None`` (je Anfrage zwischengespeichert). Ein
    deaktivierter Benutzer gilt sofort als abgemeldet.

    """
    if "uid" not in session:
        return None
    if "user" not in g:
        g.user = get_db().execute("SELECT * FROM users WHERE id=? AND aktiv=1", (session["uid"],)).fetchone()
    return g.user


def rolle_mind(rolle):
    """Hat der angemeldete Benutzer mindestens diese Rolle? (für Vorlagen und Bedingungen)"""
    u = aktueller_user()
    return u is not None and ROLLEN_RANG[u["role"]] >= ROLLEN_RANG[rolle]


def login_noetig(rolle="mitarbeiter"):
    """Decorator für Seiten, die eine Anmeldung und mindestens die Rolle ``rolle`` brauchen.

    Nicht angemeldet → Anmeldeseite (mit Rücksprung); Passwort muss geändert werden (Startpasswort
    oder von HR zurückgesetzt) → Passwortseite; Rolle zu niedrig → 403.
    """
    def deco(f):
        @functools.wraps(f)
        def wrapper(*a, **kw):
            u = aktueller_user()
            if u is None:
                return redirect(url_for("login", next=request.path))
            if u["pw_aendern"] and request.endpoint not in ("passwort", "logout"):
                flash(t("meld.pw_festlegen"), "warn")
                return redirect(url_for("passwort"))
            if ROLLEN_RANG[u["role"]] < ROLLEN_RANG[rolle]:
                abort(403)
            return f(*a, **kw)
        return wrapper
    return deco


def einzelplatz() -> bool:
    """Einzelplatz-Modus (eine selbstständige Person): Vier-Augen-Sperren entfallen, Menü ist schlanker."""
    return db.get_setting(get_db(), "einzelplatz") == "1"


def darf_sehen(ziel_id: int) -> bool:
    """Darf der angemeldete Benutzer die Daten dieses Mitarbeiters sehen? (eigene immer, fremde ab HR)"""
    u = aktueller_user()
    return u["id"] == ziel_id or rolle_mind("hr")


def darf_bearbeiten(ziel) -> bool:
    """Darf der angemeldete Benutzer diesen Mitarbeiter bearbeiten? HR darf Mitarbeiter und HR bearbeiten, aber keine
    Administratoren; Admins alles.

    """
    u = aktueller_user()
    if u["role"] == "admin":
        return True
    return u["role"] == "hr" and ziel["role"] != "admin"


def ziel_user(param="user"):
    """Mitarbeiter, um den es auf der Seite geht, aus dem Parameter ``param`` (Standard: der angemeldete Benutzer).

    Mitarbeiter können so nur ihre eigenen Daten abrufen; eine fremde ID ergibt 403, eine
    unbekannte 404, eine ungültige 400.
    """
    u = aktueller_user()
    try:
        uid = int(request.values.get(param) or u["id"])
    except ValueError:
        abort(400)
    if not darf_sehen(uid):
        abort(403)
    z = get_db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if z is None:
        abort(404)
    return z


def protokoll(aktion, details=""):
    """Eintrag ins Änderungsprotokoll mit dem angemeldeten Benutzer (Commit macht der Aufrufer)."""
    u = aktueller_user()
    db.audit(get_db(), u["id"] if u else None, aktion, details)


def csrf_token():
    """CSRF-Token der Sitzung (bei Bedarf erzeugt); steht als verstecktes Feld in jedem Formular."""
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def sprache_ermitteln():
    """Sprache der Anfrage: Benutzereinstellung > Auswahl in der Sitzung > Browser (``Accept-Language``) >
    Standardsprache des Servers.

    """
    u = aktueller_user()
    for code in ((u["sprache"] if u is not None else None), session.get("sprache"),
                 i18n.aus_accept_language(request.headers.get("Accept-Language", ""))):
        if i18n.gueltig(code):
            return i18n.gueltig(code)
    return i18n.gueltig(db.get_setting(get_db(), "sprache")) or i18n.QUELLE


@app.before_request
def _vorher():
    """Vor jeder Anfrage: Sitzung verlängern, Stundenformat und Sprache setzen, bei POST das CSRF-Token prüfen.

    API-Anfragen (``/api/…``) benutzen die Standardsprache des Servers und weder Sitzung noch
    CSRF – sie authentisieren sich mit Token bzw. Signatur.
    """
    session.permanent = True
    calc.stundenformat_setzen(db.get_setting(get_db(), "stundenformat"))   # Stunden dezimal oder h:mm
    if request.path.startswith("/api/"):
        i18n.setze(db.get_setting(get_db(), "sprache"))
        return None          # API: Token statt Sitzung/CSRF
    i18n.setze(sprache_ermitteln())
    if request.method == "POST":
        if request.form.get("csrf") != session.get("csrf"):
            abort(400, t("meld.csrf"))


@app.after_request
def _sicherheitsheader(resp):
    """Sicherheits-Header an jede Antwort anhängen (nosniff, keine Frames, Referrer nur eigene Seite, HSTS bei HTTPS).

    """
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    if HTTPS and request.is_secure:
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    return resp


@app.context_processor
def _ctx():
    """Variablen und Hilfsfunktionen, die in allen Vorlagen zur Verfügung stehen (``me``, ``_``, ``fmt``,
    ``rolle_mind``, Sprachen, Namen von Rollen und Abwesenheiten …).

    """
    return {"me": aktueller_user(), "csrf_token": csrf_token, "fmt": calc.fmt_min, "rolle_mind": rolle_mind,
            "ROLLEN": db.rollen_namen(), "ABW": db.abwesenheiten(), "firma": db.get_setting(get_db(), "firma"),
            "heute": date.today(), "_": t, "sprache": i18n.aktuell(), "SPRACHEN": i18n.sprachen(),
            "monat_name": i18n.monat, "wt": i18n.wochentag,
            "quelle": lambda q: t("quelle." + q) if i18n.hat("quelle." + q) else q,
            "aktion": lambda a: t("aktion." + a) if i18n.hat("aktion." + a) else a,
            "ortszeit": mobil.ortszeit_text, "lokal_offset": _lokal_offset, "stundenformat": calc.STUNDEN["format"],
            "auftraege_aktiv": db.get_setting(get_db(), "auftraege_aktiv") == "1", "einzelplatz": einzelplatz()}


def _lokal_offset(b):
    """UTC-Abstand der Serverzeit (Minuten) zum Zeitpunkt der Buchung – für die Ortszeit-Markierung."""
    try:
        return int(datetime.fromisoformat(b["ts_utc"]).astimezone().utcoffset().total_seconds() // 60)
    except (TypeError, ValueError, KeyError, IndexError):
        return None


@app.template_filter("dt")
def _dt(s, art="datum_zeit"):
    """Datum mit Uhrzeit im Format der aktuellen Sprache (art = Schlüssel format.<art>)."""
    return i18n.datum(s, art)


@app.template_filter("datum")
def _datum(s, art="datum"):
    """Vorlagenfilter ``datum``: Datum (ohne Uhrzeit) im Format der aktuellen Sprache."""
    return i18n.datum(s[:10] if isinstance(s, str) else s, art)


@app.errorhandler(403)
def _403(_e):
    """Fehlerseite „keine Berechtigung“."""
    return render_template("fehler.html", code=403, text=t("meld.keine_berechtigung")), 403


@app.errorhandler(404)
def _404(_e):
    """Fehlerseite „nicht gefunden“."""
    return render_template("fehler.html", code=404, text=t("meld.nicht_gefunden")), 404


def monat_param():
    """Monat aus dem Parameter ``monat=JJJJ-MM`` (Standard: aktueller Monat) als ``(jahr, monat)``; ungültig → 400."""
    m = request.args.get("monat") or date.today().strftime("%Y-%m")
    try:
        j, mo = (int(x) for x in m.split("-"))
        date(j, mo, 1)
    except (ValueError, TypeError):
        abort(400)
    return j, mo


def mitarbeiter_liste(nur_aktiv=True):
    """Mitarbeiter alphabetisch nach Nachname; ``nur_aktiv=False`` schließt deaktivierte ein."""
    sql = "SELECT * FROM users" + (" WHERE aktiv=1" if nur_aktiv else "") + " ORDER BY nachname, vorname"
    return get_db().execute(sql).fetchall()


# --------------------------------------------------------------------------- Anmeldung
@app.route("/login", methods=["GET", "POST"])
def login():
    """Anmeldeseite. Benutzername ohne Groß-/Kleinschreibung, Passwort gegen den gespeicherten Hash (werkzeug,
    pbkdf2/scrypt).

    Erfolg: Sitzung neu beginnen (verhindert Session Fixation), Protokolleintrag, Rücksprung auf
    ``next`` – nur innerhalb der eigenen Seite, nie auf fremde Adressen. Misserfolg: Zähler je
    Benutzername; ab dem dritten Fehlversuch Sperre von 2^n Sekunden (höchstens 5 min).
    """
    if request.method == "POST":
        name = request.form.get("username", "").strip().lower()
        pw = request.form.get("password", "")
        anz, bis = _fehlversuche.get(name, (0, 0))
        if bis > time.time():
            flash(t("meld.fehlversuche", s=int(bis - time.time())), "error")
            return render_template("login.html"), 429
        u = get_db().execute("SELECT * FROM users WHERE lower(username)=?", (name,)).fetchone()
        if u and u["aktiv"] and check_password_hash(u["pw_hash"], pw):
            _fehlversuche.pop(name, None)
            session.clear()
            session["uid"] = u["id"]
            csrf_token()
            g.user = u
            protokoll("login")
            get_db().commit()
            ziel = request.args.get("next", "")
            return redirect(ziel if ziel.startswith("/") and not ziel.startswith("//") else url_for("index"))
        anz += 1
        _fehlversuche[name] = (anz, time.time() + min(300, 2 ** anz) if anz >= 3 else 0)
        flash(t("meld.login_falsch"), "error")
    return render_template("login.html")


@app.route("/sprache/<code>")
def sprache_waehlen(code):
    """Sprache umschalten (Fußzeile). Angemeldete Benutzer behalten die Wahl dauerhaft."""
    code = i18n.gueltig(code)
    if code:
        session["sprache"] = code
        u = aktueller_user()
        if u is not None:
            get_db().execute("UPDATE users SET sprache=? WHERE id=?", (code, u["id"]))
            get_db().commit()
    ziel = request.args.get("next", "")
    return redirect(ziel if ziel.startswith("/") and not ziel.startswith("//") else url_for("index"))


@app.route("/logout")
def logout():
    """Abmelden: Sitzung löschen."""
    session.clear()
    return redirect(url_for("login"))


@app.route("/passwort", methods=["GET", "POST"])
@login_noetig()
def passwort():
    """Eigenes Konto: Passwort ändern (mindestens 8 Zeichen, altes Passwort nötig) oder die eigene Sprache wählen.

    Nach dem Ändern entfällt die Pflicht zum Passwortwechsel (``pw_aendern = 0``).
    """
    u = aktueller_user()
    if request.method == "POST" and request.form.get("aktion") == "sprache":
        code = i18n.gueltig(request.form.get("sprache"))
        get_db().execute("UPDATE users SET sprache=? WHERE id=?", (code, u["id"]))
        get_db().commit()
        session.pop("sprache", None)
        i18n.setze(code or sprache_ermitteln())
        flash(t("pw.gespeichert_sprache"), "ok")
        return redirect(url_for("passwort"))
    if request.method == "POST":
        alt, neu, neu2 = (request.form.get(k, "") for k in ("alt", "neu", "neu2"))
        if not check_password_hash(u["pw_hash"], alt):
            flash(t("meld.pw_alt_falsch"), "error")
        elif len(neu) < 8:
            flash(t("meld.pw_zu_kurz"), "error")
        elif neu != neu2:
            flash(t("meld.pw_ungleich"), "error")
        else:
            get_db().execute("UPDATE users SET pw_hash=?, pw_aendern=0 WHERE id=?",
                             (generate_password_hash(neu), u["id"]))
            protokoll("passwort_geaendert")
            get_db().commit()
            flash(t("meld.pw_geaendert"), "ok")
            return redirect(url_for("index"))
    return render_template("passwort.html")


# --------------------------------------------------------------------------- Mitarbeiter-Bereich
@app.route("/")
@login_noetig()
def index():
    """Übersicht (Dashboard): anwesend ja/nein, letzte Buchung, heute/Woche/Monat, Saldo, Urlaub, offene Anträge.

    Ab HR zusätzlich Zähler für offene Anträge, unbekannte Karten, Anwesende und Buchungen zur Validierung.
    """
    con = get_db()
    u = aktueller_user()
    heute = date.today()
    mon_von, mon_bis = calc.monat_bereich(heute.year, heute.month)
    woche_von = heute - timedelta(days=heute.weekday())
    aw_monat = calc.auswertung(con, u, mon_von, mon_bis)
    aw_woche = calc.auswertung(con, u, woche_von, woche_von + timedelta(days=6))
    heute_t = next(x for x in aw_monat["tage"] if x["datum"] == heute)
    daten = {
        "anwesend": db.ist_anwesend(con, u["id"]),
        "letzte": db.letzte_buchung(con, u["id"]),
        "heute": heute_t, "woche": aw_woche["summe"], "monat": aw_monat["summe"],
        "saldo": calc.saldo(con, u), "urlaub": calc.urlaub(con, u, heute.year),
        "antraege_offen": con.execute("SELECT count(*) FROM requests WHERE status='offen' AND user_id=?",
                                      (u["id"],)).fetchone()[0],
    }
    if rolle_mind("hr"):
        daten["hr_antraege"] = con.execute("SELECT count(*) FROM requests WHERE status='offen'").fetchone()[0]
        daten["hr_karten"] = con.execute("SELECT count(*) FROM unknown_cards").fetchone()[0]
        daten["hr_anwesend"] = sum(1 for m in mitarbeiter_liste() if db.ist_anwesend(con, m["id"]))
        daten["hr_validierung"] = con.execute(
            "SELECT count(*) FROM bookings WHERE validiert=0 AND geloescht=0 AND user_id!=?", (u["id"],)).fetchone()[0]
    daten["eigene_unvalidiert"] = con.execute(
        "SELECT count(*) FROM bookings WHERE validiert=0 AND geloescht=0 AND user_id=?", (u["id"],)).fetchone()[0]
    return render_template("dashboard.html", **daten)


@app.route("/zeiten")
@login_noetig()
def zeiten():
    """Monatsansicht der Zeiten (eigene oder – ab HR – eines gewählten Mitarbeiters) mit Saldo zum Monatsende und
    Urlaub.

    """
    con = get_db()
    z = ziel_user()
    j, m = monat_param()
    von, bis = calc.monat_bereich(j, m)
    aw = calc.auswertung(con, z, von, bis)
    vor = (von - timedelta(days=1)).strftime("%Y-%m")
    nach = (bis + timedelta(days=1)).strftime("%Y-%m")
    return render_template("zeiten.html", aw=aw, ziel=z, jahr=j, monat=m, vor=vor, nach=nach,
                           saldo=calc.saldo(con, z, bis), urlaub=calc.urlaub(con, z, j),
                           liste=mitarbeiter_liste(False) if rolle_mind("hr") else None)


@app.route("/export")
@login_noetig()
def export_route():
    """Export als CSV, Excel (xlsx) oder PDF für einen Zeitraum von höchstens 400 Tagen.

    ``user=alle`` (ab HR) exportiert alle aktiven Mitarbeiter in eine Datei. Jeder Export wird protokolliert.
    """
    con = get_db()
    fmt = request.args.get("format", "csv")
    try:
        von = date.fromisoformat(request.args["von"])
        bis = date.fromisoformat(request.args["bis"])
    except (KeyError, ValueError):
        abort(400)
    if bis < von or (bis - von).days > 400:
        abort(400, t("meld.zeitraum"))
    if request.args.get("user") == "alle":
        if not rolle_mind("hr"):
            abort(403)
        ziele = mitarbeiter_liste()
        name = t("export.datei_alle")
    else:
        ziele = [ziel_user()]
        name = f"{ziele[0]['nachname']}_{ziele[0]['vorname']}"
    auswertungen = [calc.auswertung(con, z, von, bis) for z in ziele]
    firma = db.get_setting(con, "firma")
    datei = f"{t('export.datei')}_{name}_{von:%Y%m%d}-{bis:%Y%m%d}".replace(" ", "_")
    protokoll("export", f"{fmt} {name} {von}..{bis}")
    con.commit()
    if fmt == "xlsx":
        return Response(export.als_xlsx(auswertungen, firma),
                        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="{datei}.xlsx"'})
    if fmt == "pdf":
        saldi = {z["id"]: calc.saldo(con, z, bis) for z in ziele}
        return Response(export.als_pdf(auswertungen, firma, saldi), mimetype="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{datei}.pdf"'})
    return Response(export.als_csv(auswertungen), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{datei}.csv"'})


@app.route("/antraege", methods=["GET", "POST"])
@login_noetig()
def antraege():
    """Eigene Anträge: neuen Antrag stellen (fehlende Buchung oder Abwesenheit) und die bisherigen mit Status und
    Antwort sehen.

    """
    con = get_db()
    u = aktueller_user()
    if request.method == "POST":
        art = request.form.get("art")
        datum = request.form.get("datum", "")
        try:
            date.fromisoformat(datum)
            if art == "buchung":
                datetime.strptime(request.form.get("zeit", ""), "%H:%M")
                typ = request.form.get("typ")
                assert typ in ("in", "out")
                con.execute("INSERT INTO requests(user_id, art, datum, zeit, typ, begruendung) VALUES (?,?,?,?,?,?)",
                            (u["id"], art, datum, request.form["zeit"], typ, request.form.get("begruendung", "")))
            elif art == "abwesenheit":
                bis = request.form.get("datum_bis") or datum
                assert date.fromisoformat(bis) >= date.fromisoformat(datum)
                typ = request.form.get("abw_art", "urlaub")
                assert typ in db.ABWESENHEITEN
                con.execute("INSERT INTO requests(user_id, art, datum, datum_bis, typ, begruendung) VALUES (?,?,?,?,?,?)",
                            (u["id"], art, datum, bis, typ, request.form.get("begruendung", "")))
            else:
                raise ValueError
        except (ValueError, AssertionError, KeyError):
            flash(t("meld.felder"), "error")
            return redirect(url_for("antraege"))
        protokoll("antrag_gestellt", f"{art} {datum}")
        con.commit()
        flash(t("meld.antrag_gestellt"), "ok")
        return redirect(url_for("antraege"))
    liste = con.execute("SELECT r.*, b.vorname||' '||b.nachname AS bearbeiter FROM requests r "
                        "LEFT JOIN users b ON b.id=r.bearbeiter_id WHERE r.user_id=? ORDER BY r.created_at DESC",
                        (u["id"],)).fetchall()
    return render_template("antraege.html", liste=liste)


@app.post("/antraege/<int:rid>/zurueckziehen")
@login_noetig()
def antrag_zurueckziehen(rid):
    """Eigenen, noch offenen Antrag zurückziehen (löschen)."""
    con = get_db()
    con.execute("DELETE FROM requests WHERE id=? AND user_id=? AND status='offen'", (rid, aktueller_user()["id"]))
    con.commit()
    return redirect(url_for("antraege"))


# --------------------------------------------------------------------------- HR-Bereich
@app.route("/v/anwesenheit")
@login_noetig("hr")
def anwesenheit():
    """Anwesenheitsliste: wer ist gerade da, letzte Buchung, Abwesenheit heute."""
    con = get_db()
    heute = date.today().isoformat()
    liste = []
    for m in mitarbeiter_liste():
        abw = con.execute("SELECT art FROM absences WHERE user_id=? AND datum=?", (m["id"], heute)).fetchone()
        liste.append({"u": m, "da": db.ist_anwesend(con, m["id"]), "letzte": db.letzte_buchung(con, m["id"]),
                      "abw": db.abw_name(abw["art"]) if abw else ""})
    return render_template("v_anwesenheit.html", liste=liste)


@app.route("/v/mitarbeiter")
@login_noetig("hr")
def mitarbeiter():
    """Mitarbeiterliste mit Saldo (nur aktive) für HR."""
    con = get_db()
    liste = [{"u": m, "saldo": calc.saldo(con, m) if m["aktiv"] else None} for m in mitarbeiter_liste(False)]
    return render_template("v_mitarbeiter.html", liste=liste)


@app.route("/v/mitarbeiter/neu", methods=["GET", "POST"])
@app.route("/v/mitarbeiter/<int:mid>", methods=["GET", "POST"])
@login_noetig("hr")
def mitarbeiter_form(mid=None):
    """Mitarbeiter anlegen (``mid=None``) oder bearbeiten.

    HR darf nur die Rollen bis HR vergeben und keine Admins bearbeiten; niemand kann seine eigene
    Rolle ändern. Kartennummern werden über ``kartennummer.umrechnen`` vereinheitlicht (auch
    dezimal vom USB-Leser), eine zugeordnete Karte verschwindet aus den unbekannten Karten.
    Ein neues Konto braucht ein Startpasswort, das beim ersten Anmelden geändert werden muss; ein
    von HR neu gesetztes Passwort ebenso. Das Protokoll nennt die geänderten Felder.
    """
    con = get_db()
    me = aktueller_user()
    ziel = None
    if mid is not None:
        ziel = con.execute("SELECT * FROM users WHERE id=?", (mid,)).fetchone()
        if ziel is None:
            abort(404)
        if not darf_bearbeiten(ziel):
            abort(403)
    erlaubte_rollen = list(db.ROLLEN) if me["role"] == "admin" else ["mitarbeiter", "selbst", "hr"]
    if request.method == "POST":
        f = request.form
        try:
            stunden = float(f.get("soll_woche", "40").replace(",", "."))
            daten = {
                "personalnr": f.get("personalnr", "").strip(),
                "vorname": f["vorname"].strip(), "nachname": f["nachname"].strip(),
                "username": f["username"].strip().lower(),
                "role": f.get("role", "mitarbeiter"),
                "rfid_uid": kartennummer.umrechnen(f.get("rfid_uid", "")) or None,
                "aktiv": 1 if f.get("aktiv") else 0,
                "soll_woche_min": int(round(stunden * 60)),
                "arbeitstage": ",".join(sorted(f.getlist("arbeitstage"))) or "1,2,3,4,5",
                "urlaub_tage": float(f.get("urlaub_tage", "30").replace(",", ".")),
                "eintritt": date.fromisoformat(f.get("eintritt") or date.today().isoformat()).isoformat(),
                "uebertrag_min": int(round(float(f.get("uebertrag", "0").replace(",", ".")) * 60)),
                "sprache": i18n.gueltig(f.get("sprache")),
            }
            assert daten["vorname"] and daten["nachname"] and daten["username"]
        except (ValueError, KeyError, AssertionError):
            flash(t("meld.eingaben"), "error")
            return render_template("v_mitarbeiter_form.html", ziel=ziel, rollen=erlaubte_rollen, f=f)
        if daten["role"] not in erlaubte_rollen:
            abort(403)
        if ziel is not None and ziel["id"] == me["id"] and daten["role"] != me["role"]:
            flash(t("meld.eigene_rolle"), "error")
            return redirect(request.path)
        pw = f.get("passwort", "")
        try:
            if ziel is None:
                if len(pw) < 8:
                    flash(t("meld.startpasswort"), "error")
                    return render_template("v_mitarbeiter_form.html", ziel=None, rollen=erlaubte_rollen, f=f)
                daten["pw_hash"] = generate_password_hash(pw)
                cols = ",".join(daten)
                cur = con.execute(f"INSERT INTO users({cols}) VALUES ({','.join('?' * len(daten))})",
                                  list(daten.values()))
                mid = cur.lastrowid
                protokoll("mitarbeiter_angelegt", f"{mid} {daten['username']} Rolle {daten['role']}")
            else:
                sets = ",".join(f"{k}=?" for k in daten)
                con.execute(f"UPDATE users SET {sets} WHERE id=?", list(daten.values()) + [mid])
                if pw:
                    if len(pw) < 8:
                        flash(t("meld.pw_zu_kurz"), "error")
                        return redirect(request.path)
                    con.execute("UPDATE users SET pw_hash=?, pw_aendern=1 WHERE id=?", (generate_password_hash(pw), mid))
                aend = [k for k in daten if str(ziel[k]) != str(daten[k])]
                protokoll("mitarbeiter_geaendert", f"{mid}: {', '.join(aend)}{' +Passwort' if pw else ''}")
            if daten["rfid_uid"]:
                con.execute("DELETE FROM unknown_cards WHERE uid=?", (daten["rfid_uid"],))
            con.commit()
        except sqlite3.IntegrityError as e:
            con.rollback()
            msg = "username" if "username" in str(e) else "karte" if "rfid" in str(e) else "eintrag"
            flash(t("meld.vergeben_" + msg), "error")
            return render_template("v_mitarbeiter_form.html", ziel=ziel, rollen=erlaubte_rollen, f=f)
        flash(t("meld.gespeichert"), "ok")
        return redirect(url_for("mitarbeiter"))
    karten = con.execute("SELECT * FROM unknown_cards ORDER BY last_seen DESC LIMIT 10").fetchall()
    return render_template("v_mitarbeiter_form.html", ziel=ziel, rollen=erlaubte_rollen, f={},
                           karten=karten, uid_vorschlag=request.args.get("uid", ""))


@app.route("/v/tag/<int:mid>/<datum>", methods=["GET", "POST"])
@login_noetig("hr")
def tag_bearbeiten(mid, datum):
    """Einen Tag eines Mitarbeiters korrigieren (HR): Buchung hinzufügen, ändern, löschen; Abwesenheit setzen oder
    entfernen.

    Jede Korrektur braucht einen Grund. Ändern und Löschen markieren die alte Buchung als gelöscht;
    eine Änderung ist eine neue Buchung mit Quelle „korrektur“ – so bleibt nachvollziehbar, was
    ursprünglich gestempelt wurde. Eigene Tage darf nur ein Admin korrigieren (Vier-Augen-Prinzip).
    """
    con = get_db()
    ziel = con.execute("SELECT * FROM users WHERE id=?", (mid,)).fetchone()
    if ziel is None:
        abort(404)
    if not darf_bearbeiten(ziel):
        abort(403)
    if ziel["id"] == aktueller_user()["id"] and aktueller_user()["role"] != "admin":
        flash(t("meld.vier_augen"), "error")
        return redirect(url_for("zeiten", monat=datum[:7]))
    try:
        d = date.fromisoformat(datum)
    except ValueError:
        abort(400)
    if request.method == "POST":
        aktion = request.form.get("aktion")
        grund = request.form.get("grund", "").strip()
        if aktion in ("neu", "aendern", "loeschen") and not grund:
            flash(t("meld.grund_korrektur"), "error")
            return redirect(request.path)
        if aktion == "neu":
            try:
                uhr = datetime.strptime(request.form["zeit"], "%H:%M").time()
                typ = request.form["typ"]
                assert typ in ("in", "out")
            except (ValueError, KeyError, AssertionError):
                abort(400)
            ts = datetime.combine(d, uhr).strftime("%Y-%m-%d %H:%M:%S")
            con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, notiz, created_by) VALUES (?,?,?,?,?,?)",
                        (mid, ts, typ, "korrektur", grund, aktueller_user()["id"]))
            protokoll("buchung_neu", f"MA {mid}: {typ} {ts} – {grund}")
        elif aktion in ("aendern", "loeschen"):
            bid = int(request.form["bid"])
            alt = con.execute("SELECT * FROM bookings WHERE id=? AND user_id=?", (bid, mid)).fetchone()
            if alt is None:
                abort(404)
            # Original bleibt erhalten (geloescht=1), Änderung = neue Buchung -> lückenlos nachvollziehbar
            con.execute("UPDATE bookings SET geloescht=1 WHERE id=?", (bid,))
            if aktion == "aendern":
                try:
                    uhr = datetime.strptime(request.form["zeit"], "%H:%M").time()
                    typ = request.form["typ"]
                    assert typ in ("in", "out")
                except (ValueError, KeyError, AssertionError):
                    abort(400)
                ts = datetime.combine(date.fromisoformat(alt["ts"][:10]), uhr).strftime("%Y-%m-%d %H:%M:%S")
                con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, notiz, created_by, auftrag_id) "
                            "VALUES (?,?,?,?,?,?,?)", (mid, ts, typ, "korrektur", grund, aktueller_user()["id"],
                                                       alt["auftrag_id"] if typ == "in" else None))
                protokoll("buchung_geaendert", f"MA {mid}: {alt['typ']} {alt['ts']} -> {typ} {ts} – {grund}")
            else:
                protokoll("buchung_geloescht", f"MA {mid}: {alt['typ']} {alt['ts']} – {grund}")
        elif aktion == "abwesenheit":
            art = request.form.get("art")
            if art == "":
                con.execute("DELETE FROM absences WHERE user_id=? AND datum=?", (mid, d.isoformat()))
                protokoll("abwesenheit_geloescht", f"MA {mid}: {d}")
            elif art in db.ABWESENHEITEN:
                halb = 1 if request.form.get("halbtag") else 0
                con.execute("INSERT INTO absences(user_id, datum, art, halbtag, notiz, created_by) VALUES (?,?,?,?,?,?) "
                            "ON CONFLICT(user_id, datum) DO UPDATE SET art=excluded.art, halbtag=excluded.halbtag, "
                            "notiz=excluded.notiz", (mid, d.isoformat(), art, halb, grund, aktueller_user()["id"]))
                protokoll("abwesenheit", f"MA {mid}: {d} {art}{' ½' if halb else ''}")
        auftraege.aus_buchungen(con, mid, d)                     # gestempelte Auftragsblöcke neu berechnen
        auftraege.aus_buchungen(con, mid, d - timedelta(days=1))
        con.commit()
        flash(t("meld.gespeichert"), "ok")
        return redirect(request.path)
    buchungen = con.execute("SELECT b.*, u.vorname||' '||u.nachname AS von FROM bookings b "
                            "LEFT JOIN users u ON u.id=b.created_by WHERE b.user_id=? AND substr(b.ts,1,10)=? "
                            "ORDER BY b.ts, b.id", (mid, d.isoformat())).fetchall()
    abw = con.execute("SELECT * FROM absences WHERE user_id=? AND datum=?", (mid, d.isoformat())).fetchone()
    tag = calc.auswertung(con, ziel, d, d)["tage"][0]
    return render_template("v_tag.html", ziel=ziel, d=d, buchungen=buchungen, abw=abw, tag=tag,
                           vor=(d - timedelta(days=1)).isoformat(), nach=(d + timedelta(days=1)).isoformat())


@app.route("/tag/<datum>", methods=["GET", "POST"])
@login_noetig()
def tag_seite(datum):
    """Ein Tag aus Sicht des Mitarbeiters: Montageeinsatz markieren und Stunden Aufträgen zuordnen.

    Mitarbeiter bearbeiten ihre eigenen Tage, HR die Tage der Mitarbeiter, die sie bearbeiten darf
    (``?user=<id>``). Montageeinsatz am eigenen Tag nur, wenn die Einstellung ``montage_mitarbeiter`` an
    ist (Admins immer). Die Stundenzuordnung ändert weder Buchungen noch Saldo; mehr zuzuordnen als
    gearbeitet wurde ist möglich, wird aber als Hinweis angezeigt.
    """
    con = get_db()
    z = ziel_user()
    try:
        d = date.fromisoformat(datum)
    except ValueError:
        abort(400)
    me = aktueller_user()
    eigen = z["id"] == me["id"]
    darf = eigen or darf_bearbeiten(z)
    darf_montage = darf and (not eigen or me["role"] == "admin"
                             or db.get_setting(con, "montage_mitarbeiter") == "1")
    mit_auftraegen = db.get_setting(con, "auftraege_aktiv") == "1"
    if request.method == "POST":
        if not darf:
            abort(403)
        aktion = request.form.get("aktion")
        if aktion == "montage":
            if not darf_montage:
                abort(403)
            an = bool(request.form.get("montage"))
            auftraege.montage_setzen(con, z["id"], d, an, me["id"])
            protokoll("montage", f"MA {z['id']}: {d} {'an' if an else 'aus'}")
        elif aktion == "zuordnen" and mit_auftraegen:
            minuten = auftraege.minuten_lesen(request.form.get("dauer"))
            try:
                if minuten is None:
                    raise ValueError("minuten")
                zid = auftraege.zuordnen(con, z["id"], d, int(request.form.get("auftrag", 0) or 0), minuten,
                                         request.form.get("notiz"), me["id"])
            except ValueError as e:
                flash(t("auftrag.fehler_" + str(e)), "error")
                return redirect(request.full_path)
            protokoll("auftrag_zeit", f"MA {z['id']}: {d} {calc.fmt_min(minuten)} -> Zuordnung {zid}")
        elif aktion == "entfernen":
            alt = con.execute("SELECT * FROM auftrag_zeiten WHERE id=? AND user_id=? AND buchung_id IS NULL",
                              (int(request.form.get("zid", 0) or 0), z["id"])).fetchone()
            if alt is None:
                abort(404)
            con.execute("DELETE FROM auftrag_zeiten WHERE id=?", (alt["id"],))
            protokoll("auftrag_zeit_entfernt", f"MA {z['id']}: {d} {calc.fmt_min(alt['minuten'])} "
                                               f"Auftrag {alt['auftrag_id']}")
        else:
            abort(400)
        con.commit()
        flash(t("meld.gespeichert"), "ok")
        return redirect(request.full_path)
    tag = calc.auswertung(con, z, d, d)["tage"][0]
    return render_template("tag.html", ziel=z, d=d, tag=tag, darf=darf, darf_montage=darf_montage,
                           mit_auftraegen=mit_auftraegen,
                           zuordnungen=auftraege.tag_zuordnungen(con, z["id"], d),
                           liste=auftraege.auftraege(con, nur_aktiv=True),
                           vor=(d - timedelta(days=1)).isoformat(), nach=(d + timedelta(days=1)).isoformat())


@app.route("/v/auftraege", methods=["GET", "POST"])
@login_noetig("hr")
def auftraege_seite():
    """Aufträge verwalten (HR): anlegen, Bezeichnung/Kunde ändern, abschließen/öffnen, CSV-Import."""
    con = get_db()
    if request.method == "POST":
        aktion = request.form.get("aktion")
        if aktion == "neu":
            try:
                auftraege.anlegen(con, request.form.get("nummer"), request.form.get("bezeichnung"),
                                  request.form.get("kunde"))
            except ValueError as e:
                flash(t("auftrag.fehler_" + str(e)), "error")
                return redirect(url_for("auftraege_seite"))
            protokoll("auftrag_neu", request.form.get("nummer", ""))
        elif aktion in ("speichern", "abschliessen", "oeffnen"):
            aid = int(request.form.get("id", 0) or 0)
            a = con.execute("SELECT * FROM auftraege WHERE id=?", (aid,)).fetchone()
            if a is None:
                abort(404)
            if aktion == "speichern":
                con.execute("UPDATE auftraege SET bezeichnung=?, kunde=? WHERE id=?",
                            (request.form.get("bezeichnung", "").strip(), request.form.get("kunde", "").strip(), aid))
            else:
                con.execute("UPDATE auftraege SET aktiv=? WHERE id=?", (1 if aktion == "oeffnen" else 0, aid))
            protokoll("auftrag_" + aktion, a["nummer"])
        elif aktion == "import":
            datei = request.files.get("datei")
            if not datei or not datei.filename:
                abort(400)
            erg = auftraege.csv_import(con, datei.read(2_000_000))
            protokoll("auftrag_import", f"{datei.filename}: {erg}")
            con.commit()
            flash(t("auftrag.import_ergebnis", neu=erg["neu"], geaendert=erg["geaendert"],
                    gleich=erg["unveraendert"]), "ok")
            if erg["fehler"]:
                flash(t("auftrag.import_fehler", zeilen=", ".join(map(str, erg["fehler"][:20]))), "error")
            return redirect(url_for("auftraege_seite"))
        else:
            abort(400)
        con.commit()
        flash(t("meld.gespeichert"), "ok")
        return redirect(url_for("auftraege_seite"))
    return render_template("v_auftraege.html", liste=auftraege.auftraege(con))


@app.route("/v/auftraege/auswertung")
@login_noetig("hr")
def auftraege_auswertung():
    """Zugeordnete Stunden je Auftrag und Mitarbeiter im Zeitraum (Standard: aktueller Monat); Export CSV/Excel."""
    con = get_db()
    heute = date.today()
    try:
        von = date.fromisoformat(request.args.get("von") or heute.replace(day=1).isoformat())
        bis = date.fromisoformat(request.args.get("bis") or heute.isoformat())
        aid = int(request.args.get("auftrag") or 0) or None
        uid = int(request.args.get("user") or 0) or None
    except ValueError:
        abort(400)
    if bis < von or (bis - von).days > 1100:
        abort(400)
    aw = auftraege.auswertung(con, von, bis, aid, uid)
    fmt = request.args.get("format")
    if fmt in ("csv", "xlsx"):
        protokoll("export_auftraege", f"{von}–{bis} {fmt}")
        con.commit()
        daten = export.auftraege_csv(aw) if fmt == "csv" else export.auftraege_xlsx(aw, von, bis)
        name = f"tapgrid_auftraege_{von}_{bis}.{fmt}"
        mime = "text/csv" if fmt == "csv" else \
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        return Response(daten, mimetype=mime, headers={"Content-Disposition": f'attachment; filename="{name}"'})
    return render_template("v_auftraege_auswertung.html", aw=aw, von=von, bis=bis, aid=aid, uid=uid,
                           auftragsliste=auftraege.auftraege(con), ma=mitarbeiter_liste(False))


@app.post("/v/abwesenheit")
@login_noetig("hr")
def abwesenheit_zeitraum():
    """Abwesenheit für einen Zeitraum (höchstens ein Jahr) eintragen; nur Soll-Arbeitstage ohne Feiertage erhalten
    einen Eintrag.

    """
    con = get_db()
    ziel = ziel_user("user")
    if not darf_bearbeiten(ziel):
        abort(403)
    try:
        von = date.fromisoformat(request.form["von"])
        bis = date.fromisoformat(request.form.get("bis") or request.form["von"])
        art = request.form["art"]
        assert art in db.ABWESENHEITEN and bis >= von and (bis - von).days < 370
    except (ValueError, KeyError, AssertionError):
        abort(400)
    tage = _abwesenheit_eintragen(con, ziel, von, bis, art, request.form.get("notiz", ""))
    con.commit()
    flash(t("meld.abw_eingetragen", art=db.abw_name(art), n=tage), "ok")
    return redirect(url_for("zeiten", user=ziel["id"], monat=von.strftime("%Y-%m")))


def _abwesenheit_eintragen(con, ziel, von, bis, art, notiz, halbtag=0):
    """Abwesenheit für alle Soll-Arbeitstage im Zeitraum eintragen bzw. überschreiben und protokollieren; gibt die
    Zahl der Tage zurück.

    """
    tage = calc.arbeitstage_zwischen(con, ziel, von, bis)
    for d in tage:
        con.execute("INSERT INTO absences(user_id, datum, art, halbtag, notiz, created_by) VALUES (?,?,?,?,?,?) "
                    "ON CONFLICT(user_id, datum) DO UPDATE SET art=excluded.art, halbtag=excluded.halbtag",
                    (ziel["id"], d.isoformat(), art, halbtag, notiz, aktueller_user()["id"]))
    protokoll("abwesenheit_zeitraum", f"MA {ziel['id']}: {art} {von}..{bis} ({len(tage)} Tage)")
    return len(tage)


@app.route("/v/antraege", methods=["GET", "POST"])
@login_noetig("hr")
def antraege_bearbeiten():
    """Offene Anträge genehmigen oder ablehnen (HR), dazu die letzten 50 erledigten.

    Genehmigt: eine Buchung mit Quelle „antrag“ bzw. Abwesenheiten werden eingetragen. Eigene Anträge
    und Anträge von Admins (für HR) können nicht selbst entschieden werden.
    """
    con = get_db()
    if request.method == "POST":
        r = con.execute("SELECT * FROM requests WHERE id=? AND status='offen'", (int(request.form["rid"]),)).fetchone()
        if r is None:
            abort(404)
        ziel = con.execute("SELECT * FROM users WHERE id=?", (r["user_id"],)).fetchone()
        if not darf_bearbeiten(ziel) or ziel["id"] == aktueller_user()["id"]:
            flash(t("meld.antrag_eigen"), "error")
            return redirect(url_for("antraege_bearbeiten"))
        entscheidung = "genehmigt" if request.form.get("aktion") == "genehmigen" else "abgelehnt"
        if entscheidung == "genehmigt":
            if r["art"] == "buchung":
                ts = f"{r['datum']} {r['zeit']}:00"
                con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, notiz, created_by) VALUES (?,?,?,?,?,?)",
                            (r["user_id"], ts, r["typ"], "antrag", t("notiz.antrag", nr=r["id"]) + f": {r['begruendung']}",
                             aktueller_user()["id"]))
            else:
                _abwesenheit_eintragen(con, ziel, date.fromisoformat(r["datum"]),
                                       date.fromisoformat(r["datum_bis"] or r["datum"]), r["typ"], t("notiz.antrag", nr=r["id"]))
        con.execute("UPDATE requests SET status=?, bearbeiter_id=?, bearbeitet_am=?, antwort=? WHERE id=?",
                    (entscheidung, aktueller_user()["id"], db.now_str(), request.form.get("antwort", ""), r["id"]))
        protokoll("antrag_" + entscheidung, f"#{r['id']} MA {r['user_id']}")
        con.commit()
        flash(t("meld.antrag_" + entscheidung), "ok")
        return redirect(url_for("antraege_bearbeiten"))
    offen = con.execute("SELECT r.*, u.vorname||' '||u.nachname AS name FROM requests r JOIN users u ON u.id=r.user_id "
                        "WHERE status='offen' ORDER BY r.created_at").fetchall()
    erledigt = con.execute("SELECT r.*, u.vorname||' '||u.nachname AS name, b.vorname||' '||b.nachname AS bearbeiter "
                           "FROM requests r JOIN users u ON u.id=r.user_id LEFT JOIN users b ON b.id=r.bearbeiter_id "
                           "WHERE status!='offen' ORDER BY r.bearbeitet_am DESC LIMIT 50").fetchall()
    return render_template("v_antraege.html", offen=offen, erledigt=erledigt)


@app.route("/v/karten", methods=["GET", "POST"])
@login_noetig("hr")
def karten():
    """Kartenübersicht: unbekannte (zuletzt gelesene) Karten, zugeordnete Karten und Mitarbeiter ohne Karte. POST
    entfernt eine unbekannte Karte aus der Liste.

    """
    con = get_db()
    if request.method == "POST":
        con.execute("DELETE FROM unknown_cards WHERE uid=?", (request.form.get("uid"),))
        con.commit()
        return redirect(url_for("karten"))
    unbekannt = con.execute("SELECT * FROM unknown_cards ORDER BY last_seen DESC").fetchall()
    zugeordnet = con.execute("SELECT * FROM users WHERE rfid_uid IS NOT NULL ORDER BY nachname").fetchall()
    return render_template("v_karten.html", unbekannt=unbekannt, zugeordnet=zugeordnet,
                           ohne=con.execute("SELECT * FROM users WHERE rfid_uid IS NULL AND aktiv=1 "
                                            "ORDER BY nachname").fetchall())


@app.post("/v/karten/zuordnen")
@login_noetig("hr")
def karte_zuordnen():
    """Unbekannte Karte einem Mitarbeiter zuordnen; ist sie schon vergeben, kommt eine Fehlermeldung."""
    con = get_db()
    ziel = ziel_user("user")
    if not darf_bearbeiten(ziel):
        abort(403)
    uid = kartennummer.umrechnen(request.form.get("uid", ""))     # auch dezimal vom USB-Leser
    try:
        con.execute("UPDATE users SET rfid_uid=? WHERE id=?", (uid, ziel["id"]))
        con.execute("DELETE FROM unknown_cards WHERE uid=?", (uid,))
        protokoll("karte_zugeordnet", f"{uid} -> MA {ziel['id']}")
        con.commit()
        flash(t("meld.karte_vergeben", uid=uid, name=f"{ziel['vorname']} {ziel['nachname']}"), "ok")
    except sqlite3.IntegrityError:
        flash(t("meld.vergeben_karte"), "error")
    return redirect(url_for("karten"))


@app.route("/v/feiertage", methods=["GET", "POST"])
@login_noetig("hr")
def feiertage_seite():
    """Feiertage eines Jahres anzeigen (gesetzlich + manuell) und manuelle Einträge anlegen oder löschen, auch als
    halber Tag.

    """
    con = get_db()
    jahr = int(request.args.get("jahr", date.today().year))
    if request.method == "POST":
        if request.form.get("aktion") == "loeschen":
            con.execute("DELETE FROM holidays WHERE datum=?", (request.form["datum"],))
            protokoll("feiertag_geloescht", request.form["datum"])
        else:
            d = date.fromisoformat(request.form["datum"])
            con.execute("INSERT OR REPLACE INTO holidays(datum, name, halbtag) VALUES (?,?,?)",
                        (d.isoformat(), request.form.get("name") or t("nav.feiertage"), 1 if request.form.get("halbtag") else 0))
            protokoll("feiertag", f"{d} {request.form.get('name')}")
        con.commit()
        return redirect(url_for("feiertage_seite", jahr=jahr))
    alle = calc.feiertage(con, date(jahr, 1, 1), date(jahr, 12, 31))
    manuell = {r["datum"] for r in con.execute("SELECT datum FROM holidays")}
    land = db.get_setting(con, "bundesland")
    return render_template("v_feiertage.html", jahr=jahr, liste=sorted(alle.items()), manuell=manuell,
                           land=calc.land_name(land))


# --------------------------------------------------------------------------- Admin-Bereich
@app.route("/a/einstellungen", methods=["GET", "POST"])
@login_noetig("admin")
def einstellungen():
    """Einstellungen (Admin): Firma, Bundesland, Standardsprache, Pausenabzug, offene Buchungen, Begrüßung, Sperrzeit,
    Mobil stempeln und dessen Prüfgrenzen.

    Zahlen werden geprüft (ungültig → Vorgabe); dazu der Zustand der Spiegelung.
    """
    con = get_db()
    felder = ["firma", "bundesland", "sprache", "pausenabzug", "offen_max_stunden", "begruessung", "sperrzeit_sekunden",
              "mobil_aktiv", "mobil_max_tage", "mobil_max_stunden", "auftraege_aktiv", "montage_mitarbeiter",
              "stundenformat", "einzelplatz"]
    if request.method == "POST":
        for k in felder:
            v = request.form.get(k, "")
            if k in ("pausenabzug", "mobil_aktiv", "auftraege_aktiv", "montage_mitarbeiter", "einzelplatz"):
                v = "1" if v else "0"
            elif k in ("offen_max_stunden", "sperrzeit_sekunden", "mobil_max_tage", "mobil_max_stunden"):
                try:
                    v = str(max(0, int(float(v.replace(",", ".")))))
                except ValueError:
                    v = db.DEFAULT_SETTINGS[k]
            elif k == "sprache":
                v = i18n.gueltig(v) or i18n.QUELLE
            elif k == "stundenformat":
                v = "hhmm" if v == "hhmm" else "dezimal"
            db.set_setting(con, k, v)
        protokoll("einstellungen", ", ".join(f"{k}={request.form.get(k, '')}" for k in felder))
        con.commit()
        flash(t("meld.einstellungen"), "ok")
        return redirect(url_for("einstellungen"))
    werte = {k: db.get_setting(con, k) for k in felder}
    from zeit import spiegel
    return render_template("a_einstellungen.html", w=werte, laender=calc.bundeslaender(),
                           spiegel=spiegel.status_text(con), spiegel_aktiv=config.ja(cfg["spiegel"].get("aktiv", "nein")),
                           spiegel_typ=cfg["spiegel"].get("typ"))


@app.route("/a/protokoll")
@login_noetig("admin")
def protokoll_seite():
    """Änderungsprotokoll: die letzten 500 Einträge."""
    liste = get_db().execute("SELECT a.*, u.username FROM audit a LEFT JOIN users u ON u.id=a.user_id "
                             "ORDER BY a.id DESC LIMIT 500").fetchall()
    return render_template("a_protokoll.html", liste=liste)


@app.route("/a/backup")
@login_noetig("admin")
def backup():
    """Datensicherung herunterladen: konsistente Kopie der Datenbank über die SQLite-Backup-API.

    Die Kopie ist auch dann vollständig, wenn währenddessen ein Terminal bucht.
    """
    tmp = Path(tempfile.mkdtemp()) / f"tapgrid_{datetime.now():%Y%m%d_%H%M}.db"
    ziel = sqlite3.connect(tmp)
    get_db().backup(ziel)   # konsistente Kopie auch während das Terminal schreibt
    ziel.close()
    protokoll("backup")
    get_db().commit()
    return send_file(tmp, as_attachment=True, download_name=tmp.name)


@app.post("/a/mitarbeiter/<int:mid>/loeschen")
@login_noetig("admin")
def mitarbeiter_loeschen(mid):
    """„Löschen“ eines Mitarbeiters (Admin): deaktivieren und Karte freigeben, aber nichts löschen.

    Zeitnachweise müssen aufbewahrt werden; die Buchungen bleiben deshalb erhalten. Sich selbst kann
    man nicht deaktivieren.
    """
    con = get_db()
    if mid == aktueller_user()["id"]:
        abort(400)
    con.execute("UPDATE users SET aktiv=0, rfid_uid=NULL WHERE id=?", (mid,))
    protokoll("mitarbeiter_deaktiviert", str(mid))
    con.commit()
    flash(t("meld.deaktiviert"), "ok")
    return redirect(url_for("mitarbeiter"))


# --------------------------------------------------------------------------- Selbsterfassung
@app.route("/erfassen", methods=["GET", "POST"])
@login_noetig("selbst")
def erfassen():
    """Eigene Buchungen direkt eingeben (Rolle „selbst“ und höher).

    „Jetzt kommen/gehen“ bucht mit Serverzeit, „neu“ einen Zeitpunkt am gewählten Tag (nicht in der
    Zukunft). Alle diese Buchungen bleiben ``validiert = 0``, bis HR sie bestätigt; solange darf der
    Mitarbeiter sie selbst ändern oder löschen (sie wurden nie anerkannt, deshalb wird hier wirklich
    gelöscht).
    """
    con = get_db()
    u = aktueller_user()
    try:
        d = date.fromisoformat(request.values.get("datum") or date.today().isoformat())
    except ValueError:
        abort(400)
    if d > date.today():
        flash(t("meld.zukunft"), "error")
        return redirect(url_for("erfassen"))
    if request.method == "POST":
        aktion = request.form.get("aktion")
        notiz = request.form.get("notiz", "").strip()
        if aktion in ("jetzt_in", "jetzt_out"):
            typ = "in" if aktion == "jetzt_in" else "out"
            ts = db.now_str()
            con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, notiz, validiert, created_by) "
                        "VALUES (?,?,?,?,?,0,?)", (u["id"], ts, typ, "selbst", notiz or "web", u["id"]))
            protokoll("selbst_buchung", f"{typ} {ts}")
            d = date.today()
        elif aktion == "neu":
            try:
                uhr = datetime.strptime(request.form["zeit"], "%H:%M").time()
                typ = request.form["typ"]
                assert typ in ("in", "out")
            except (ValueError, KeyError, AssertionError):
                abort(400)
            ts = datetime.combine(d, uhr)
            if ts > datetime.now() + timedelta(minutes=5):
                flash(t("meld.zukunft"), "error")
                return redirect(url_for("erfassen", datum=d.isoformat()))
            con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, notiz, validiert, created_by) "
                        "VALUES (?,?,?,?,?,0,?)", (u["id"], ts.strftime("%Y-%m-%d %H:%M:%S"), typ, "selbst", notiz, u["id"]))
            protokoll("selbst_buchung", f"{typ} {ts:%Y-%m-%d %H:%M} {notiz}")
        elif aktion in ("aendern", "loeschen"):
            b = con.execute("SELECT * FROM bookings WHERE id=? AND user_id=? AND quelle='selbst' AND validiert=0 "
                            "AND geloescht=0", (int(request.form["bid"]), u["id"])).fetchone()
            if b is None:
                flash(t("meld.nur_unvalidiert"), "error")
                return redirect(url_for("erfassen", datum=d.isoformat()))
            if aktion == "loeschen":
                con.execute("DELETE FROM bookings WHERE id=?", (b["id"],))   # nie validiert -> darf weg
                protokoll("selbst_buchung_geloescht", f"{b['typ']} {b['ts']}")
            else:
                try:
                    uhr = datetime.strptime(request.form["zeit"], "%H:%M").time()
                    typ = request.form["typ"]
                    assert typ in ("in", "out")
                except (ValueError, KeyError, AssertionError):
                    abort(400)
                ts = datetime.combine(date.fromisoformat(b["ts"][:10]), uhr).strftime("%Y-%m-%d %H:%M:%S")
                con.execute("UPDATE bookings SET ts=?, typ=?, notiz=? WHERE id=?", (ts, typ, notiz, b["id"]))
                protokoll("selbst_buchung_geaendert", f"{b['typ']} {b['ts']} -> {typ} {ts}")
        con.commit()
        flash(t("meld.gespeichert_validierung"), "ok")
        return redirect(url_for("erfassen", datum=d.isoformat()))
    buchungen = con.execute("SELECT b.*, v.vorname||' '||v.nachname AS validierer FROM bookings b "
                            "LEFT JOIN users v ON v.id=b.validiert_von WHERE b.user_id=? AND substr(b.ts,1,10)=? "
                            "AND b.geloescht=0 ORDER BY b.ts", (u["id"], d.isoformat())).fetchall()
    tag = calc.auswertung(con, u, d, d)["tage"][0]
    offen = con.execute("SELECT * FROM bookings WHERE user_id=? AND validiert=0 AND geloescht=0 ORDER BY ts DESC",
                        (u["id"],)).fetchall()
    return render_template("erfassen.html", d=d, buchungen=buchungen, tag=tag, offen=offen,
                           anwesend=db.ist_anwesend(con, u["id"]),
                           vor=(d - timedelta(days=1)).isoformat(),
                           nach=min(d + timedelta(days=1), date.today()).isoformat())


@app.route("/v/validierung", methods=["GET", "POST"])
@login_noetig("hr")
def validierung():
    """Selbst erfasste und auffällige mobile Buchungen prüfen und validieren oder ablehnen (HR).

    Die offenen Buchungen werden je Mitarbeiter und Tag gruppiert und zusammen mit allen Buchungen
    und der Auswertung dieses Tages gezeigt. Eigene Buchungen und die von Admins (für HR) sind
    gesperrt. Ablehnen braucht einen Grund und markiert die Buchung als gelöscht.
    """
    con = get_db()
    me = aktueller_user()
    if request.method == "POST":
        ids = [int(x) for x in request.form.getlist("bid")]
        aktion = request.form.get("aktion")
        grund = request.form.get("grund", "").strip()
        if aktion == "ablehnen" and not grund:
            flash(t("meld.grund_ablehnung"), "error")
            return redirect(url_for("validierung"))
        n = 0
        for bid in ids:
            b = con.execute("SELECT b.*, u.role FROM bookings b JOIN users u ON u.id=b.user_id "
                            "WHERE b.id=? AND b.validiert=0 AND b.geloescht=0", (bid,)).fetchone()
            if b is None or (b["user_id"] == me["id"] and not einzelplatz()) or \
                    (b["role"] == "admin" and me["role"] != "admin"):
                continue
            if aktion == "validieren":
                con.execute("UPDATE bookings SET validiert=1, validiert_von=?, validiert_am=? WHERE id=?",
                            (me["id"], db.now_str(), bid))
                protokoll("buchung_validiert", f"MA {b['user_id']}: {b['typ']} {b['ts']}")
            else:
                con.execute("UPDATE bookings SET geloescht=1, validiert=1, validiert_von=?, validiert_am=?, "
                            "notiz=COALESCE(notiz,'')||?||? WHERE id=?",
                            (me["id"], db.now_str(), " | " + t("notiz.abgelehnt") + ": ", grund, bid))
                protokoll("buchung_abgelehnt", f"MA {b['user_id']}: {b['typ']} {b['ts']} – {grund}")
                auftraege.aus_buchungen(con, b["user_id"], date.fromisoformat(b["ts"][:10]))
            n += 1
        con.commit()
        flash(t("meld.validiert" if aktion == "validieren" else "meld.abgelehnt", n=n), "ok")
        return redirect(url_for("validierung"))
    rows = con.execute("SELECT b.*, u.vorname, u.nachname, u.role FROM bookings b JOIN users u ON u.id=b.user_id "
                       "WHERE b.validiert=0 AND b.geloescht=0 ORDER BY u.nachname, b.ts").fetchall()
    gruppen = {}
    for b in rows:
        gruppen.setdefault((b["user_id"], b["ts"][:10]), []).append(b)
    liste = []
    for (uid, tag), bs in gruppen.items():
        ziel = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        tg = calc.auswertung(con, ziel, date.fromisoformat(tag), date.fromisoformat(tag))["tage"][0]
        alle = con.execute("SELECT * FROM bookings WHERE user_id=? AND substr(ts,1,10)=? AND geloescht=0 ORDER BY ts",
                           (uid, tag)).fetchall()
        liste.append({"ziel": ziel, "tag": tg, "offen": bs, "alle": alle,
                      "eigen": (uid == me["id"] and not einzelplatz())
                      or (ziel["role"] == "admin" and me["role"] != "admin")})
    return render_template("v_validierung.html", liste=liste)


# --------------------------------------------------------------------------- Mobil stempeln (HR)
@app.route("/v/mobil", methods=["GET", "POST"])
@login_noetig("hr")
def mobil_verwaltung():
    """Handys verwalten (HR): Kopplungscode erzeugen, Geräte sperren/freigeben und übernommene mobile Buchungen
    stichprobenartig ansehen.

    Die Liste zeigt standardmäßig nur noch nicht angesehene mobile Buchungen (``stichprobe = 0``),
    mit ``alle=1`` alle. Ortszeit und Serverzeit stehen nebeneinander.
    """
    con = get_db()
    me = aktueller_user()
    code = None
    if request.method == "POST":
        aktion = request.form.get("aktion")
        if aktion == "koppeln":
            ziel = con.execute("SELECT * FROM users WHERE id=? AND aktiv=1", (int(request.form["user"]),)).fetchone()
            name = request.form.get("name", "").strip() or t("mobil.handy")
            if ziel is None or not darf_bearbeiten(ziel):
                abort(403)
            code = (mobil.code_erzeugen(con, ziel["id"], name), ziel, name)
            protokoll("mobil_code", f"MA {ziel['id']}: {name}")
        elif aktion in ("sperren", "freigeben"):
            con.execute("UPDATE mobile_geraete SET aktiv=? WHERE id=?",
                        (1 if aktion == "freigeben" else 0, int(request.form["gid"])))
            protokoll("mobil_" + aktion, request.form["gid"])
        elif aktion == "import":
            erg = _mobil_datei_import(con, request.files.get("datei"))
            if erg is None:
                flash(t("mobil.import_ungueltig"), "error")
            else:
                flash(t("mobil.import_ergebnis", neu=erg["neu"], pruefen=erg["pruefen"], bis=erg["bis_seq"]),
                      "ok" if not erg["pruefen"] else "warn")
        elif aktion == "angesehen":
            ids = [int(x) for x in request.form.getlist("bid")]
            for bid in ids:
                con.execute("UPDATE bookings SET stichprobe=1 WHERE id=? AND quelle='mobil' AND user_id!=?",
                            (bid, me["id"]))
            protokoll("mobil_angesehen", f"{len(ids)} Buchungen")
            flash(t("mobil.meld_angesehen", n=len(ids)), "ok")
        con.commit()
        if aktion != "koppeln":
            return redirect(url_for("mobil_verwaltung", alle=request.args.get("alle")))
    geraete = con.execute("SELECT g.*, u.vorname, u.nachname FROM mobile_geraete g JOIN users u ON u.id=g.user_id "
                          "ORDER BY u.nachname, g.name").fetchall()
    alle = request.args.get("alle") == "1"
    buchungen = con.execute(
        "SELECT b.*, u.vorname, u.nachname FROM bookings b JOIN users u ON u.id=b.user_id "
        "WHERE b.quelle='mobil' AND b.geloescht=0" + ("" if alle else " AND COALESCE(b.stichprobe,0)=0") +
        " ORDER BY b.ts_utc DESC LIMIT 300").fetchall()
    return render_template("v_mobil.html", geraete=geraete, buchungen=buchungen, code=code, alle=alle,
                           adressen=_server_adressen(),
                           mitarbeiter=mitarbeiter_liste(), aktiv=db.get_setting(con, "mobil_aktiv") == "1",
                           server=request.host_url.rstrip("/"), ortszeit=mobil.ortszeit_text,
                           serverzeit=lambda b: datetime.fromisoformat(b["ts_utc"]).astimezone().strftime("%H:%M")
                           if b["ts_utc"] else "")


def _mobil_datei_import(con, datei):
    """Vom Handy exportierte Datei übernehmen (Übertragung ohne gemeinsames Netz, z. B. per USB oder Cloud).

    Format: JSON ``{"format": "tapgrid-mobil-1", "geraet", "ms", "mac", "eintraege"}``; ``mac`` signiert
    Gerät und Exportzeit mit dem Geräteschlüssel (``seq = "export"``), jeder Eintrag trägt seine eigene
    Signatur wie bei der Übertragung per WLAN. Schon übernommene Einträge (gleiche oder kleinere Nummer)
    werden übersprungen – dieselbe Datei kann also gefahrlos zweimal importiert werden.
    Gibt das Ergebnis von :func:`zeit.mobil.uebertragen` zurück oder ``None`` bei ungültiger Datei.
    """
    if not datei or not datei.filename:
        return None
    try:
        d = json.loads(datei.read(5_000_000).decode("utf-8-sig"))
        gid, ms = int(d["geraet"]), int(d["ms"])
        assert d.get("format") == "tapgrid-mobil-1" and isinstance(d.get("eintraege"), list)
    except (ValueError, KeyError, TypeError, AssertionError, UnicodeDecodeError):
        return None
    g_ = con.execute("SELECT * FROM mobile_geraete WHERE id=?", (gid,)).fetchone()
    if g_ is None or not g_["schluessel"] or not g_["aktiv"]:
        return None
    erwartet = mobil.signatur(g_["schluessel"], {"seq": "export", "typ": gid, "ms": ms})
    if not secrets.compare_digest(erwartet, str(d.get("mac", ""))):
        return None
    erg = mobil.uebertragen(con, g_, d["eintraege"][:5000], ms, datei=True)
    protokoll("mobil_import", f"Gerät {gid}: {erg['neu']} Buchungen, bis Nr. {erg['bis_seq']}")
    return erg


# --------------------------------------------------------------------------- Mobil stempeln (Handy-Seite)
@app.get("/mobil/")
def mobil_seite():
    """Handy-Web-App; alle Texte mit dem Präfix ``mobil.`` gehen in der Sprache der Anfrage an das JavaScript."""
    texte = {k[len("mobil."):]: t(k) for k in i18n.schluessel("mobil.")}
    texte["_stundenformat"] = calc.STUNDEN["format"]          # Heute/Saldo wie in der Weboberfläche
    texte["_dezimalzeichen"] = i18n.dezimal(0.5)[1]
    return render_template("mobil.html", texte=texte, firma=db.get_setting(get_db(), "firma"))


@app.get("/ca.crt")
def ca_zertifikat():
    """Stammzertifikat (öffentlich) zum Installieren auf Handys und PCs.

    Auch über HTTPS erreichbar, falls Port 80 belegt ist; unter nginx liefert Port 80 die Datei direkt aus.
    """
    for pfad in (Path(cfg["server"]["tls_ordner"]) / "ca.crt", Path("/etc/tapgrid/tls/ca.crt"),
                 Path(cfg["client"]["ca_datei"])):
        if pfad.is_file():
            return send_file(pfad, mimetype="application/x-x509-ca-cert", as_attachment=True,
                             download_name="tapgrid-ca.crt", max_age=0)
    abort(404)


@app.get("/mobil/sw.js")
def mobil_sw():
    """Service Worker der Handy-App (offline-fähig); darf den Bereich ``/mobil/`` steuern und wird nicht
    zwischengespeichert, damit Updates sofort ankommen.

    """
    resp = send_file(Path(app.static_folder) / "mobil_sw.js", mimetype="text/javascript", max_age=0)
    resp.headers["Service-Worker-Allowed"] = "/mobil/"
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.get("/mobil/manifest.webmanifest")
def mobil_manifest():
    """Web-App-Manifest: Name, Symbol und Vollbild-Anzeige für „Zum Startbildschirm hinzufügen“."""
    return {"name": "tapGrid " + t("mobil.titel"), "short_name": "tapGrid", "start_url": "/mobil/",
            "scope": "/mobil/", "display": "standalone", "background_color": "#ffffff", "theme_color": "#1f2933",
            "icons": [{"src": url_for("static", filename="tapgrid_mark.svg"), "sizes": "any",
                       "type": "image/svg+xml"}]}, 200, {"Content-Type": "application/manifest+json"}


def _mobil_freigegeben():
    """Bricht mit 403 ab, wenn „Mobil stempeln“ in den Einstellungen ausgeschaltet ist."""
    if db.get_setting(get_db(), "mobil_aktiv") != "1":
        abort(Response('{"fehler":"aus"}', 403, mimetype="application/json"))


@app.get("/api/mobil/ping")
def api_mobil_ping():
    """Erreichbarkeitsprüfung der Handy-App: Antwortet nur im Firmen-WLAN; liefert Serverzeit (ms) und ob Mobil
    stempeln an ist.

    """
    return {"ok": True, "ms": mobil.server_ms(), "aktiv": db.get_setting(get_db(), "mobil_aktiv") == "1"}


@app.post("/api/mobil/koppeln")
def api_mobil_koppeln():
    """Handy mit einem Kopplungscode koppeln; Antwort enthält Geräte-ID und Schlüssel (genau einmal).

    Ein falscher Code wird mit 1 s Verzögerung beantwortet, um Raten zu bremsen (8 Zeichen aus 32 =
    2^40 Möglichkeiten, Code nur 24 h gültig).
    """
    _mobil_freigegeben()
    con = get_db()
    d = request.get_json(silent=True) or {}
    try:
        handy_ms = int(d.get("ms", 0))
    except (TypeError, ValueError):
        handy_ms = 0
    g_, ergebnis = mobil.koppeln(con, str(d.get("code", "")), handy_ms, request.headers.get("User-Agent", ""))
    if g_ is None:
        time.sleep(1)                      # Raten bremsen
        return {"fehler": ergebnis}, 400
    u = con.execute("SELECT * FROM users WHERE id=?", (g_["user_id"],)).fetchone()
    db.audit(con, None, "mobil_gekoppelt", f"Gerät {g_['id']} ({g_['name']}) – MA {u['id']}")
    con.commit()
    return {"geraet": g_["id"], "schluessel": ergebnis, "name": f"{u['vorname']} {u['nachname']}",
            "handy": g_["name"], "seq": 0, "hash": ""}


@app.post("/api/mobil/sync")
def api_mobil_sync():
    """Gepufferte Buchungen eines Handys übernehmen.

    Die Anfrage selbst ist mit dem Geräteschlüssel signiert (``seq = "sync"``, Geräte-ID, Handyzeit);
    ohne gültige Signatur antwortet der Server wie bei einem unbekannten Gerät. Gesperrte Geräte
    erhalten 403. Die Antwort enthält neben dem Übertragungsergebnis Serverzeit, heutige Zeit,
    Saldo und die letzte Buchung – die App zeigt damit an, ob als Nächstes Kommen oder Gehen dran ist.
    """
    _mobil_freigegeben()
    con = get_db()
    d = request.get_json(silent=True) or {}
    try:
        gid, handy_ms = int(d.get("geraet", 0)), int(d.get("ms", 0))
    except (TypeError, ValueError):
        return {"fehler": "ungültig"}, 400
    g_ = con.execute("SELECT * FROM mobile_geraete WHERE id=?", (gid,)).fetchone()
    if g_ is None or not g_["schluessel"]:
        return {"fehler": "unbekannt"}, 401
    erwartet = mobil.signatur(g_["schluessel"], {"seq": "sync", "typ": gid, "ms": handy_ms})
    if not secrets.compare_digest(erwartet, str(d.get("mac", ""))):
        return {"fehler": "unbekannt"}, 401
    if not g_["aktiv"]:
        return {"fehler": "gesperrt"}, 403
    eintraege = d.get("eintraege") or []
    if not isinstance(eintraege, list) or len(eintraege) > 2000:
        return {"fehler": "ungültig"}, 400
    erg = mobil.uebertragen(con, g_, eintraege, handy_ms)
    con.commit()
    u = con.execute("SELECT * FROM users WHERE id=?", (g_["user_id"],)).fetchone()
    heute = date.today()
    erg.update({"ms": mobil.server_ms(), "name": f"{u['vorname']} {u['nachname']}",
                "heute_min": calc.auswertung(con, u, heute, heute)["summe"]["netto"], "saldo_min": calc.saldo(con, u),
                "letzte": None})
    letzte, _ = mobil._letzte_buchung(con, u["id"], mobil.server_ms() + mobil.ZUKUNFT_MS)   # zeitlich, in UTC
    if letzte:
        erg["letzte"] = {"typ": letzte["typ"], "ts": letzte["ts"]}
        if letzte["typ"] == "in" and letzte["auftrag_id"]:
            a = con.execute("SELECT nummer FROM auftraege WHERE id=?", (letzte["auftrag_id"],)).fetchone()
            erg["letzte"]["auftrag"] = a["nummer"] if a else ""
    # Auswahlliste für die Auftragswahl beim Kommen (nur wenn Aufträge eingeschaltet sind)
    erg["auftraege"] = [{"nummer": a["nummer"], "bezeichnung": a["bezeichnung"] or "", "kunde": a["kunde"] or ""}
                        for a in auftraege.auftraege(con, nur_aktiv=True)] \
        if db.get_setting(con, "auftraege_aktiv") == "1" else []
    erg["stundenformat"] = calc.STUNDEN["format"]
    erg["adressen"] = _server_adressen()
    return erg


def _server_adressen():
    """Adressen, unter denen das Handy diesen Server sonst noch erreicht (andere IP, z. B. im Handy-Hotspot).

    Die App probiert sie der Reihe nach, wenn die gewohnte Adresse nicht antwortet. Sie müssen im
    Server-Zertifikat stehen; :mod:`zeit.zertifikat` nimmt alle IPs des Rechners auf.
    """
    from zeit import zertifikat
    try:
        ips = zertifikat.eigene_ips()
    except OSError:
        ips = []
    eigene = request.host_url.rstrip("/")
    return [eigene] + [f"https://{ip}" for ip in ips if f"https://{ip}" != eigene]


@app.after_request
def _cors_mobil(resp):
    """Handy-API auch von einer anderen Adresse desselben Servers aus erreichbar machen (CORS).

    Die App wurde unter einer Adresse installiert (z. B. der IP im Heim-WLAN); im Hotspot hat das
    Notebook eine andere. Die Endpunkte sind ohne Cookies und mit Geräteschlüssel signiert, deshalb ist
    jede https-Herkunft unbedenklich.
    """
    herkunft = request.headers.get("Origin", "")
    if request.path.startswith("/api/mobil/") and herkunft.startswith("https://"):
        resp.headers["Access-Control-Allow-Origin"] = herkunft
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
        resp.headers["Access-Control-Max-Age"] = "86400"
        resp.headers["Vary"] = "Origin"
    return resp


# --------------------------------------------------------------------------- Terminals (Admin)
@app.route("/a/terminals", methods=["GET", "POST"])
@login_noetig("admin")
def terminals():
    """Client-Terminals verwalten (Admin): anlegen (Token wird einmal angezeigt), sperren/freigeben, neues Token
    ausstellen.

    Online gilt ein Terminal, wenn es sich in den letzten 3 Minuten gemeldet hat (Ping alle 30 s).
    """
    con = get_db()
    neues_token = None
    if request.method == "POST":
        aktion = request.form.get("aktion")
        if aktion == "neu":
            name = request.form.get("name", "").strip()
            if not name:
                flash(t("meld.name_fehlt"), "error")
            else:
                try:
                    neues_token = db.terminal_anlegen(con, name)
                    protokoll("terminal_angelegt", name)
                    con.commit()
                except sqlite3.IntegrityError:
                    flash(t("meld.name_vergeben"), "error")
        elif aktion in ("sperren", "freigeben"):
            con.execute("UPDATE terminals SET aktiv=? WHERE id=?", (1 if aktion == "freigeben" else 0,
                                                                   int(request.form["tid"])))
            protokoll("terminal_" + aktion, request.form["tid"])
            con.commit()
        elif aktion == "token":
            import secrets as _s
            neues_token = _s.token_urlsafe(24)
            con.execute("UPDATE terminals SET token_hash=? WHERE id=?", (db.token_hash(neues_token), int(request.form["tid"])))
            protokoll("terminal_token_neu", request.form["tid"])
            con.commit()
    liste = con.execute("SELECT * FROM terminals ORDER BY name").fetchall()
    jetzt = datetime.now()
    online = {x["id"]: bool(x["last_seen"]) and (jetzt - datetime.fromisoformat(x["last_seen"])).total_seconds() < 180
              for x in liste}
    return render_template("a_terminals.html", liste=liste, online=online, token=neues_token,
                           server=request.host_url.rstrip("/"))


# --------------------------------------------------------------------------- API für Client-Terminals
def _api_terminal():
    """Terminal aus dem Header ``Authorization: Bearer <token>`` ermitteln; unbekannt oder gesperrt → 401 als JSON."""
    auth = request.headers.get("Authorization", "")
    token = auth[7:] if auth.startswith("Bearer ") else ""
    term = db.terminal_pruefen(get_db(), token, request.remote_addr or "", request.headers.get("X-Terminal-Info", ""))
    if term is None:
        abort(Response('{"fehler":"Terminal unbekannt oder gesperrt"}', 401, mimetype="application/json"))
    return term


@app.get("/api/v1/ping")
def api_ping():
    """``GET /api/v1/ping`` für Client-Terminals: Serverzeit, Firma, Begrüßung, Sperrzeit und Standardsprache.

    Das Terminal stellt damit seine Ruheanzeige ein und datiert gepufferte Buchungen.
    """
    term = _api_terminal()
    con = get_db()
    return {"ok": True, "terminal": term["name"], "zeit": db.now_str(), "firma": db.get_setting(con, "firma"),
            "begruessung": db.begruessung(con),
            "sperrzeit": db.get_int(con, "sperrzeit_sekunden", 60), "sprache": db.get_setting(con, "sprache"),
            "stundenformat": db.get_setting(con, "stundenformat")}


@app.post("/api/v1/stempeln")
def api_stempeln():
    """``POST /api/v1/stempeln`` für Client-Terminals: ``{"uid": "…"}``, optional ``"ts"`` und ``"uhr_unsicher"``.

    Ohne ``ts`` bucht der Server mit seiner eigenen Uhr. Mit ``ts`` ist es eine nachgereichte Buchung
    aus dem Offline-Puffer; sie wird nur angenommen, wenn sie höchstens 7 Tage alt und nicht mehr als
    5 min in der Zukunft ist (sonst 400 – das Terminal verwirft sie dann). Die Antwort entspricht
    :class:`zeit.db.BuchungsErgebnis` plus Name, heutiger Zeit und Saldo.
    """
    term = _api_terminal()
    con = get_db()
    daten = request.get_json(silent=True) or {}
    uid = str(daten.get("uid", ""))[:32]
    if not uid:
        return {"fehler": "uid fehlt"}, 400
    jetzt, nachgereicht = datetime.now(), False
    if daten.get("ts"):                          # offline zwischengespeicherte Buchung des Clients
        try:
            ts = datetime.fromisoformat(daten["ts"])
        except ValueError:
            return {"fehler": "ts ungültig"}, 400
        if not (jetzt - timedelta(days=7) <= ts <= jetzt + timedelta(minutes=5)):
            return {"fehler": "ts außerhalb des erlaubten Bereichs"}, 400
        jetzt, nachgereicht = ts, True
    erg = db.stempeln(con, uid, term["name"], db.get_int(con, "sperrzeit_sekunden", 60), jetzt, nachgereicht,
                      uhr_unsicher=nachgereicht and bool(daten.get("uhr_unsicher")))
    antwort = {"status": erg.status, "text": erg.text, "typ": erg.typ, "ts": erg.ts, "uid": erg.uid}
    if erg.user is not None:
        u = erg.user
        antwort["name"] = f"{u['vorname']} {u['nachname']}"
        antwort["vorname"] = u["vorname"]
        if erg.status in ("ok", "gesperrt"):
            heute = date.today()
            antwort["heute_min"] = calc.auswertung(con, u, heute, heute)["summe"]["netto"]
            antwort["saldo_min"] = calc.saldo(con, u)
    return antwort


if __name__ == "__main__":
    con = db.connect()
    db.init(con)
    con.close()
    app.run(host=cfg["web"]["host"], port=int(cfg["web"]["port"]), debug=False)
