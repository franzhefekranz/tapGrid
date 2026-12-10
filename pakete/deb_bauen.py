#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Baut die deb-Pakete (reines Python, Architektur „all“: PC mit Debian/Ubuntu und Raspberry Pi OS).

    python3 pakete/deb_bauen.py            -> dist/pakete/tapgrid_<version>_all.deb
                                              dist/pakete/tapgrid-raspberry_<version>_all.deb

tapgrid             Server (Weboberfläche hinter nginx/HTTPS, Datenbank) + Terminal-Programm
                    + Werkzeuge; startet nach der Installation als Server.
tapgrid-raspberry   zusätzlich für den Pi: RC522, LEDs/Summer, LCD 1602, Farbdisplay ST7789,
                    Touch-Terminal ohne Desktop, RTC, Offline-Puffer TGPUFFER (Dienste werden mit
                    ``tapgrid-rolle`` eingeschaltet).

Ablage nach der Installation:

=========================  ===================================================
``/usr/lib/tapgrid``       Programm (zeit, web, terminal, i18n, Werkzeuge), nur lesbar
``/etc/tapgrid``           ``config.ini`` (640 root:tapgrid), ``tls/``, ``ca.crt``
``/var/lib/tapgrid``       Datenbank, Sicherungen, erstes Passwort (Benutzer ``tapgrid``)
``/usr/bin/tapgrid-*``     Starter: server, terminal, rolle, zertifikat, spiegel, lesertest
``/lib/systemd/system``    Dienste und der nächtliche Sicherungs-Timer
=========================  ===================================================

Die Dienste laufen als Systembenutzer ``tapgrid`` (kein Login), unabhängig davon, wie der eigene
Benutzer auf dem Pi heißt. Das Shell-Skript ``ROLLE`` wird zu ``/usr/bin/tapgrid-rolle``; es
schaltet je Rolle die passenden Dienste ein und setzt Modus und Anzeige in der ``config.ini``.
Die Maintainer-Skripte (postinst, prerm, postrm) legen Benutzer, Ordner, Zertifikat und
nginx-Konfiguration an bzw. räumen beim Entfernen auf; Daten bleiben bei ``remove`` erhalten und
werden nur bei ``purge`` gelöscht.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from zeit.version import VERSION  # noqa: E402

AUS = WURZEL / "dist" / "pakete"
PROG = "/usr/lib/tapgrid"
KONF = "/etc/tapgrid/config.ini"
WARTUNG = "Taxis Instruments <https://github.com/franzhefekranz/tapGrid>"
CODE = ["zeit", "web", "terminal", "i18n"]
WERKZEUGE = ["init_db.py", "zertifikat.sh", "puffer_einrichten.sh"]

