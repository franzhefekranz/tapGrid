// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
//
// Einstellungen des ESP32-Terminals. Diese Datei nach config.h kopieren und anpassen.
// config.h enthält WLAN-Passwort und Token – nicht weitergeben (steht in .gitignore).
#pragma once

// ---- WLAN
#define WLAN_SSID      "MeinWLAN"
#define WLAN_PASSWORT  "geheim"

// ---- Server: Adresse wie im Zertifikat (feste IP empfohlen, .local-Namen löst der ESP32 nicht auf)
#define SERVER_URL     "https://192.168.178.50"
#define NTP_SERVER     "192.168.178.50"          // der tapGrid-Server liefert die Zeit (chrony)
#define ZEITZONE       "CET-1CEST,M3.5.0,M10.5.0/3"   // POSIX-TZ: Mitteleuropa mit Sommerzeit

// ---- Token aus der Weboberfläche (Terminals -> Anlegen)
#define TOKEN          "hier-das-token-einfuegen"
#define TERMINAL_NAME  "ESP32 Werkstatt"         // nur für die Anzeige / Info am Server

// ---- Sprache: leer = Standardsprache des Servers, sonst z. B. "de" oder "en"
#define SPRACHE        ""

// ---- Inhalt von /etc/tapgrid/tls/ca.crt des Servers (komplett, mit BEGIN/END-Zeilen)
static const char CA_ZERTIFIKAT[] = R"PEM(
-----BEGIN CERTIFICATE-----
...hier den Inhalt von ca.crt einfügen...
-----END CERTIFICATE-----
)PEM";

// ---- Pins (ESP32 DevKit, siehe Schaltplan)
#define PIN_RC522_SS    5     // SDA/CS
#define PIN_RC522_RST  27
#define PIN_SPI_SCK    18
#define PIN_SPI_MISO   19
#define PIN_SPI_MOSI   23
#define PIN_I2C_SDA    21
#define PIN_I2C_SCL    22
#define PIN_LED_GRUEN  25
#define PIN_LED_ROT    26
#define PIN_SUMMER     33
#define LCD_ADRESSE  0x27     // 0x3F bei manchen Adaptern (Serieller Monitor zeigt den I²C-Scan)
