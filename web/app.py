#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Weboberfläche der Arbeitszeiterfassung (Flask).

Rollen:
  mitarbeiter – eigene Zeiten, Summen, Saldo, Urlaub ansehen und exportieren, Anträge stellen
  selbst      – wie Mitarbeiter, darf eigene Zeiten aber direkt eingeben (ohne Antrag);
                diese Buchungen sind bis zur Validierung durch HR als „nicht validiert“ markiert
  hr          – zusätzlich: alle Mitarbeiter (außer Admins) verwalten, Karten zuordnen,
                Buchungen korrigieren, Abwesenheiten/Feiertage pflegen, Anträge bearbeiten,
                Anwesenheitsliste, Exporte für alle
  admin       – darf alles: zusätzlich Rollen vergeben, Admins verwalten, Einstellungen,
                Protokoll (Audit-Log), Datensicherung

Start (Entwicklung):  python3 -m web.app
Produktiv:            waitress-serve --listen=0.0.0.0:8080 web.app:app   (siehe README)
"""
import functools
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

from zeit import calc, config, db
from web import export

cfg = config.load()
app = Flask(__name__)


def _secret_key():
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
    if "con" not in g:
        g.con = db.connect()
    return g.con


@app.teardown_appcontext
def _close(_exc):
    con = g.pop("con", None)
    if con is not None:
        con.close()


def aktueller_user():
    if "uid" not in session:
        return None
    if "user" not in g:
        g.user = get_db().execute("SELECT * FROM users WHERE id=? AND aktiv=1", (session["uid"],)).fetchone()
    return g.user


def rolle_mind(rolle):
    u = aktueller_user()
    return u is not None and ROLLEN_RANG[u["role"]] >= ROLLEN_RANG[rolle]


def login_noetig(rolle="mitarbeiter"):
    def deco(f):
        @functools.wraps(f)
        def wrapper(*a, **kw):
            u = aktueller_user()
            if u is None:
                return redirect(url_for("login", next=request.path))
            if u["pw_aendern"] and request.endpoint not in ("passwort", "logout"):
                flash("Bitte zuerst ein eigenes Passwort festlegen.", "warn")
                return redirect(url_for("passwort"))
            if ROLLEN_RANG[u["role"]] < ROLLEN_RANG[rolle]:
                abort(403)
            return f(*a, **kw)
        return wrapper
    return deco


def darf_sehen(ziel_id: int) -> bool:
    u = aktueller_user()
    return u["id"] == ziel_id or rolle_mind("hr")


def darf_bearbeiten(ziel) -> bool:
    """HR darf Mitarbeiter und HR bearbeiten, aber keine Administratoren."""
    u = aktueller_user()
    if u["role"] == "admin":
        return True
    return u["role"] == "hr" and ziel["role"] != "admin"


def ziel_user(param="user"):
    """Ziel-Mitarbeiter aus Query-Parameter; Mitarbeiter sehen nur sich selbst."""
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
    u = aktueller_user()
    db.audit(get_db(), u["id"] if u else None, aktion, details)


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


@app.before_request
def _vorher():
    session.permanent = True
    if request.path.startswith("/api/"):
        return None          # API: Token statt Sitzung/CSRF
    if request.method == "POST":
        if request.form.get("csrf") != session.get("csrf"):
            abort(400, "Ungültiges Formular-Token – bitte Seite neu laden.")


@app.after_request
def _sicherheitsheader(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    if HTTPS and request.is_secure:
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    return resp


@app.context_processor
def _ctx():
    return {"me": aktueller_user(), "csrf_token": csrf_token, "fmt": calc.fmt_min, "rolle_mind": rolle_mind,
            "ROLLEN": db.ROLLEN_NAMEN, "ABW": db.ABWESENHEITEN, "firma": db.get_setting(get_db(), "firma"),
            "MONATE": calc.MONATE, "heute": date.today()}


@app.template_filter("dt")
def _dt(s, fmt="%d.%m.%Y %H:%M"):
    if not s:
        return ""
    if isinstance(s, str):
        s = datetime.fromisoformat(s)
    return s.strftime(fmt)


@app.errorhandler(403)
def _403(_e):
    return render_template("fehler.html", code=403, text="Keine Berechtigung für diese Seite."), 403


@app.errorhandler(404)
def _404(_e):
    return render_template("fehler.html", code=404, text="Seite nicht gefunden."), 404


def monat_param():
    m = request.args.get("monat") or date.today().strftime("%Y-%m")
    try:
        j, mo = (int(x) for x in m.split("-"))
        date(j, mo, 1)
    except (ValueError, TypeError):
        abort(400)
    return j, mo


def mitarbeiter_liste(nur_aktiv=True):
    sql = "SELECT * FROM users" + (" WHERE aktiv=1" if nur_aktiv else "") + " ORDER BY nachname, vorname"
    return get_db().execute(sql).fetchall()


# --------------------------------------------------------------------------- Anmeldung
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        name = request.form.get("username", "").strip().lower()
        pw = request.form.get("password", "")
        anz, bis = _fehlversuche.get(name, (0, 0))
        if bis > time.time():
            flash(f"Zu viele Fehlversuche – bitte {int(bis - time.time())} s warten.", "error")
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
        flash("Benutzername oder Passwort falsch.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/passwort", methods=["GET", "POST"])
@login_noetig()
def passwort():
    u = aktueller_user()
    if request.method == "POST":
        alt, neu, neu2 = (request.form.get(k, "") for k in ("alt", "neu", "neu2"))
        if not check_password_hash(u["pw_hash"], alt):
            flash("Altes Passwort ist falsch.", "error")
        elif len(neu) < 8:
            flash("Das neue Passwort muss mindestens 8 Zeichen haben.", "error")
        elif neu != neu2:
            flash("Die Passwörter stimmen nicht überein.", "error")
        else:
            get_db().execute("UPDATE users SET pw_hash=?, pw_aendern=0 WHERE id=?",
                             (generate_password_hash(neu), u["id"]))
            protokoll("passwort_geaendert")
            get_db().commit()
            flash("Passwort geändert.", "ok")
            return redirect(url_for("index"))
    return render_template("passwort.html")


# --------------------------------------------------------------------------- Mitarbeiter-Bereich
@app.route("/")
@login_noetig()
def index():
    con = get_db()
    u = aktueller_user()
    heute = date.today()
    mon_von, mon_bis = calc.monat_bereich(heute.year, heute.month)
    woche_von = heute - timedelta(days=heute.weekday())
    aw_monat = calc.auswertung(con, u, mon_von, mon_bis)
    aw_woche = calc.auswertung(con, u, woche_von, woche_von + timedelta(days=6))
    heute_t = next(t for t in aw_monat["tage"] if t["datum"] == heute)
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
    con = get_db()
    fmt = request.args.get("format", "csv")
    try:
        von = date.fromisoformat(request.args["von"])
        bis = date.fromisoformat(request.args["bis"])
    except (KeyError, ValueError):
        abort(400)
    if bis < von or (bis - von).days > 400:
        abort(400, "Zeitraum ungültig (max. 400 Tage)")
    if request.args.get("user") == "alle":
        if not rolle_mind("hr"):
            abort(403)
        ziele = mitarbeiter_liste()
        name = "alle"
    else:
        ziele = [ziel_user()]
        name = f"{ziele[0]['nachname']}_{ziele[0]['vorname']}"
    auswertungen = [calc.auswertung(con, z, von, bis) for z in ziele]
    firma = db.get_setting(con, "firma")
    datei = f"Arbeitszeit_{name}_{von:%Y%m%d}-{bis:%Y%m%d}".replace(" ", "_")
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
            flash("Bitte alle Felder korrekt ausfüllen.", "error")
            return redirect(url_for("antraege"))
        protokoll("antrag_gestellt", f"{art} {datum}")
        con.commit()
        flash("Antrag gestellt. Die Personalabteilung wird ihn bearbeiten.", "ok")
        return redirect(url_for("antraege"))
    liste = con.execute("SELECT r.*, b.vorname||' '||b.nachname AS bearbeiter FROM requests r "
                        "LEFT JOIN users b ON b.id=r.bearbeiter_id WHERE r.user_id=? ORDER BY r.created_at DESC",
                        (u["id"],)).fetchall()
    return render_template("antraege.html", liste=liste)


@app.post("/antraege/<int:rid>/zurueckziehen")
@login_noetig()
def antrag_zurueckziehen(rid):
    con = get_db()
    con.execute("DELETE FROM requests WHERE id=? AND user_id=? AND status='offen'", (rid, aktueller_user()["id"]))
    con.commit()
    return redirect(url_for("antraege"))


# --------------------------------------------------------------------------- HR-Bereich
@app.route("/v/anwesenheit")
@login_noetig("hr")
def anwesenheit():
    con = get_db()
    heute = date.today().isoformat()
    liste = []
    for m in mitarbeiter_liste():
        abw = con.execute("SELECT art FROM absences WHERE user_id=? AND datum=?", (m["id"], heute)).fetchone()
        liste.append({"u": m, "da": db.ist_anwesend(con, m["id"]), "letzte": db.letzte_buchung(con, m["id"]),
                      "abw": db.ABWESENHEITEN.get(abw["art"]) if abw else ""})
    return render_template("v_anwesenheit.html", liste=liste)


@app.route("/v/mitarbeiter")
@login_noetig("hr")
def mitarbeiter():
    con = get_db()
    liste = [{"u": m, "saldo": calc.saldo(con, m) if m["aktiv"] else None} for m in mitarbeiter_liste(False)]
    return render_template("v_mitarbeiter.html", liste=liste)


@app.route("/v/mitarbeiter/neu", methods=["GET", "POST"])
@app.route("/v/mitarbeiter/<int:mid>", methods=["GET", "POST"])
@login_noetig("hr")
def mitarbeiter_form(mid=None):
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
                "rfid_uid": db.normalize_uid(f.get("rfid_uid", "")) or None,
                "aktiv": 1 if f.get("aktiv") else 0,
                "soll_woche_min": int(round(stunden * 60)),
                "arbeitstage": ",".join(sorted(f.getlist("arbeitstage"))) or "1,2,3,4,5",
                "urlaub_tage": float(f.get("urlaub_tage", "30").replace(",", ".")),
                "eintritt": date.fromisoformat(f.get("eintritt") or date.today().isoformat()).isoformat(),
                "uebertrag_min": int(round(float(f.get("uebertrag", "0").replace(",", ".")) * 60)),
            }
            assert daten["vorname"] and daten["nachname"] and daten["username"]
        except (ValueError, KeyError, AssertionError):
            flash("Eingaben unvollständig oder ungültig.", "error")
            return render_template("v_mitarbeiter_form.html", ziel=ziel, rollen=erlaubte_rollen, f=f)
        if daten["role"] not in erlaubte_rollen:
            abort(403)
        if ziel is not None and ziel["id"] == me["id"] and daten["role"] != me["role"]:
            flash("Die eigene Rolle kann nicht geändert werden.", "error")
            return redirect(request.path)
        pw = f.get("passwort", "")
        try:
            if ziel is None:
                if len(pw) < 8:
                    flash("Startpasswort mit mindestens 8 Zeichen angeben.", "error")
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
                        flash("Passwort zu kurz (min. 8 Zeichen).", "error")
                        return redirect(request.path)
                    con.execute("UPDATE users SET pw_hash=?, pw_aendern=1 WHERE id=?", (generate_password_hash(pw), mid))
                aend = [k for k in daten if str(ziel[k]) != str(daten[k])]
                protokoll("mitarbeiter_geaendert", f"{mid}: {', '.join(aend)}{' +Passwort' if pw else ''}")
            if daten["rfid_uid"]:
                con.execute("DELETE FROM unknown_cards WHERE uid=?", (daten["rfid_uid"],))
            con.commit()
        except sqlite3.IntegrityError as e:
            con.rollback()
            msg = "Benutzername" if "username" in str(e) else "RFID-Karte" if "rfid" in str(e) else "Eintrag"
            flash(f"{msg} ist bereits vergeben.", "error")
            return render_template("v_mitarbeiter_form.html", ziel=ziel, rollen=erlaubte_rollen, f=f)
        flash("Gespeichert.", "ok")
        return redirect(url_for("mitarbeiter"))
    karten = con.execute("SELECT * FROM unknown_cards ORDER BY last_seen DESC LIMIT 10").fetchall()
    return render_template("v_mitarbeiter_form.html", ziel=ziel, rollen=erlaubte_rollen, f={},
                           karten=karten, uid_vorschlag=request.args.get("uid", ""))


@app.route("/v/tag/<int:mid>/<datum>", methods=["GET", "POST"])
@login_noetig("hr")
def tag_bearbeiten(mid, datum):
    con = get_db()
    ziel = con.execute("SELECT * FROM users WHERE id=?", (mid,)).fetchone()
    if ziel is None:
        abort(404)
    if not darf_bearbeiten(ziel):
        abort(403)
    if ziel["id"] == aktueller_user()["id"] and aktueller_user()["role"] != "admin":
        flash("Eigene Buchungen korrigiert eine andere Person (Vier-Augen-Prinzip).", "error")
        return redirect(url_for("zeiten", monat=datum[:7]))
    try:
        d = date.fromisoformat(datum)
    except ValueError:
        abort(400)
    if request.method == "POST":
        aktion = request.form.get("aktion")
        grund = request.form.get("grund", "").strip()
        if aktion in ("neu", "aendern", "loeschen") and not grund:
            flash("Bitte einen Grund für die Korrektur angeben (Nachvollziehbarkeit).", "error")
            return redirect(request.path)
        if aktion == "neu":
            try:
                t = datetime.strptime(request.form["zeit"], "%H:%M").time()
                typ = request.form["typ"]
                assert typ in ("in", "out")
            except (ValueError, KeyError, AssertionError):
                abort(400)
            ts = datetime.combine(d, t).strftime("%Y-%m-%d %H:%M:%S")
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
                    t = datetime.strptime(request.form["zeit"], "%H:%M").time()
                    typ = request.form["typ"]
                    assert typ in ("in", "out")
                except (ValueError, KeyError, AssertionError):
                    abort(400)
                ts = datetime.combine(date.fromisoformat(alt["ts"][:10]), t).strftime("%Y-%m-%d %H:%M:%S")
                con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, notiz, created_by) VALUES (?,?,?,?,?,?)",
                            (mid, ts, typ, "korrektur", grund, aktueller_user()["id"]))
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
        con.commit()
        flash("Gespeichert.", "ok")
        return redirect(request.path)
    buchungen = con.execute("SELECT b.*, u.vorname||' '||u.nachname AS von FROM bookings b "
                            "LEFT JOIN users u ON u.id=b.created_by WHERE b.user_id=? AND substr(b.ts,1,10)=? "
                            "ORDER BY b.ts, b.id", (mid, d.isoformat())).fetchall()
    abw = con.execute("SELECT * FROM absences WHERE user_id=? AND datum=?", (mid, d.isoformat())).fetchone()
    tag = calc.auswertung(con, ziel, d, d)["tage"][0]
    return render_template("v_tag.html", ziel=ziel, d=d, buchungen=buchungen, abw=abw, tag=tag,
                           vor=(d - timedelta(days=1)).isoformat(), nach=(d + timedelta(days=1)).isoformat())


@app.post("/v/abwesenheit")
@login_noetig("hr")
def abwesenheit_zeitraum():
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
    flash(f"{db.ABWESENHEITEN[art]}: {tage} Arbeitstag(e) eingetragen.", "ok")
    return redirect(url_for("zeiten", user=ziel["id"], monat=von.strftime("%Y-%m")))


def _abwesenheit_eintragen(con, ziel, von, bis, art, notiz, halbtag=0):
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
    con = get_db()
    if request.method == "POST":
        r = con.execute("SELECT * FROM requests WHERE id=? AND status='offen'", (int(request.form["rid"]),)).fetchone()
        if r is None:
            abort(404)
        ziel = con.execute("SELECT * FROM users WHERE id=?", (r["user_id"],)).fetchone()
        if not darf_bearbeiten(ziel) or ziel["id"] == aktueller_user()["id"]:
            flash("Eigene Anträge (oder Anträge von Administratoren) können Sie nicht selbst genehmigen.", "error")
            return redirect(url_for("antraege_bearbeiten"))
        entscheidung = "genehmigt" if request.form.get("aktion") == "genehmigen" else "abgelehnt"
        if entscheidung == "genehmigt":
            if r["art"] == "buchung":
                ts = f"{r['datum']} {r['zeit']}:00"
                con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, notiz, created_by) VALUES (?,?,?,?,?,?)",
                            (r["user_id"], ts, r["typ"], "antrag", f"Antrag #{r['id']}: {r['begruendung']}",
                             aktueller_user()["id"]))
            else:
                _abwesenheit_eintragen(con, ziel, date.fromisoformat(r["datum"]),
                                       date.fromisoformat(r["datum_bis"] or r["datum"]), r["typ"], f"Antrag #{r['id']}")
        con.execute("UPDATE requests SET status=?, bearbeiter_id=?, bearbeitet_am=?, antwort=? WHERE id=?",
                    (entscheidung, aktueller_user()["id"], db.now_str(), request.form.get("antwort", ""), r["id"]))
        protokoll("antrag_" + entscheidung, f"#{r['id']} MA {r['user_id']}")
        con.commit()
        flash(f"Antrag {entscheidung}.", "ok")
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
    con = get_db()
    ziel = ziel_user("user")
    if not darf_bearbeiten(ziel):
        abort(403)
    uid = db.normalize_uid(request.form.get("uid", ""))
    try:
        con.execute("UPDATE users SET rfid_uid=? WHERE id=?", (uid, ziel["id"]))
        con.execute("DELETE FROM unknown_cards WHERE uid=?", (uid,))
        protokoll("karte_zugeordnet", f"{uid} -> MA {ziel['id']}")
        con.commit()
        flash(f"Karte {uid} an {ziel['vorname']} {ziel['nachname']} vergeben.", "ok")
    except sqlite3.IntegrityError:
        flash("Diese Karte ist bereits vergeben.", "error")
    return redirect(url_for("karten"))


@app.route("/v/feiertage", methods=["GET", "POST"])
@login_noetig("hr")
def feiertage_seite():
    con = get_db()
    jahr = int(request.args.get("jahr", date.today().year))
    if request.method == "POST":
        if request.form.get("aktion") == "loeschen":
            con.execute("DELETE FROM holidays WHERE datum=?", (request.form["datum"],))
            protokoll("feiertag_geloescht", request.form["datum"])
        else:
            d = date.fromisoformat(request.form["datum"])
            con.execute("INSERT OR REPLACE INTO holidays(datum, name, halbtag) VALUES (?,?,?)",
                        (d.isoformat(), request.form.get("name", "Feiertag"), 1 if request.form.get("halbtag") else 0))
            protokoll("feiertag", f"{d} {request.form.get('name')}")
        con.commit()
        return redirect(url_for("feiertage_seite", jahr=jahr))
    alle = calc.feiertage(con, date(jahr, 1, 1), date(jahr, 12, 31))
    manuell = {r["datum"] for r in con.execute("SELECT datum FROM holidays")}
    land = db.get_setting(con, "bundesland")
    return render_template("v_feiertage.html", jahr=jahr, liste=sorted(alle.items()), manuell=manuell,
                           land=calc.BUNDESLAENDER.get(land, land), wt=calc.WOCHENTAGE)


# --------------------------------------------------------------------------- Admin-Bereich
@app.route("/a/einstellungen", methods=["GET", "POST"])
@login_noetig("admin")
def einstellungen():
    con = get_db()
    felder = ["firma", "bundesland", "pausenabzug", "offen_max_stunden", "begruessung", "sperrzeit_sekunden"]
    if request.method == "POST":
        for k in felder:
            v = request.form.get(k, "")
            if k == "pausenabzug":
                v = "1" if v else "0"
            elif k in ("offen_max_stunden", "sperrzeit_sekunden"):
                try:
                    v = str(max(0, int(float(v.replace(",", ".")))))
                except ValueError:
                    v = db.DEFAULT_SETTINGS[k]
            db.set_setting(con, k, v)
        protokoll("einstellungen", ", ".join(f"{k}={request.form.get(k, '')}" for k in felder))
        con.commit()
        flash("Einstellungen gespeichert. Terminal übernimmt Firmenname/Begrüßung nach Neustart.", "ok")
        return redirect(url_for("einstellungen"))
    werte = {k: db.get_setting(con, k) for k in felder}
    from zeit import spiegel
    return render_template("a_einstellungen.html", w=werte, laender=calc.BUNDESLAENDER,
                           spiegel=spiegel.status_text(con), spiegel_aktiv=config.ja(cfg["spiegel"].get("aktiv", "nein")),
                           spiegel_typ=cfg["spiegel"].get("typ"))


@app.route("/a/protokoll")
@login_noetig("admin")
def protokoll_seite():
    liste = get_db().execute("SELECT a.*, u.username FROM audit a LEFT JOIN users u ON u.id=a.user_id "
                             "ORDER BY a.id DESC LIMIT 500").fetchall()
    return render_template("a_protokoll.html", liste=liste)


@app.route("/a/backup")
@login_noetig("admin")
def backup():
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
    """Löscht nicht, sondern deaktiviert + anonymisiert die Karte (Aufbewahrungspflicht für Zeitnachweise)."""
    con = get_db()
    if mid == aktueller_user()["id"]:
        abort(400)
    con.execute("UPDATE users SET aktiv=0, rfid_uid=NULL WHERE id=?", (mid,))
    protokoll("mitarbeiter_deaktiviert", str(mid))
    con.commit()
    flash("Mitarbeiter deaktiviert, Karte freigegeben. Zeitdaten bleiben erhalten.", "ok")
    return redirect(url_for("mitarbeiter"))


# --------------------------------------------------------------------------- Selbsterfassung
@app.route("/erfassen", methods=["GET", "POST"])
@login_noetig("selbst")
def erfassen():
    """Eigene Buchungen direkt eingeben (Rolle 'selbst' und höher). Bleiben bis zur Validierung offen."""
    con = get_db()
    u = aktueller_user()
    try:
        d = date.fromisoformat(request.values.get("datum") or date.today().isoformat())
    except ValueError:
        abort(400)
    if d > date.today():
        flash("Buchungen in der Zukunft sind nicht möglich.", "error")
        return redirect(url_for("erfassen"))
    if request.method == "POST":
        aktion = request.form.get("aktion")
        notiz = request.form.get("notiz", "").strip()
        if aktion in ("jetzt_in", "jetzt_out"):
            typ = "in" if aktion == "jetzt_in" else "out"
            ts = db.now_str()
            con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, notiz, validiert, created_by) "
                        "VALUES (?,?,?,?,?,0,?)", (u["id"], ts, typ, "selbst", notiz or "Web", u["id"]))
            protokoll("selbst_buchung", f"{typ} {ts}")
            d = date.today()
        elif aktion == "neu":
            try:
                t = datetime.strptime(request.form["zeit"], "%H:%M").time()
                typ = request.form["typ"]
                assert typ in ("in", "out")
            except (ValueError, KeyError, AssertionError):
                abort(400)
            ts = datetime.combine(d, t)
            if ts > datetime.now() + timedelta(minutes=5):
                flash("Buchungen in der Zukunft sind nicht möglich.", "error")
                return redirect(url_for("erfassen", datum=d.isoformat()))
            con.execute("INSERT INTO bookings(user_id, ts, typ, quelle, notiz, validiert, created_by) "
                        "VALUES (?,?,?,?,?,0,?)", (u["id"], ts.strftime("%Y-%m-%d %H:%M:%S"), typ, "selbst", notiz, u["id"]))
            protokoll("selbst_buchung", f"{typ} {ts:%Y-%m-%d %H:%M} {notiz}")
        elif aktion in ("aendern", "loeschen"):
            b = con.execute("SELECT * FROM bookings WHERE id=? AND user_id=? AND quelle='selbst' AND validiert=0 "
                            "AND geloescht=0", (int(request.form["bid"]), u["id"])).fetchone()
            if b is None:
                flash("Nur eigene, noch nicht validierte Einträge können geändert werden.", "error")
                return redirect(url_for("erfassen", datum=d.isoformat()))
            if aktion == "loeschen":
                con.execute("DELETE FROM bookings WHERE id=?", (b["id"],))   # nie validiert -> darf weg
                protokoll("selbst_buchung_geloescht", f"{b['typ']} {b['ts']}")
            else:
                try:
                    t = datetime.strptime(request.form["zeit"], "%H:%M").time()
                    typ = request.form["typ"]
                    assert typ in ("in", "out")
                except (ValueError, KeyError, AssertionError):
                    abort(400)
                ts = datetime.combine(date.fromisoformat(b["ts"][:10]), t).strftime("%Y-%m-%d %H:%M:%S")
                con.execute("UPDATE bookings SET ts=?, typ=?, notiz=? WHERE id=?", (ts, typ, notiz, b["id"]))
                protokoll("selbst_buchung_geaendert", f"{b['typ']} {b['ts']} -> {typ} {ts}")
        con.commit()
        flash("Gespeichert – wartet auf Validierung durch die Personalabteilung.", "ok")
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
    """Selbst erfasste Buchungen prüfen und validieren oder ablehnen (nie die eigenen)."""
    con = get_db()
    me = aktueller_user()
    if request.method == "POST":
        ids = [int(x) for x in request.form.getlist("bid")]
        aktion = request.form.get("aktion")
        grund = request.form.get("grund", "").strip()
        if aktion == "ablehnen" and not grund:
            flash("Bitte einen Grund für die Ablehnung angeben.", "error")
            return redirect(url_for("validierung"))
        n = 0
        for bid in ids:
            b = con.execute("SELECT b.*, u.role FROM bookings b JOIN users u ON u.id=b.user_id "
                            "WHERE b.id=? AND b.validiert=0 AND b.geloescht=0", (bid,)).fetchone()
            if b is None or b["user_id"] == me["id"] or (b["role"] == "admin" and me["role"] != "admin"):
                continue
            if aktion == "validieren":
                con.execute("UPDATE bookings SET validiert=1, validiert_von=?, validiert_am=? WHERE id=?",
                            (me["id"], db.now_str(), bid))
                protokoll("buchung_validiert", f"MA {b['user_id']}: {b['typ']} {b['ts']}")
            else:
                con.execute("UPDATE bookings SET geloescht=1, validiert=1, validiert_von=?, validiert_am=?, "
                            "notiz=COALESCE(notiz,'')||' | abgelehnt: '||? WHERE id=?",
                            (me["id"], db.now_str(), grund, bid))
                protokoll("buchung_abgelehnt", f"MA {b['user_id']}: {b['typ']} {b['ts']} – {grund}")
            n += 1
        con.commit()
        flash(f"{n} Buchung(en) {'validiert' if aktion == 'validieren' else 'abgelehnt'}.", "ok")
        return redirect(url_for("validierung"))
    rows = con.execute("SELECT b.*, u.vorname, u.nachname, u.role FROM bookings b JOIN users u ON u.id=b.user_id "
                       "WHERE b.validiert=0 AND b.geloescht=0 ORDER BY u.nachname, b.ts").fetchall()
    gruppen = {}
    for b in rows:
        gruppen.setdefault((b["user_id"], b["ts"][:10]), []).append(b)
    liste = []
    for (uid, tag), bs in gruppen.items():
        ziel = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        t = calc.auswertung(con, ziel, date.fromisoformat(tag), date.fromisoformat(tag))["tage"][0]
        alle = con.execute("SELECT * FROM bookings WHERE user_id=? AND substr(ts,1,10)=? AND geloescht=0 ORDER BY ts",
                           (uid, tag)).fetchall()
        liste.append({"ziel": ziel, "tag": t, "offen": bs, "alle": alle,
                      "eigen": uid == me["id"] or (ziel["role"] == "admin" and me["role"] != "admin")})
    return render_template("v_validierung.html", liste=liste)


# --------------------------------------------------------------------------- Terminals (Admin)
@app.route("/a/terminals", methods=["GET", "POST"])
@login_noetig("admin")
def terminals():
    con = get_db()
    neues_token = None
    if request.method == "POST":
        aktion = request.form.get("aktion")
        if aktion == "neu":
            name = request.form.get("name", "").strip()
            if not name:
                flash("Bitte einen Namen angeben.", "error")
            else:
                try:
                    neues_token = db.terminal_anlegen(con, name)
                    protokoll("terminal_angelegt", name)
                    con.commit()
                except sqlite3.IntegrityError:
                    flash("Name bereits vergeben.", "error")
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
    online = {t["id"]: bool(t["last_seen"]) and (jetzt - datetime.fromisoformat(t["last_seen"])).total_seconds() < 180
              for t in liste}
    return render_template("a_terminals.html", liste=liste, online=online, token=neues_token,
                           server=request.host_url.rstrip("/"))


# --------------------------------------------------------------------------- API für Client-Terminals
def _api_terminal():
    auth = request.headers.get("Authorization", "")
    token = auth[7:] if auth.startswith("Bearer ") else ""
    t = db.terminal_pruefen(get_db(), token, request.remote_addr or "", request.headers.get("X-Terminal-Info", ""))
    if t is None:
        abort(Response('{"fehler":"Terminal unbekannt oder gesperrt"}', 401, mimetype="application/json"))
    return t


@app.get("/api/v1/ping")
def api_ping():
    t = _api_terminal()
    con = get_db()
    return {"ok": True, "terminal": t["name"], "zeit": db.now_str(), "firma": db.get_setting(con, "firma"),
            "begruessung": db.get_setting(con, "begruessung"),
            "sperrzeit": db.get_int(con, "sperrzeit_sekunden", 60)}


@app.post("/api/v1/stempeln")
def api_stempeln():
    t = _api_terminal()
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
    erg = db.stempeln(con, uid, t["name"], db.get_int(con, "sperrzeit_sekunden", 60), jetzt, nachgereicht)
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