ROLLE = r'''#!/bin/sh
# tapgrid-rolle – legt fest, was dieser Rechner macht, und schaltet die passenden Dienste ein.
#   sudo tapgrid-rolle server            Datenbank + Weboberfläche (Standard nach der Installation)
#   sudo tapgrid-rolle server-touch      Server und Touch-Terminal am selben Pi (ohne Desktop)
#   sudo tapgrid-rolle server-lcd        Server und LCD-1602-Terminal am selben Pi
#   sudo tapgrid-rolle server-tft        Server und Farbdisplay-Terminal (ST7789) am selben Pi
#   sudo tapgrid-rolle client-touch      nur Touch-Terminal, bucht beim Server (modus = client)
#   sudo tapgrid-rolle client-lcd        nur LCD-1602-Terminal, bucht beim Server
#   sudo tapgrid-rolle client-tft        nur Farbdisplay-Terminal (ST7789), bucht beim Server
#   sudo tapgrid-rolle client            PC nur als Terminal (USB-Leser), bucht bei einem anderen Server
#   sudo tapgrid-rolle pc-terminal       PC ist Server und stempelt zusätzlich selbst (Terminal-Programm)
#   tapgrid-rolle                        zeigt den aktuellen Zustand
set -e
KONF=/etc/tapgrid/config.ini
zustand() {
    echo "modus: $(sed -n 's/^modus *= *//p' $KONF | head -1)"
    for d in tapgrid-web nginx tapgrid-sicherung.timer tapgrid-terminal tapgrid-terminal-lcd tapgrid-puffer tapgrid-rtc tapgrid-spiegel; do
        z=$(systemctl is-enabled $d 2>/dev/null | head -1 || true)
        printf '  %-24s %s\n' "$d" "${z:--}"
    done
}
[ -z "$1" ] && { zustand; exit 0; }
[ "$(id -u)" = 0 ] || { echo "bitte mit sudo" >&2; exit 1; }
setze_modus() { sed -i "s/^modus *=.*/modus = $1/" $KONF; }
gruppe_hinweis() {
    echo "Benutzer, die das Terminal starten, in die Gruppe tapgrid aufnehmen (danach neu anmelden):"
    echo "    sudo adduser <Benutzer> tapgrid"
}
puffer_pc() {      # Offline-Puffer des Terminal-Programms am PC: beschreibbar für die Gruppe tapgrid
    install -d -o root -g tapgrid -m 2770 /var/lib/tapgrid-puffer
    sed -i 's|^puffer *=.*|puffer = /var/lib/tapgrid-puffer/puffer.jsonl|' $KONF
    echo "Terminal in der Weboberfläche des Servers anlegen (Terminals) und in $KONF unter [client]"
    echo "server_url und token eintragen; bei einem anderen Server dessen Stammzertifikat nach"
    echo "/etc/tapgrid/ca.crt kopieren. Start: tapgrid-terminal (Startmenü: tapGrid Terminal)"
}
anzeige() {        # [terminal] anzeige = dsi | lcd1602 | st7789 setzen (Zeile ergänzen, falls sie fehlt)
    if grep -q '^anzeige *=' $KONF; then sed -i "s/^anzeige *=.*/anzeige = $1/" $KONF
    else sed -i "s/^\\[terminal\\]\$/[terminal]\\nanzeige = $1/" $KONF; fi
}
terminal() {
    case "$2" in lcd) anzeige lcd1602 ;; tft) anzeige st7789 ;; *) anzeige dsi ;; esac
    if [ ! -f /lib/systemd/system/tapgrid-terminal.service ]; then
        echo "Terminal-Dienste fehlen: sudo apt install ./tapgrid-raspberry_*.deb" >&2; exit 1
    fi
    systemctl disable --now tapgrid-terminal tapgrid-terminal-lcd 2>/dev/null || true
    systemctl enable --now "$1"
    systemctl enable tapgrid-rtc 2>/dev/null || true     # DS3231: Uhrzeit beim Start (ohne Modul harmlos)
    if grep -q '^leser *= *tastatur' $KONF; then sed -i 's/^leser *=.*/leser = rc522/' $KONF; fi
}
case "$1" in
    server)        setze_modus server; systemctl enable --now tapgrid-web nginx tapgrid-sicherung.timer
                   [ -f /lib/systemd/system/tapgrid-rtc.service ] && systemctl enable tapgrid-rtc
                   systemctl disable --now tapgrid-terminal tapgrid-terminal-lcd 2>/dev/null || true ;;
    server-touch)  setze_modus server; systemctl enable --now tapgrid-web nginx tapgrid-sicherung.timer
                   terminal tapgrid-terminal dsi ;;
    server-lcd)    setze_modus server; systemctl enable --now tapgrid-web nginx tapgrid-sicherung.timer
                   terminal tapgrid-terminal-lcd lcd ;;
    server-tft)    setze_modus server; systemctl enable --now tapgrid-web nginx tapgrid-sicherung.timer
                   terminal tapgrid-terminal-lcd tft ;;
    client)        setze_modus client
                   systemctl disable --now tapgrid-web tapgrid-spiegel tapgrid-sicherung.timer nginx 2>/dev/null || true
                   puffer_pc; gruppe_hinweis ;;
    pc-terminal)   # Server bleibt; das Terminal-Programm des angemeldeten Benutzers bucht über HTTPS
                   setze_modus server
                   if grep -q '^ueber_api' $KONF; then sed -i 's/^ueber_api *=.*/ueber_api = ja/' $KONF
                   else sed -i 's/^\[terminal\]$/[terminal]\nueber_api = ja/' $KONF; fi
                   sed -i 's|^server_url *=.*|server_url = https://localhost|' $KONF
                   puffer_pc; gruppe_hinweis ;;
    client-touch|client-lcd|client-tft)
                   setze_modus client
                   systemctl disable --now tapgrid-web tapgrid-spiegel tapgrid-sicherung.timer nginx 2>/dev/null || true
                   systemctl enable tapgrid-puffer tapgrid-rtc 2>/dev/null || true
                   case "$1" in
                       client-touch) terminal tapgrid-terminal dsi ;;
                       client-lcd)   terminal tapgrid-terminal-lcd lcd ;;
                       client-tft)   terminal tapgrid-terminal-lcd tft ;;
                   esac
                   echo "Jetzt in $KONF unter [client] server_url und token eintragen und"
                   echo "das Stammzertifikat des Servers nach /etc/tapgrid/ca.crt kopieren." ;;
    *) echo "unbekannte Rolle: $1" >&2; exit 1 ;;
esac
zustand
'''


