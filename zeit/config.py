# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Konfiguration aus ``config.ini``.

Die Datei wird über die eingebauten Vorgaben (``DEFAULTS``) gelegt: Fehlt ein Schlüssel in der
Datei, gilt die Vorgabe. Dadurch funktionieren alte ``config.ini``-Dateien nach Updates weiter, und
neue Optionen brauchen keine Migration.

Wo die Datei liegt, hängt von der Installation ab:

=====================  ==============================================================
deb-Paket (Pi, Linux)  ``/etc/tapgrid/config.ini`` (über ``ZEIT_CONFIG`` im Dienst gesetzt)
Quellcode              ``config.ini`` im Programmordner
Windows-Installer      ``C:\\ProgramData\\tapGrid\\config.ini``
Windows portabel       neben der EXE, wenn dort ``portabel.txt`` liegt (USB-Stick)
=====================  ==============================================================

Die Umgebungsvariable ``ZEIT_CONFIG`` überschreibt den Pfad immer (Tests, mehrere Instanzen).

Abschnitte: ``[allgemein]`` Modus und Datenbank, ``[client]`` Verbindung eines Terminals zum
Server, ``[terminal]`` Leser und Anzeige, ``[web]`` Weboberfläche, ``[server]`` eingebauter
HTTPS-Server (Windows), ``[spiegel]`` externe Datenbank, ``[hardware]`` GPIO- und SPI-Belegung.
Die Bedeutung jedes Schlüssels steht als Kommentar in ``DEFAULTS``.
"""
import configparser
import os
from pathlib import Path

import sys

GEFROREN = getattr(sys, "frozen", False)          # Windows-Programm (PyInstaller)
# BASE_DIR: Programmdateien (Vorlagen, Texte); KONFIG_DIR: config.ini, Datenbank, Zertifikate
BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
if GEFROREN:
    _exe = Path(sys.executable).resolve().parent
    # portabel: Datei portabel.txt neben der EXE -> alles im Programmordner (z. B. USB-Stick)
    PORTABEL = (_exe / "portabel.txt").exists()
    KONFIG_DIR = _exe if PORTABEL else Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "tapGrid"
else:
    PORTABEL = False
    KONFIG_DIR = BASE_DIR
CONFIG_FILE = Path(os.environ.get("ZEIT_CONFIG", KONFIG_DIR / "config.ini"))
LINUX = sys.platform.startswith("linux")

DEFAULTS = {
    "allgemein": {
        "modus": "server",          # server (Datenbank + Web) | client (Terminal ohne eigene Daten)
        "datenbank": str(KONFIG_DIR / "daten" / "tapgrid.db"),
    },
    "client": {
        "server_url": "https://tapgrid.local",
        "token": "",
        "ca_datei": str(KONFIG_DIR / "ca.crt"),   # Stammzertifikat des Servers (HTTPS prüfen)
        "timeout_sekunden": "4",
        # Bereich TGPUFFER; fehlt er: RAM (/dev/shm). Windows/PC: Datei im Konfigurationsordner
        "puffer": "/var/lib/tgpuffer/puffer.jsonl" if LINUX else str(KONFIG_DIR / "puffer.jsonl"),
    },
    "terminal": {
        "name": "Terminal 1",
        "leser": "rc522",          # rc522 (SPI am Pi) | pcsc (USB, z. B. ACR122U) | tastatur (USB-Tastatur-Emulation) | keiner
        "uid_format": "auto",      # auto | hex | hex_umgekehrt | dez | dez_umgekehrt (siehe zeit/kartennummer.py)
        "pcsc_leser": "",          # Teil des Lesernamens, leer = erster PC/SC-Leser
        "ueber_api": "nein",       # ja = auch auf dem Server über [client] (HTTPS, Token) buchen statt direkt
        "anzeige": "dsi",          # dsi (Touch, PyQt6) | lcd1602 | st7789 (beide ohne Desktop, terminal.headless)
        "sprache": "",             # leer = Standardsprache des Servers, sonst z. B. de, en (Spalte in i18n/texte.csv)
        "lcd": "nein",             # bei anzeige=dsi zusätzlich ein LCD 1602 ansteuern
        "lcd_bus": "1",
        "lcd_adresse": "0x27",
        "vollbild": "ja",
        "sperrzeit_sekunden": "60",  # gleiche Karte innerhalb dieser Zeit ignorieren
        "anzeige_sekunden": "5",
        "mauszeiger": "nein",
        "drehung": "0",            # Touch-Display ohne Desktop: 0 | 90 | 180 | 270 (Bild und Touch)
    },
    "web": {
        "host": "0.0.0.0",
        "port": "8080",
        "secret_key": "",
        "session_minuten": "30",
        "https": "ja",             # hinter nginx mit TLS: sichere Cookies, echte Client-IP
    },
    "server": {                     # eingebauter HTTPS-Server (Windows, portabel; unter Linux nginx)
        "https_port": "443",
        "http_port": "80",          # liefert nur ca.crt aus und leitet sonst auf https um; 0 = aus
        "tls_ordner": str(KONFIG_DIR / "tls"),
        "name": "",                 # Rechnername im Zertifikat, leer = automatisch
    },
    "spiegel": {
        "aktiv": "nein",
        "typ": "postgresql",       # postgresql | mariadb | sqlite
        "host": "",
        "port": "",
        "datenbank": "tapgrid",
        "schema": "",
        "benutzer": "",
        "passwort": "",
        "ssl": "prefer",
        "datei": "",               # nur typ = sqlite, z. B. /mnt/nas/tapgrid_spiegel.db
        "intervall_ms": "1000",
    },
    "hardware": {
        "spi_bus": "0",
        "spi_device": "0",
        "rst_gpio": "25",
        "summer_gpio": "18",
        "led_gruen_gpio": "23",
        "led_rot_gpio": "24",
        # Farbdisplay ST7789 (anzeige = st7789) an SPI0 CE1, siehe terminal/st7789.py
        "tft_spi_device": "1",
        "tft_dc_gpio": "27",
        "tft_rst_gpio": "22",
        "tft_bl_gpio": "13",       # leer = Hintergrundlicht fest an 3,3 V
        "tft_breite": "240",
        "tft_hoehe": "280",
        "tft_x_versatz": "0",      # Lage des Panels im Bildspeicher (1,69": 0/20, 1,3" 240×240: 0/0)
        "tft_y_versatz": "20",
    },
}


def vorlage_anlegen(ziel: Path = None):
    """Kommentierte ``config.ini`` für den PC (Windows-Installer, portabel) anlegen, falls noch keine da ist.

    Die Vorlage ``pakete/config_vorlage.ini`` enthält Platzhalter wie ``{DATENBANK}``, die hier durch
    die Pfade dieser Installation ersetzt werden. Gibt ``True`` zurück, wenn eine Datei angelegt wurde.
    """
    ziel = Path(ziel or CONFIG_FILE)
    vorlage = BASE_DIR / "pakete" / "config_vorlage.ini"
    if ziel.exists() or not vorlage.exists():
        return False
    import socket
    werte = {"DATENBANK": KONFIG_DIR / "daten" / "tapgrid.db", "CA": KONFIG_DIR / "ca.crt",
             "PUFFER": KONFIG_DIR / "puffer.jsonl", "TLS": KONFIG_DIR / "tls", "LESER": "tastatur",
             "VOLLBILD": "nein", "TERMINALNAME": socket.gethostname() or "PC"}
    text = vorlage.read_text(encoding="utf-8")
    for k, v in werte.items():
        text = text.replace("{" + k + "}", str(v))
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(text, encoding="utf-8")
    return True


def load() -> configparser.ConfigParser:
    """``config.ini`` lesen und mit den Vorgaben zusammenführen; liefert einen ``ConfigParser``.

    Wird bei Bedarf mehrfach aufgerufen (billig, die Datei ist klein) – so wirken Änderungen nach
    einem Neustart des jeweiligen Dienstes ohne Zwischenspeicher. Kommentare dürfen mit ``#`` oder
    ``;`` auch am Zeilenende stehen. Im Windows-Programm wird beim ersten Start die Vorlage angelegt.
    """
    if GEFROREN and "ZEIT_CONFIG" not in os.environ:
        try:
            vorlage_anlegen()
        except OSError:
            pass
    # Kommentare auch am Zeilenende („leser = pcsc   # USB“), wie in den Anleitungen gezeigt
    cfg = configparser.ConfigParser(inline_comment_prefixes=("#", ";"))
    cfg.read_dict(DEFAULTS)
    if CONFIG_FILE.exists():
        cfg.read(CONFIG_FILE, encoding="utf-8")
    return cfg


def ja(value: str) -> bool:
    """Wahrheitswert aus einem Konfigurationstext: ``ja``, ``yes``, ``true``, ``on`` und ``1`` gelten als ja, alles
    andere als nein.

    """
    return str(value).strip().lower() in ("1", "ja", "yes", "true", "on")
