# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Konfiguration aus config.ini (Abschnitte [allgemein], [terminal], [web], [hardware])."""
import configparser
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_FILE = Path(os.environ.get("ZEIT_CONFIG", BASE_DIR / "config.ini"))

DEFAULTS = {
    "allgemein": {
        "modus": "server",          # server (Datenbank + Web) | client (Terminal ohne eigene Daten)
        "datenbank": str(BASE_DIR / "daten" / "tapgrid.db"),
    },
    "client": {
        "server_url": "https://tapgrid.local",
        "token": "",
        "ca_datei": str(BASE_DIR / "ca.crt"),   # Stammzertifikat des Servers (HTTPS prüfen)
        "timeout_sekunden": "4",
        "puffer": "/var/lib/tgpuffer/puffer.jsonl",   # Bereich TGPUFFER; fehlt er: RAM (/dev/shm)
    },
    "terminal": {
        "name": "Terminal 1",
        "leser": "rc522",          # rc522 | tastatur | keiner
        "anzeige": "dsi",          # dsi (Touch, PyQt6) | lcd1602 (ohne Desktop, terminal.headless)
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
    },
}


def load() -> configparser.ConfigParser:
    cfg = configparser.ConfigParser()
    cfg.read_dict(DEFAULTS)
    if CONFIG_FILE.exists():
        cfg.read(CONFIG_FILE, encoding="utf-8")
    return cfg


def ja(value: str) -> bool:
    return str(value).strip().lower() in ("1", "ja", "yes", "true", "on")