def befehl(name, modul, ziel):
    """Starter ``/usr/bin/<name>`` anlegen: setzt ``ZEIT_CONFIG`` (falls nicht gesetzt) und startet ``python3 -m
    <modul>`` im Programmordner.

    """
    p = ziel / "usr" / "bin" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("#!/bin/sh\n# tapGrid – Starter\n"
                 f": \"${{ZEIT_CONFIG:={KONF}}}\"\nexport ZEIT_CONFIG\n"
                 f"cd {PROG} && exec /usr/bin/python3 -m {modul} \"$@\"\n")
    p.chmod(0o755)


def unit(quelle: Path, ziel: Path):
    """systemd-Unit aus ``systemd/`` für das Paket umschreiben: Benutzer ``tapgrid`` statt ``pi``, Programmordner und
    ``ZEIT_CONFIG``.

    Die Units im Repository sind für die Installation aus dem Quellcode geschrieben (``/home/pi/tapgrid``).
    Terminal-Dienste bekommen einen beschreibbaren Arbeitsordner, weil lgpio dort Hilfsdateien anlegt.
    """
    s = quelle.read_text(encoding="utf-8")
    s = "\n".join(z for z in s.splitlines() if not z.startswith("#   sudo"))      # Kopieranleitung aus dem Repo
    s = s.replace("User=pi", "User=tapgrid").replace("WorkingDirectory=/home/pi/tapgrid",
                                                     f"WorkingDirectory={PROG}\nEnvironment=ZEIT_CONFIG={KONF}")
    s = s.replace("chown pi:pi", "chown tapgrid:tapgrid")
    if quelle.stem.startswith("tapgrid-terminal"):
        # lgpio (gpiozero) legt Hilfsdateien im Arbeitsordner an – /usr/lib/tapgrid ist schreibgeschützt
        s = s.replace(f"Environment=ZEIT_CONFIG={KONF}",
                      f"Environment=ZEIT_CONFIG={KONF}\nRuntimeDirectory={quelle.stem}\n"
                      f"Environment=LG_WD=/run/{quelle.stem}")
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(s.strip() + "\n", encoding="utf-8")


def steuerdatei(ziel: Path, felder: dict):
    """``DEBIAN/control`` schreiben; Version, Maintainer, Homepage und Installationsgröße werden ergänzt."""
    d = ziel / "DEBIAN"
    d.mkdir(parents=True, exist_ok=True)
    groesse = sum(f.stat().st_size for f in ziel.rglob("*") if f.is_file()) // 1024
    felder = {"Version": VERSION, "Section": "misc", "Priority": "optional", "Maintainer": WARTUNG,
              "Homepage": "https://github.com/franzhefekranz/tapGrid", "Installed-Size": str(groesse), **felder}
    (d / "control").write_text("".join(f"{k}: {v}\n" for k, v in felder.items()))


def skript(ziel: Path, name: str, inhalt: str):
    """Maintainer-Skript (``postinst`` usw.) mit ``set -e`` und ausführbar anlegen."""
    p = ziel / "DEBIAN" / name
    p.write_text("#!/bin/sh\nset -e\n" + inhalt.strip() + "\nexit 0\n")
    p.chmod(0o755)


