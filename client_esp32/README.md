# tapGrid – ESP32-Terminal (WLAN)

**Deutsch:** Client-Terminal mit ESP32, RC522 und LCD 1602. Bucht per HTTPS mit eigenem Token beim tapGrid-Server und puffert bei Serverausfall bis zu 300 Buchungen im Flash. Anleitung: Einrichtungsanleitung, Kapitel 12.

**English:** Client terminal with ESP32, RC522 and LCD 1602. Records entries on the tapGrid server via HTTPS with its own token and buffers up to 300 entries in flash if the server is down. Guide: setup guide, chapter 12.

| Datei / File | |
| --- | --- |
| `tapgrid_esp32/tapgrid_esp32.ino` | Firmware (Arduino IDE, Board „ESP32 Dev Module“, esp32 ≥ 3.0) |
| `tapgrid_esp32/config.example.h` | → `config.h` kopieren und ausfüllen / copy to `config.h` and fill in (WLAN, Server-IP, Token, `ca.crt`) |
| `tapgrid_esp32/texte.h` | LCD-Texte aller Sprachen, erzeugt mit / generated with `python3 tools/esp32_texte.py` |
| `../schaltplan/esp32_uebersicht.png` | Schaltplan / circuit diagram |
| `../gehaeuse/gehaeuse_tapgrid_esp32.svg` | Gehäuse / enclosure 110 × 135 × 38 mm (`_en`: englische Gravur / English engraving) |

Bibliotheken / libraries: **MFRC522**, **LiquidCrystal I2C** (Frank de Brabander).

| Pin | ESP32 |
| --- | --- |
| RC522 SDA/CS, SCK, MOSI, MISO, RST | GPIO5, 18, 23, 19, 27 (3V3!) |
| LCD SDA, SCL | GPIO21, 22 (Pegelwandler / level shifter), VCC an / to VIN 5 V |
| LED grün / green, rot / red | GPIO25, GPIO26 (je / each 330 Ω) |
| Summer / buzzer | GPIO33 → 1 kΩ → BC547 |
