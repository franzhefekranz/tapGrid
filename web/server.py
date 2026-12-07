# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""tapGrid-Server mit eingebautem HTTPS – für Windows (Installer/portabel), Sicherungen und Notfälle.

    tapgrid-server                          Server starten (richtet beim ersten Start alles ein)
    tapgrid-server --einrichten             nur einrichten: Datenbank, erster Administrator, Zertifikate
    tapgrid-server --sicherung [ORDNER]     Datenbank sichern (auch für den nächtlichen Timer)
    tapgrid-server --passwort-zuruecksetzen BENUTZER
    python3 -m web.server …                 dasselbe aus dem Quellcode

Unter Linux/Raspberry Pi läuft die Weboberfläche hinter nginx (deb-Paket); dort wird dieses
Modul nur für Einrichtung und Sicherung benutzt. Unter Windows bedient es selbst:

* Port 443: die Flask-App über HTTPS (cheroot, 12 Threads; ohne cheroot der Werkzeug-Server).
* Port 80: nur ``/ca.crt`` für Handys und PCs, alles andere wird auf HTTPS umgeleitet.
* optional den Spiegel-Dienst als Thread.

Beim ersten Start wird der Administrator „admin“ mit einem Zufallspasswort angelegt. Das Passwort
steht in ``ERSTES_PASSWORT.txt`` im Konfigurationsordner und muss bei der ersten Anmeldung
geändert werden.
"""
import argparse
import secrets
import sys
import threading
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from werkzeug.security import generate_password_hash  # noqa: E402

from zeit import config, db  # noqa: E402
from zeit.version import VERSION  # noqa: E402


def erster_admin(con, passwortdatei: Path):
    """Legt „admin“ mit Zufallspasswort an, wenn es noch keinen Administrator gibt; gibt das Passwort zurück oder
    ``None``.

    Das Passwort (z. B. ``3f9a-07c2-b1e4``) wird zusätzlich zweisprachig in ``passwortdatei``
    geschrieben (Rechte 0600), weil der Installer es dem Benutzer nur kurz zeigt.
    """
    if con.execute("SELECT count(*) FROM users WHERE role='admin'").fetchone()[0]:
        return None
    pw = "-".join(secrets.token_hex(2) for _ in range(3))                # z. B. 3f9a-07c2-b1e4
    con.execute("INSERT INTO users(vorname, nachname, username, pw_hash, role, pw_aendern, soll_woche_min) "
                "VALUES ('System','Administrator','admin',?,'admin',1,0)", (generate_password_hash(pw),))
    con.commit()
    passwortdatei.parent.mkdir(parents=True, exist_ok=True)
    passwortdatei.write_text(
        "tapGrid – erster Administrator / first administrator\r\n\r\n"
        f"Benutzer / user:      admin\r\nPasswort / password:  {pw}\r\n\r\n"
        "Bei der ersten Anmeldung muss das Passwort geändert werden. Danach diese Datei löschen.\r\n"
        "You must change the password at first login. Delete this file afterwards.\r\n", encoding="utf-8")
    try:
        passwortdatei.chmod(0o600)
    except OSError:
        pass
    return pw


def einrichten(cfg, passwortdatei=None, mit_tls=True):
    """Alles für den ersten Start: Datenordner, Datenbank (anlegen/migrieren), erster Administrator und – mit
    ``mit_tls`` – CA und Server-Zertifikat.

    Idempotent: Bei jedem Start aufgerufen, ändert es nur, was fehlt (das Zertifikat wird bei neuer
    IP-Adresse neu ausgestellt). Rückgabe: ``{"passwort", "passwortdatei", "tls"}``.
    """
    from zeit import zertifikat
    Path(cfg["allgemein"]["datenbank"]).parent.mkdir(parents=True, exist_ok=True)
    con = db.connect()
    db.init(con)
    datei = Path(passwortdatei) if passwortdatei else config.KONFIG_DIR / "ERSTES_PASSWORT.txt"
    pw = erster_admin(con, datei)
    con.close()
    tls = zertifikat.erstellen(cfg["server"]["tls_ordner"], cfg["server"].get("name") or None) if mit_tls else None
    return {"passwort": pw, "passwortdatei": datei, "tls": tls}


def sichern(cfg, ordner="", behalten=30) -> Path:
    """Konsistente Kopie der laufenden Datenbank über die SQLite-Backup-API anlegen und Sicherungen löschen, die älter
    als ``behalten`` Tage sind.

    Die Quelle wird nur lesend geöffnet; die Kopie ist auch während laufender Buchungen vollständig.
    Dateiname ``tapgrid_JJJJ-MM-TT_HHMM.db``. Gibt den Pfad der neuen Sicherung zurück.
    """
    import sqlite3
    import time
    from datetime import datetime
    quelle = Path(cfg["allgemein"]["datenbank"])
    ziel_ordner = Path(ordner) if ordner else quelle.parent / "sicherung"
    ziel_ordner.mkdir(parents=True, exist_ok=True)
    ziel = ziel_ordner / f"tapgrid_{datetime.now():%Y-%m-%d_%H%M}.db"
    von = sqlite3.connect(f"file:{quelle}?mode=ro", uri=True)
    nach = sqlite3.connect(ziel)
    with nach:
        von.backup(nach)
    von.close()
    nach.close()
    grenze = time.time() - behalten * 86400
    for alt in ziel_ordner.glob("tapgrid_*.db"):
        if alt.stat().st_mtime < grenze:
            alt.unlink()
    return ziel


class OhneWeiterleitungsKoepfe:
    """WSGI-Hülle für den direkt erreichbaren Server: entfernt ``X-Forwarded-*``-Header aus Anfragen.

    Hinter nginx setzt nginx diese Header (echte Client-IP, Protokoll). Ohne nginx könnte sie jeder
    Client fälschen – deshalb werden sie hier verworfen.
    """

    def __init__(self, app):
        self.app = app

    def __call__(self, environ, start_response):
        """Header entfernen und an die App weiterreichen."""
        for k in [k for k in environ if k.startswith("HTTP_X_FORWARDED_")]:
            del environ[k]
        return self.app(environ, start_response)


def http_app(ca_datei: Path, https_port: int):
    """Kleine WSGI-App für Port 80: liefert das Stammzertifikat unter ``/ca.crt`` und leitet alles andere dauerhaft
    (301) auf HTTPS um.

    """
    def app(environ, start_response):
        if environ.get("PATH_INFO") == "/ca.crt" and ca_datei.exists():
            daten = ca_datei.read_bytes()
            start_response("200 OK", [("Content-Type", "application/x-x509-ca-cert"),
                                      ("Content-Disposition", 'attachment; filename="tapgrid-ca.crt"'),
                                      ("Content-Length", str(len(daten)))])
            return [daten]
        host = (environ.get("HTTP_HOST") or environ.get("SERVER_NAME", "localhost")).split(":")[0]
        ziel = f"https://{host}" + ("" if https_port == 443 else f":{https_port}") + environ.get("PATH_INFO", "/")
        if environ.get("QUERY_STRING"):
            ziel += "?" + environ["QUERY_STRING"]
        start_response("301 Moved Permanently", [("Location", ziel), ("Content-Length", "0")])
        return [b""]
    return app


def einzelplatz_einrichten():
    """Einstellungen für Selbstständige: eine Person, Handy stempeln, Aufträge, Montage ohne Pausenabzug selbst.

    Der Administrator ist zugleich der einzige Mitarbeiter; er koppelt sein eigenes Handy unter
    **Mobil stempeln** und bekommt den Kopplungscode wie sonst ein Mitarbeiter.
    """
    con = db.connect()
    db.init(con)
    for k, v in (("einzelplatz", "1"), ("mobil_aktiv", "1"), ("auftraege_aktiv", "1"), ("montage_mitarbeiter", "1")):
        db.set_setting(con, k, v)
    db.audit(con, None, "einstellungen", "Einzelplatz eingerichtet")
    con.commit()
    con.close()


def _laufen(srv):
    """Anfragen bedienen bis zum Ende – cheroot heißt serve(), Werkzeug serve_forever()."""
    (getattr(srv, "serve_forever", None) or srv.serve)()


def _starten(app, port, zertifikat=None, schluessel=None):
    """cheroot (im Windows-Paket enthalten), sonst der Werkzeug-Server; mit _laufen() starten."""
    try:
        from cheroot import wsgi
        srv = wsgi.Server(("0.0.0.0", port), app, numthreads=12, server_name="tapGrid")
        if zertifikat:
            from cheroot.ssl.builtin import BuiltinSSLAdapter
            srv.ssl_adapter = BuiltinSSLAdapter(str(zertifikat), str(schluessel))
            srv.tls_kontext = srv.ssl_adapter.context      # für den Zertifikatswechsel bei neuer IP
        srv.prepare()
        return srv
    except ImportError:
        from werkzeug.serving import make_server
        ctx = None
        if zertifikat:
            import ssl
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(str(zertifikat), str(schluessel))
        srv = make_server("0.0.0.0", port, app, threaded=True, ssl_context=ctx)
        srv.tls_kontext = ctx
        return srv


def zertifikat_beobachten(cfg, srv, intervall=30):
    """Hintergrund-Thread: Bekommt der Rechner eine neue IP-Adresse (Notebook im Handy-Hotspot, anderes WLAN),
    wird das Server-Zertifikat um sie ergänzt und ohne Neustart geladen.

    ``SSLContext.load_cert_chain`` auf dem laufenden Kontext gilt für alle neuen Verbindungen. So erreicht
    das Handy das Notebook auch unter der neuen Adresse, ohne dass jemand tapGrid neu starten muss.
    """
    from zeit import zertifikat
    s = cfg["server"]
    tls = Path(s["tls_ordner"])
    kontext = getattr(srv, "tls_kontext", None)
    if kontext is None:
        return

    def schleife():
        while True:
            time.sleep(intervall)
            try:
                if zertifikat.erstellen(tls, s.get("name") or None)["neu"]:
                    kontext.load_cert_chain(str(tls / "server.crt"), str(tls / "server.key"))
                    print("Zertifikat für neue Adresse geladen:", ", ".join(zertifikat.eigene_ips()))
            except Exception as e:          # noqa: BLE001 – nie den Server stören
                print("Zertifikat konnte nicht erneuert werden:", e)

    threading.Thread(target=schleife, daemon=True).start()


def main(argv=None):
    """Kommandozeile (siehe Moduldokumentation); gibt den Exit-Code zurück."""
    ap = argparse.ArgumentParser(prog="tapgrid-server", description=f"tapGrid {VERSION} – Server mit HTTPS")
    ap.add_argument("--einrichten", action="store_true", help="nur einrichten, nicht starten")
    ap.add_argument("--ohne-tls", action="store_true", help="beim Einrichten kein Zertifikat erzeugen (nginx)")
    ap.add_argument("--passwortdatei", default=None, help="wohin das erste Admin-Passwort geschrieben wird")
    ap.add_argument("--browser", action="store_true", help="nach dem Start die Weboberfläche öffnen")
    ap.add_argument("--konfiguration", action="store_true",
                    help="nur die kommentierte config.ini anlegen (falls noch keine da ist) und den Pfad zeigen")
    ap.add_argument("--sicherung", nargs="?", const="", metavar="ORDNER",
                    help="Datenbank sichern (Standard: Ordner sicherung neben der Datenbank) und Schluss")
    ap.add_argument("--behalten", type=int, default=30, help="Sicherungen so viele Tage aufheben (Standard 30)")
    ap.add_argument("--passwort-zuruecksetzen", metavar="BENUTZER",
                    help="neues Zufallspasswort für BENUTZER setzen (muss bei der Anmeldung geändert werden)")
    ap.add_argument("--einzelplatz", action="store_true",
                    help="Einzelplatz für Selbstständige einrichten: eine Person, Handy stempeln und Aufträge an")
    ap.add_argument("--version", action="version", version=VERSION)
    a = ap.parse_args(argv)
    if a.konfiguration:
        neu = config.vorlage_anlegen()
        print(("angelegt: " if neu else "vorhanden: ") + str(config.CONFIG_FILE))
        return 0
    cfg = config.load()
    if a.sicherung is not None:
        datei = sichern(cfg, a.sicherung, a.behalten)
        print("Sicherung:", datei)
        return 0
    if a.passwort_zuruecksetzen:
        con = db.connect()
        pw = "-".join(secrets.token_hex(2) for _ in range(3))
        n = con.execute("UPDATE users SET pw_hash=?, pw_aendern=1 WHERE username=?",
                        (generate_password_hash(pw), a.passwort_zuruecksetzen.lower())).rowcount
        con.commit()
        if not n:
            print(f"Benutzer {a.passwort_zuruecksetzen} nicht gefunden")
            return 1
        print(f"Neues Passwort für {a.passwort_zuruecksetzen}: {pw}  (bei der Anmeldung ändern)")
        return 0
    info = einrichten(cfg, a.passwortdatei, mit_tls=not a.ohne_tls)
    if a.einzelplatz:
        einzelplatz_einrichten()
        print("Einzelplatz eingerichtet: Mobil stempeln und Aufträge eingeschaltet")
    if info["passwort"]:
        print(f"Erster Administrator: admin / {info['passwort']}  (steht auch in {info['passwortdatei']})")
    if a.einrichten:
        if info["tls"]:
            print("Stammzertifikat:", Path(info["tls"]["ordner"]) / "ca.crt")
        return 0

    from web.app import app as flask_app
    s = cfg["server"]
    tls = Path(s["tls_ordner"])
    https_port, http_port = int(s["https_port"]), int(s["http_port"])
    srv = _starten(OhneWeiterleitungsKoepfe(flask_app), https_port, tls / "server.crt", tls / "server.key")
    zertifikat_beobachten(cfg, srv)
    if http_port:
        try:
            weiter = _starten(http_app(tls / "ca.crt", https_port), http_port)
            threading.Thread(target=_laufen, args=(weiter,), daemon=True).start()
        except OSError as e:
            print(f"Port {http_port} belegt ({e}) – ca.crt nur über https erreichbar")
    if config.ja(cfg["spiegel"].get("aktiv", "nein")):
        from zeit.spiegel import Spiegel
        threading.Thread(target=lambda: Spiegel(cfg).laufen(), daemon=True).start()
    adressen = [f"https://{ip}" + ("" if https_port == 443 else f":{https_port}")
                for ip in ["localhost"] + list(info["tls"]["ips"])]
    print(f"tapGrid {VERSION} läuft:  " + "   ".join(adressen))
    print(f"Konfiguration: {config.CONFIG_FILE}   Daten: {cfg['allgemein']['datenbank']}")
    print("Beenden mit Strg+C")
    if a.browser:
        threading.Timer(1.5, lambda: webbrowser.open(adressen[0])).start()
    try:
        _laufen(srv)
    except KeyboardInterrupt:
        pass
    finally:
        stop = getattr(srv, "stop", None) or getattr(srv, "shutdown", None)
        if stop:
            stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