def bauen(ziel: Path, name: str) -> Path:
    """Einheitliche Dateirechte setzen und mit ``dpkg-deb`` (xz, Besitzer root) das Paket bauen; gibt den Pfad zurück.

    """
    for f in ziel.rglob("*"):                         # einheitliche Rechte, egal wie ausgecheckt
        if f.is_dir():
            f.chmod(0o755)
        elif not (f.stat().st_mode & 0o111):
            f.chmod(0o644)
    datei = AUS / f"{name}_{VERSION}_all.deb"
    subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", str(ziel), str(datei)], check=True,
                   stdout=subprocess.DEVNULL)
    return datei


def paket_tapgrid(bau: Path) -> Path:
    """Paket ``tapgrid`` zusammenstellen: Programm, Starter, Units, nginx-Konfiguration, Vorlage der ``config.ini``
    und Maintainer-Skripte.

    """
    z = bau / "tapgrid"
    prog = z / PROG.lstrip("/")
    for ordner in CODE:
        shutil.copytree(WURZEL / ordner, prog / ordner,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "anleitung_*.csv"))
    (prog / "tools").mkdir(parents=True)
    for w in WERKZEUGE:
        shutil.copy2(WURZEL / "tools" / w, prog / "tools" / w)
    shutil.copy2(WURZEL / "LICENSE", prog / "LICENSE")
    for name, modul in (("tapgrid-server", "web.server"), ("tapgrid-terminal", "terminal.terminal"),
                        ("tapgrid-zertifikat", "zeit.zertifikat"), ("tapgrid-spiegel", "zeit.spiegel"),
                        ("tapgrid-lesertest", "zeit.rfid_mfrc522")):
        befehl(name, modul, z)
    rolle = z / "usr" / "sbin" / "tapgrid-rolle"
    rolle.parent.mkdir(parents=True)
    rolle.write_text(ROLLE)
    rolle.chmod(0o755)
    for u in ("tapgrid-web", "tapgrid-spiegel"):
        unit(WURZEL / "systemd" / f"{u}.service", z / "lib" / "systemd" / "system" / f"{u}.service")
    sd = z / "lib" / "systemd" / "system"
    (sd / "tapgrid-sicherung.service").write_text(
        "[Unit]\nDescription=tapGrid Datensicherung\n\n[Service]\nType=oneshot\nUser=tapgrid\n"
        f"WorkingDirectory={PROG}\nEnvironment=ZEIT_CONFIG={KONF}\n"
        "ExecStart=/usr/bin/python3 -m web.server --sicherung /var/lib/tapgrid/sicherung\n")
    (sd / "tapgrid-sicherung.timer").write_text(
        "[Unit]\nDescription=tapGrid Datensicherung taeglich (30 Tage)\n\n[Timer]\nOnCalendar=*-*-* 02:15\n"
        "Persistent=true\n\n[Install]\nWantedBy=timers.target\n")
    # Neue IP-Adresse (Notebook im Handy-Hotspot, anderes WLAN): Zertifikat ergänzen und nginx neu laden,
    # damit Handys das Notebook auch unter der neuen Adresse erreichen
    nm = z / "etc" / "NetworkManager" / "dispatcher.d" / "90-tapgrid-zertifikat"
    nm.parent.mkdir(parents=True)
    nm.write_text('#!/bin/sh\n# tapGrid: bei neuer IP-Adresse das Server-Zertifikat ergänzen (nur wenn nginx läuft)\n'
                  'case "$2" in up|dhcp4-change|connectivity-change) ;; *) exit 0 ;; esac\n'
                  '[ -d /etc/tapgrid/tls ] && systemctl is-active --quiet nginx || exit 0\n'
                  f'cd {PROG} && python3 -m zeit.zertifikat --ordner /etc/tapgrid/tls 2>/dev/null | '
                  'grep -qi "neu\\|new" && systemctl reload nginx\nexit 0\n')
    nm.chmod(0o755)
    nginx = z / "etc" / "nginx" / "sites-available" / "tapgrid"
    nginx.parent.mkdir(parents=True)
    shutil.copy2(WURZEL / "systemd" / "nginx-tapgrid.conf", nginx)
    vorlage = (WURZEL / "pakete" / "config_vorlage.ini").read_text(encoding="utf-8")
    for k, v in {"DATENBANK": "/var/lib/tapgrid/tapgrid.db", "CA": "/etc/tapgrid/ca.crt",
                 "PUFFER": "/var/lib/tgpuffer/puffer.jsonl", "TERMINALNAME": "Terminal 1", "LESER": "tastatur",
                 "VOLLBILD": "ja", "TLS": "/etc/tapgrid/tls"}.items():
        vorlage = vorlage.replace("{" + k + "}", v)
    teilen = z / "usr" / "share" / "tapgrid"
    teilen.mkdir(parents=True)
    (teilen / "config.ini").write_text(vorlage, encoding="utf-8")
    icon = z / "usr" / "share" / "icons" / "hicolor" / "scalable" / "apps" / "tapgrid.svg"
    icon.parent.mkdir(parents=True)
    shutil.copy2(WURZEL / "web" / "static" / "tapgrid_mark.svg", icon)
    apps = z / "usr" / "share" / "applications"
    apps.mkdir(parents=True)
    (apps / "tapgrid-terminal.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=tapGrid Terminal\nComment=Stempeln mit RFID-Karte\n"
        "Exec=tapgrid-terminal\nIcon=tapgrid\nCategories=Office;\nTerminal=false\n")
    (apps / "tapgrid-web.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=tapGrid\nComment=Arbeitszeiterfassung (Weboberfläche)\n"
        "Exec=xdg-open https://localhost/\nIcon=tapgrid\nCategories=Office;\nTerminal=false\n")
    doku = z / "usr" / "share" / "doc" / "tapgrid"
    doku.mkdir(parents=True)
    (doku / "copyright").write_text("tapGrid – Copyright (C) 2026 Taxis Instruments\nLizenz: GPL-3.0-or-later, "
                                    "siehe /usr/share/common-licenses/GPL-3\n"
                                    "Quelle: https://github.com/franzhefekranz/tapGrid\n")
    (z / "DEBIAN").mkdir()
    (z / "DEBIAN" / "conffiles").write_text("/etc/nginx/sites-available/tapgrid\n")
    skript(z, "postinst", r'''
if [ "$1" = configure ]; then
    getent group tapgrid >/dev/null || addgroup --system tapgrid
    getent passwd tapgrid >/dev/null || adduser --system --ingroup tapgrid --home /var/lib/tapgrid \
        --no-create-home --gecos "tapGrid" tapgrid
    install -d -o tapgrid -g tapgrid -m 750 /var/lib/tapgrid
    install -d -m 755 /etc/tapgrid /etc/tapgrid/tls
    NEU=0
    [ -f /etc/tapgrid/config.ini ] || { cp /usr/share/tapgrid/config.ini /etc/tapgrid/config.ini; NEU=1; }
    chown root:tapgrid /etc/tapgrid/config.ini && chmod 640 /etc/tapgrid/config.ini
    MODUS=$(sed -n 's/^modus *= *//p' /etc/tapgrid/config.ini | head -1)
    if [ "$MODUS" != client ]; then
        # Datenbank, erster Administrator (Zufallspasswort), Zertifikate (CA bleibt bei Updates erhalten)
        ZEIT_CONFIG=/etc/tapgrid/config.ini runuser -u tapgrid -- sh -c "cd /usr/lib/tapgrid && \
            python3 -m web.server --einrichten --ohne-tls --passwortdatei /var/lib/tapgrid/ERSTES_PASSWORT.txt" \
            >/dev/null
        cd /usr/lib/tapgrid && python3 -m zeit.zertifikat --ordner /etc/tapgrid/tls >/dev/null
        chmod 644 /etc/tapgrid/tls/ca.crt
        cp -f /etc/tapgrid/tls/ca.crt /etc/tapgrid/ca.crt
        if [ -d /etc/nginx/sites-enabled ]; then
            ln -sf /etc/nginx/sites-available/tapgrid /etc/nginx/sites-enabled/tapgrid
            # Standardseite von nginx belegt sonst Port 80 als default_server
            [ -L /etc/nginx/sites-enabled/default ] && rm -f /etc/nginx/sites-enabled/default
        fi
        if [ -d /run/systemd/system ]; then
            systemctl daemon-reload
            if [ "$NEU" = 1 ]; then systemctl enable tapgrid-web nginx >/dev/null 2>&1 || true; fi
            # tägliche Sicherung gehört zur Server-Rolle
            if systemctl is-enabled -q tapgrid-web; then
                systemctl enable --now tapgrid-sicherung.timer >/dev/null 2>&1 || true
            fi
            if systemctl is-enabled -q tapgrid-web; then systemctl restart tapgrid-web; fi
            nginx -t >/dev/null 2>&1 && systemctl reload-or-restart nginx || true
            # nginx kann direkt nach der eigenen Paketinstallation noch beim Starten sein: einmal nachfassen
            if systemctl is-enabled -q nginx 2>/dev/null && ! systemctl is-active -q nginx; then
                sleep 2; systemctl reset-failed nginx 2>/dev/null; systemctl restart nginx || true
            fi
            if systemctl is-enabled -q tapgrid-spiegel 2>/dev/null; then systemctl restart tapgrid-spiegel; fi
        fi
        IP=$(hostname -I 2>/dev/null | awk '{print $1}')
        echo "tapGrid läuft: https://${IP:-localhost}/   (Stammzertifikat: http://${IP:-localhost}/ca.crt)"
        if [ -f /var/lib/tapgrid/ERSTES_PASSWORT.txt ]; then
            echo "Erster Administrator: admin / $(sed -n 's/^Passwort.*: *//p' /var/lib/tapgrid/ERSTES_PASSWORT.txt)"
            echo "(steht in /var/lib/tapgrid/ERSTES_PASSWORT.txt – nach der ersten Anmeldung löschen)"
        fi
    elif [ -d /run/systemd/system ]; then
        systemctl daemon-reload
    fi
fi
''')
    skript(z, "prerm", r'''
if [ "$1" = remove ] && [ -d /run/systemd/system ]; then
    systemctl disable --now tapgrid-web tapgrid-spiegel tapgrid-sicherung.timer >/dev/null 2>&1 || true
fi
find /usr/lib/tapgrid -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
''')
    skript(z, "postrm", r'''
if [ "$1" = remove ] || [ "$1" = purge ]; then
    rm -f /etc/nginx/sites-enabled/tapgrid
    [ -d /run/systemd/system ] && systemctl daemon-reload || true
    [ -x /usr/sbin/nginx ] && /usr/sbin/nginx -t >/dev/null 2>&1 && systemctl reload nginx >/dev/null 2>&1 || true
fi
if [ "$1" = purge ]; then
    rm -rf /etc/tapgrid
    echo "Die Zeitdaten in /var/lib/tapgrid bleiben erhalten – bei Bedarf von Hand löschen."
fi
''')
    steuerdatei(z, {
        "Package": "tapgrid", "Architecture": "all",
        "Depends": "python3 (>= 3.9), python3-flask, python3-werkzeug, python3-waitress, python3-openpyxl, "
                   "python3-reportlab, python3-cryptography, nginx-light | nginx, adduser",
        "Recommends": "python3-pyqt6, python3-pyscard, pcscd, fonts-dejavu-core, chrony",
        "Suggests": "tapgrid-raspberry, python3-psycopg2, python3-pymysql",
        "Description": "Open-Source-Arbeitszeiterfassung mit RFID (Server und Terminal)\n"
                       " tapGrid: Stempeln mit RFID-Karte, Handy oder Weboberflaeche; Rollen fuer Mitarbeiter,\n"
                       " Personalabteilung und Administrator; Export CSV/Excel/PDF.\n"
                       " .\n"
                       " Nach der Installation laeuft die Weboberflaeche per HTTPS (nginx). Das Terminal\n"
                       " (tapgrid-terminal) arbeitet am PC mit USB-Lesern (Tastatur-Emulation oder PC/SC).",
    })
    return bauen(z, "tapgrid")


