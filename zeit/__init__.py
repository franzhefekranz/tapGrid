# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Gemeinsame Module von tapGrid, ohne Oberfläche.

==================  ============================================================
``config``          ``config.ini`` lesen, Vorgaben, Pfade je Installation
``db``              SQLite-Schema, Migration, Einstellungen, Buchungslogik (stempeln)
``calc``            Tagesauswertung, Pausen nach ArbZG, Feiertage, Saldo, Urlaub
``i18n``            Texte aller Sprachen aus ``i18n/texte.csv``, Datums- und Zahlenformate
``kartennummer``    UIDs verschiedener Leser auf eine Schreibweise bringen
``mobil``           Handys koppeln, signierte Offline-Buchungen prüfen
``auftraege``       Aufträge, CSV-Import, Stundenzuordnung, Montageeinsätze
``spiegel``         Echtzeit-Spiegelung in PostgreSQL, MariaDB oder eine zweite SQLite-Datei
``zertifikat``      eigene CA und Server-Zertifikat für HTTPS
``rfid_mfrc522``    Treiber für den RC522 am Pi (SPI)
``hardware``        Summer und LEDs am Pi
``version``         Versionsnummer
==================  ============================================================
"""
