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

// ---- Board: ESP32 DevKit (Standard) oder ESP32-C3 Super Mini – bei C3 die nächste Zeile aktivieren
// #define BOARD_C3_SUPERMINI

// ---- Anzeige: LCD 1602 mit I²C-Adapter (Standard) oder Farbdisplay ST7789 (z. B. 1,69" 240 × 280,
// SPI, ohne Touch) – für ST7789 die nächste Zeile aktivieren. Das Display hängt mit eigenem CS am
// SPI-Bus des RC522 (SCL = SCK, SDA = MOSI). Bibliotheken: „Adafruit ST7735 and ST7789 Library“
// und „Adafruit GFX Library“.
// #define ANZEIGE_ST7789
#define TFT_BREITE   240
#define TFT_HOEHE    280
#define TFT_DREHUNG    0      // 0 = hochkant, 1 = quer, 2 = hochkant gedreht, 3 = quer gedreht

#ifdef BOARD_C3_SUPERMINI
// ESP32-C3 Super Mini (Arduino IDE: Board „ESP32C3 Dev Module“, „USB CDC On Boot: Enabled“).
// Frei bleiben GPIO2 (Boot-Pin) sowie 20/21 (UART; Pin 21 liegt am Quarz und stört sonst das WLAN).
#define PIN_RC522_SS    7     // SDA/CS
#define PIN_RC522_RST  10
#define PIN_SPI_SCK     4
#define PIN_SPI_MISO    5
#define PIN_SPI_MOSI    6
#define PIN_I2C_SDA     8     // Boot-Pin: die I²C-Pull-ups halten ihn beim Start auf high
#define PIN_I2C_SCL     9     // Boot-Taste, ebenso
#define PIN_LED_GRUEN   0
#define PIN_LED_ROT     1
#define PIN_SUMMER      3
// ST7789 statt LCD: die I²C-Pins 8/9 werden frei und übernehmen CS und DC. RES des Displays an 3,3 V
// (oder an EN), BLK an 3,3 V – für eigene Reset-/Licht-Pins sind am C3 keine Pins mehr frei.
#define PIN_TFT_CS      9     // Boot-Taste: der Pull-up des Boards hält CS beim Start auf high
#define PIN_TFT_DC      8
#define PIN_TFT_RST    -1
#define PIN_TFT_BL     -1
// Viele Super-Mini-Boards haben eine schwache Antenne und verlieren bei voller Sendeleistung das WLAN.
// 8,5 dBm ist der übliche stabile Wert; bei gutem Empfang auch WIFI_POWER_11dBm oder höher.
#define WLAN_SENDELEISTUNG  WIFI_POWER_8_5dBm
#else
// ESP32 DevKit (siehe Schaltplan)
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
#define PIN_TFT_CS     13     // nur mit ANZEIGE_ST7789
#define PIN_TFT_DC      4
#define PIN_TFT_RST    16
#define PIN_TFT_BL     17     // -1 = Hintergrundlicht fest an 3,3 V
#endif
#define LCD_ADRESSE  0x27     // 0x3F bei manchen Adaptern (Serieller Monitor zeigt den I²C-Scan)