def paket_raspberry(bau: Path) -> Path:
    """Paket ``tapgrid-raspberry`` zusammenstellen: Terminal-, Puffer- und RTC-Dienste, Puffer-Einrichtung,
    chrony-Vorlage und die Abhängigkeiten für die Pi-Hardware.

    """
    z = bau / "tapgrid-raspberry"
    for u in ("tapgrid-terminal", "tapgrid-terminal-lcd", "tapgrid-puffer", "tapgrid-rtc"):
        unit(WURZEL / "systemd" / f"{u}.service", z / "lib" / "systemd" / "system" / f"{u}.service")
    sbin = z / "usr" / "sbin" / "tapgrid-puffer-einrichten"
    sbin.parent.mkdir(parents=True)
    sbin.write_text(f"#!/bin/sh\nexec /bin/bash {PROG}/tools/puffer_einrichten.sh \"$@\"\n")
    sbin.chmod(0o755)
    chrony = z / "usr" / "share" / "tapgrid-raspberry"
    chrony.mkdir(parents=True)
    for c in ("chrony-server.conf", "chrony-client.conf"):
        shutil.copy2(WURZEL / "systemd" / c, chrony / c)
    doku = z / "usr" / "share" / "doc" / "tapgrid-raspberry"
    doku.mkdir(parents=True)
    (doku / "copyright").write_text("tapGrid – Copyright (C) 2026 Taxis Instruments\nLizenz: GPL-3.0-or-later\n")
    (z / "DEBIAN").mkdir()
    skript(z, "postinst", r'''
if [ "$1" = configure ]; then
    for g in spi i2c gpio video render input tty; do
        getent group $g >/dev/null && adduser tapgrid $g >/dev/null 2>&1 || true
    done
    if grep -q '^leser *= *tastatur' /etc/tapgrid/config.ini 2>/dev/null; then
        sed -i 's/^leser *=.*/leser = rc522/' /etc/tapgrid/config.ini
    fi
    [ -d /run/systemd/system ] && systemctl daemon-reload || true
    for d in tapgrid-terminal tapgrid-terminal-lcd; do
        if [ -d /run/systemd/system ] && systemctl is-enabled -q $d 2>/dev/null; then systemctl restart $d || true; fi
    done
    echo "Raspberry-Teile installiert. SPI/I2C einschalten: sudo raspi-config nonint do_spi 0; do_i2c 0"
    echo "Rolle festlegen, z. B.: sudo tapgrid-rolle server-touch   (Übersicht: tapgrid-rolle)"
fi
''')
    skript(z, "prerm", r'''
if [ "$1" = remove ] && [ -d /run/systemd/system ]; then
    systemctl disable --now tapgrid-terminal tapgrid-terminal-lcd tapgrid-puffer tapgrid-rtc >/dev/null 2>&1 || true
fi
''')
    steuerdatei(z, {
        "Package": "tapgrid-raspberry", "Architecture": "all",
        "Depends": f"tapgrid (= {VERSION}), python3-spidev, python3-gpiozero, python3-smbus2 | python3-smbus, "
                   "python3-pyqt6, python3-pil, fonts-dejavu-core, i2c-tools",
        "Recommends": "chrony, util-linux-extra, python3-numpy",
        "Description": "tapGrid-Terminal am Raspberry Pi (RC522, LCD 1602, Touch ohne Desktop)\n"
                       " Dienste fuer das Touch-Terminal ohne Desktop, das LCD-1602-Terminal, die Echtzeituhr\n"
                       " DS3231 und den Offline-Puffer TGPUFFER der schreibgeschuetzten Client-Terminals.\n"
                       " Eingeschaltet wird mit: sudo tapgrid-rolle <server|server-touch|client-touch|...>",
    })
    return bauen(z, "tapgrid-raspberry")


def main():
    """Beide Pakete neu bauen (alte ``.deb`` in ``dist/pakete`` werden vorher gelöscht)."""
    bau = AUS / "bau"
    shutil.rmtree(bau, ignore_errors=True)
    AUS.mkdir(parents=True, exist_ok=True)
    for alt in AUS.glob("*.deb"):
        alt.unlink()
    for f in (paket_tapgrid(bau), paket_raspberry(bau)):
        print(f, f"({f.stat().st_size // 1024} KB)")
    shutil.rmtree(bau)


if __name__ == "__main__":
    os.umask(0o022)
    main()
