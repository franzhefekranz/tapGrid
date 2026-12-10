<p align="center"><img src="docs/tapgrid_logo.png" alt="tapGrid" width="260"></p>

# tapGrid – Open Source RFID Time Tracking

[![Anleitungen als PDF](https://github.com/franzhefekranz/tapGrid/actions/workflows/anleitungen-pdf.yml/badge.svg)](https://github.com/franzhefekranz/tapGrid/actions/workflows/anleitungen-pdf.yml)

**Website:** https://franzhefekranz.github.io/tapGrid/ (Deutsch) · https://franzhefekranz.github.io/tapGrid/en/ (English) · **Wiki:** https://github.com/franzhefekranz/tapGrid/wiki

Arbeitszeiterfassung mit Raspberry Pi und RFID: Stempelterminal (Karte vorhalten → automatisch Kommen/Gehen) mit Weboberfläche für Mitarbeiter, Mitarbeiter mit Selbsterfassung, Personalabteilung (HR) und Administrator.

**Aufbau:** Ein **Server-Pi** (Raspberry Pi 4 mit SSD über die GeeekPi-M.2-Platine, DS3231-RTC) hält die Datenbank, stellt die Weboberfläche per HTTPS (nginx) und eine API für die Terminals bereit und kann selbst ein Terminal sein. Beliebig viele **Client-Terminals** (Touch-Display oder LCD 1602) buchen per HTTPS beim Server. Ihre SD-Karte ist schreibgeschützt (Overlay-Dateisystem); fallen Netz oder Server aus, puffern sie Buchungen auf einem kleinen beschreibbaren Bereich `TGPUFFER` (Partition oder USB-Stick, übersteht auch einen Stromausfall) und reichen sie nach.


**Installation:** fertige Pakete unter [Releases](https://github.com/franzhefekranz/tapGrid/releases) – Windows-Installer und portable Version, deb für Linux-PCs und Raspberry Pi (`sudo apt install ./tapgrid_*.deb`). Am PC stempelt das Terminal mit USB-Lesern (13,56 MHz, Tastatur-Emulation oder PC/SC wie ACR122U); dieselben Karten gelten an allen Terminals. Siehe Einrichtungsanleitung, Kapitel 15.

**Mobil stempeln:** Außendienst, Homeoffice und Auslandsmontage stempeln mit dem Handy (Web-App, Android und iPhone, Knopf oder NFC-Tag). Die Buchungen werden signiert und verkettet auf dem Handy gespeichert und übertragen, sobald es wieder im Firmen-WLAN ist – der Server bleibt von außen unerreichbar. Unauffälliges gilt sofort und steht bei HR zur Stichprobe, Auffälliges (verstellte Uhr, Lücken …) zusätzlich in der Validierung. Gebucht wird in Ortszeit, gerechnet in UTC.

![Aufbau](docs/aufbau.png)

| Weboberfläche | Terminal (Touch) | Terminal (LCD 1602) |
| --- | --- | --- |
| ![Monatsansicht](docs/screenshot_zeiten.png) | ![Meldungen](docs/terminal_meldungen.png) | ![LCD](docs/lcd1602.png) |

```
tapgrid/
├── terminal/terminal.py      Vollbild-Terminal (PyQt6) für 800×480, optional + LCD
├── terminal/anzeige.py       Touch-Terminal ohne Desktop: Qt eglfs/linuxfb direkt aufs Display
├── terminal/headless.py      Terminal ohne Desktop mit LCD 1602 (auch Pi OS Lite)
├── terminal/kern.py          Backends: lokal (Server) / remote (Client, HTTPS, Offline-Puffer)
├── terminal/lcd1602.py       LCD 1602 über I²C (PCF8574)
├── web/app.py                Weboberfläche (Flask) + templates/ + static/
├── web/server.py             Server mit eingebautem HTTPS (Windows, portabel)
├── web/export.py             Export CSV / Excel / PDF-Nachweis
├── web/static/mobil.js       Handy-Web-App (offline, signiert, NFC)
├── zeit/mobil.py             Mobil stempeln: Koppeln, Prüfen, Übernehmen
├── zeit/db.py                Datenbank, Stempel-Logik
├── zeit/calc.py              Pausen, Feiertage, Soll/Ist, Saldo, Urlaub
├── zeit/rfid_mfrc522.py      RC522-Treiber (nur spidev, Pi 4 + Pi 5)
├── zeit/hardware.py          Summer + LEDs (gpiozero)
├── zeit/kartennummer.py      UID-Schreibweisen von USB-Lesern (dezimal, umgedreht)
├── zeit/zertifikat.py        CA und Server-Zertifikat ohne openssl
├── zeit/spiegel.py           Echtzeit-Spiegelung in PostgreSQL / MariaDB / SQLite-Datei
├── tools/init_db.py          Datenbank + ersten Admin anlegen
├── tools/zertifikat.sh       eigene CA + Server-Zertifikat für HTTPS
├── tests/test_alles.py       Tests ohne Hardware
├── tests/test_spiegel.py     Test der Spiegelung (SQLite; PostgreSQL mit PG_TEST=…)
├── systemd/                  Dienste, nginx-HTTPS, chrony (Server/Client)
├── pakete/                   deb-Pakete, Windows-Installer (PyInstaller + Inno Setup)
├── docs/                     Logo, Bilder für diese README
├── gehaeuse/                 Lasercut-Gehäuse (SVG + Generator)
└── schaltplan/               Fritzing (.fzz) + Übersichtsschaltplan
```

## Anleitungen / Guides

| Anleitung | Deutsch | English | Für |
| --- | --- | --- | --- |
| Bedienungsanleitung / User guide | [de/bedienungsanleitung.md](docs/anleitung/de/bedienungsanleitung.md) | [en/bedienungsanleitung.md](docs/anleitung/en/bedienungsanleitung.md) | Mitarbeiter, HR, Administrator |
| Einrichtungsanleitung / Setup guide | [de/einrichtungsanleitung.md](docs/anleitung/de/einrichtungsanleitung.md) | [en/einrichtungsanleitung.md](docs/anleitung/en/einrichtungsanleitung.md) | IT: Server, Terminals, Hardware |

Die PDFs aller Sprachen baut der Workflow **Anleitungen als PDF** (GitHub Actions) bei jeder Änderung unter `docs/anleitung/` oder `i18n/`. Herunterladen: Reiter **Actions** → letzter Lauf → Artifact **tapGrid-Anleitungen**. Bei einem Versions-Tag (`git tag v2.0 && git push --tags`) hängen sie zusätzlich am Release.

Lokal bauen (braucht `pandoc` und Chrome/Chromium):

```bash
python3 tools/anleitungen_pdf.py        # -> dist/anleitungen/*.pdf, alle Sprachen
```

## ESP32-Terminal (WLAN)

Günstiges Client-Terminal ohne Raspberry Pi: ESP32 DevKit, RC522, LCD 1602, LEDs und Summer, Firmware für die Arduino IDE in [`client_esp32/`](client_esp32/), Schaltplan `schaltplan/esp32_uebersicht.png`, Gehäuse `gehaeuse/gehaeuse_tapgrid_esp32.svg` (110 × 135 × 38 mm). Bucht wie die Pi-Clients per HTTPS mit Token und puffert bei Serverausfall im Flash. Einrichtung: Einrichtungsanleitung, Kapitel 12.

## Sprachen / Languages

Weboberfläche, Terminal, LCD, Exporte und Anleitungen gibt es auf Deutsch und Englisch. Alle Texte stehen als Excel-taugliche Tabellen (CSV, UTF-8, eine Spalte je Sprache) in `i18n/`. Eine neue Sprache ist eine neue Spalte:

```bash
python3 tools/sprachen.py neu fr "Français"      # Spalte anlegen
python3 tools/sprachen.py export fr              # uebersetzung/fr.xlsx -> bei DeepL/Google übersetzen lassen
python3 tools/sprachen.py import fr uebersetzung/fr_uebersetzt.xlsx
python3 tools/sprachen.py pruefen                # Platzhalter, LCD-Längen
python3 tools/sprachen.py anleitungen            # docs/anleitung/fr/
python3 tools/screenshots.py fr                  # Bilder der Anleitung in der neuen Sprache
python3 tools/website.py                         # Website (dist/website), auch per Workflow „Website“
python3 tools/wiki.py                            # Wiki (dist/wiki), auch per Workflow „Wiki“
```

Ausführlich: Einrichtungsanleitung, Kapitel 11 „Sprachen“.

## Hardware

| Teil | Hinweis |
|---|---|
| Raspberry Pi 4 (oder 5) | Raspberry Pi OS Lite (64-bit), ohne Desktop – auch mit Touch-Display; Desktop bei Bedarf per Remotedesktop (xrdp) |
| Waveshare 4.3inch DSI LCD | Bild über DSI-Kabel, 5 V/GND über Pogo-Pins bzw. Pin 2/6 |
| RC522 RFID-Modul 13,56 MHz | MIFARE-Karten/Schlüsselanhänger; **nur 3,3 V** |
| LED grün + rot 5 mm, 2× 330 Ω | Status |
| Aktiver Summer 5 V, BC547, 1 kΩ | Quittungston |
| optional: LCD 1602 mit I²C-Adapter (PCF8574) | statt oder zusätzlich zum Touch-Display, v. a. für Clients |
| Server: M.2-NVMe-SSD + GeeekPi-Adapterplatine (USB 3) | Datenbank und System auf SSD statt SD-Karte |
| Server: DS3231-RTC-Modul | richtige Uhrzeit auch ohne Internet, Zeitquelle für die Clients |

Verdrahtung: siehe `schaltplan/schaltplan_uebersicht.svg` (RC522: SDA→Pin 24, SCK→23, MOSI→19, MISO→21, RST→22, 3.3V→17, GND→20).

## Installation auf dem Pi

Raspberry Pi OS (Trixie oder Bookworm) installieren, SPI/I²C und Display einrichten (Einrichtungsanleitung, Kapitel 2–4). Dann die beiden deb-Pakete von [Releases](https://github.com/franzhefekranz/tapGrid/releases) installieren – das funktioniert unabhängig vom Benutzernamen; `apt` holt alle Abhängigkeiten selbst:

```bash
V=1.1.1
wget https://github.com/franzhefekranz/tapGrid/releases/download/v$V/tapgrid_${V}_all.deb \
     https://github.com/franzhefekranz/tapGrid/releases/download/v$V/tapgrid-raspberry_${V}_all.deb
sudo apt install ./tapgrid_${V}_all.deb ./tapgrid-raspberry_${V}_all.deb
sudo tapgrid-rolle server-touch      # bzw. server, server-lcd, client-touch, client-lcd
sudo cat /var/lib/tapgrid/ERSTES_PASSWORT.txt     # erster Administrator für https://<pi-ip>/
```

Programm in `/usr/lib/tapgrid`, Konfiguration in `/etc/tapgrid/config.ini`, Daten und nächtliche Sicherungen in `/var/lib/tapgrid`. Leser testen: `sudo systemctl stop tapgrid-terminal && sudo tapgrid-lesertest`.

Das Touch-Terminal läuft ohne Desktop: Qt zeichnet direkt auf das Display (`eglfs`, ohne Grafiktreiber `linuxfb`), Bild und Touch drehen mit `drehung = 180` in der `config.ini`. 5× in die linke obere Ecke tippen startet es neu; anhalten mit `sudo systemctl stop tapgrid-terminal`.

Zum Entwickeln läuft tapGrid auch direkt aus dem geklonten Repository (Einrichtungsanleitung 5.8).

## Bedienung

**Terminal:** Karte vor das Kartensymbol halten. Erste Buchung = Kommen (grün, 1 Piep), nächste = Gehen (orange, 2 Piep). Die gleiche Karte wird innerhalb von 60 s nicht nochmal gebucht. Unbekannte Karten werden mit UID angezeigt und in der Weboberfläche unter **Karten** zur Zuordnung gelistet. Ein „Kommen“ ohne „Gehen“, das älter als 16 h ist, gilt als vergessen – die nächste Buchung ist dann wieder „Kommen“ und der Tag wird als unvollständig markiert.

**Rollen in der Weboberfläche**

| Funktion | Mitarbeiter | HR | Admin |
|---|:-:|:-:|:-:|
| Eigene Zeiten, Tages-/Wochen-/Monatssummen, Saldo, Resturlaub | ✓ | ✓ | ✓ |
| Export eigener Zeiten (PDF-Nachweis, Excel, CSV) | ✓ | ✓ | ✓ |
| Korrektur- und Urlaubsanträge stellen | ✓ | ✓ | ✓ |
| Eigene Zeiten direkt eingeben (nur Rolle „Selbsterfassung“, ab HR für sich selbst) | | ✓ | ✓ |
| Selbst erfasste Zeiten validieren / ablehnen (nie die eigenen) | | ✓ | ✓ |
| Client-Terminals anlegen, sperren, Token erneuern | | | ✓ |
| Zeiten aller Mitarbeiter sehen + Sammelexport | | ✓ | ✓ |
| Anwesenheitsliste | | ✓ | ✓ |
| Mitarbeiter anlegen/bearbeiten, Karten zuordnen | | ✓ (keine Admins) | ✓ |
| Buchungen korrigieren (mit Pflicht-Begründung), Abwesenheiten | | ✓ | ✓ |
| Anträge genehmigen/ablehnen (nicht die eigenen) | | ✓ | ✓ |
| Feiertage pflegen | | ✓ | ✓ |
| Rollen HR/Admin vergeben, Admins bearbeiten, Mitarbeiter deaktivieren | | | ✓ |
| Einstellungen (Firma, Bundesland, Pausenabzug), Protokoll, Backup | | | ✓ |

**Berechnung**
- Tagessoll = Wochenstunden ÷ Anzahl Arbeitstage; Feiertage (nach Bundesland, automatisch) haben Soll 0.
- Pausen: Lücken zwischen Gehen und Kommen zählen als Pause. Fehlt bis zur gesetzlichen Pause (§ 4 ArbZG: > 6 h → 30 min, > 9 h → 45 min) noch etwas, wird die Differenz automatisch abgezogen (abschaltbar).
- Urlaub, Krank, Sonderurlaub, Schule/Fortbildung werden mit dem Tagessoll gutgeschrieben; „Gleitzeit“ reduziert den Saldo.
- Saldo = Übertrag + Summe aller Tagesdifferenzen seit Eintritt.
- Korrekturen überschreiben nichts: Originale bleiben als „ersetzt/gelöscht“ sichtbar, jede Änderung landet im Protokoll.

## Server, Clients, HTTPS (Kurzfassung)

- **Server** (Pi 4 mit SSD und DS3231, oder Windows-/Linux-PC): Datenbank, Weboberfläche hinter nginx/HTTPS, eigene CA (legt das Paket an). Rolle `server`, `server-touch` oder `server-lcd`.
- **Client** (Pi mit Touch-Display oder LCD 1602, ESP32, PC mit USB-Leser): `sudo tapgrid-rolle client-lcd`, Terminal in der Weboberfläche anlegen, Token in `/etc/tapgrid/config.ini`, Stammzertifikat von `http://<server>/ca.crt` nach `/etc/tapgrid/ca.crt`.
- Fällt der Server aus, puffern die Clients (auch über Stromausfälle, Bereich `TGPUFFER`) und reichen nach; die SD-Karte der Clients ist schreibgeschützt.

Neue Rolle **„Mitarbeiter mit Selbsterfassung“**: Menü **Erfassen** – eigene Buchungen direkt eingeben (auch „Jetzt Kommen/Gehen“ im Browser). Die Einträge zählen sofort, sind aber bis zur Validierung durch HR unter **Validierung** markiert und im Export mit „?“ bzw. „nicht validiert“ gekennzeichnet.

## Spiegelung in eine externe Datenbank

Der Server arbeitet immer mit seiner lokalen SQLite-Datenbank (schnell, unabhängig vom Netz). Mit `[spiegel] aktiv = ja` überträgt der Dienst `tapgrid-spiegel` jede Änderung in etwa einer Sekunde in eine externe Datenbank (PostgreSQL, MariaDB/MySQL oder eine SQLite-Datei z. B. auf einem NAS). Trigger in SQLite protokollieren jede Änderung in `sync_outbox`, auch wenn die externe Datenbank oder der Dienst gerade nicht läuft; nachgeholt wird automatisch. Passwort-Hashes, Terminal-Token und der Sitzungsschlüssel werden nicht übertragen. Die externe Datenbank ist eine Kopie zum Auswerten oder Sichern: Änderungen dort fließen nicht zurück.

```bash
sudo apt install python3-psycopg2        # bzw. python3-pymysql für MariaDB
sudo nano /etc/tapgrid/config.ini       # [spiegel] aktiv = ja, typ, host, benutzer, passwort
sudo -u tapgrid tapgrid-spiegel --voll   # erste Übertragung prüfen
sudo systemctl enable --now tapgrid-spiegel
```
Getestet mit PostgreSQL 16 und SQLite; MariaDB ist implementiert, aber nicht gegen einen echten Server getestet.

## PC als Server oder Terminal (Windows, Linux)

Server und Terminals müssen keine Raspberry Pis sein: Ein Windows- oder Linux-PC kann Server sein (Installer bzw. deb-Paket, startet als Dienst, nächtliche Datensicherung), als Stempelstation mit USB-Leser dienen oder beides. Pi-, ESP32-, PC-Terminals und Handys lassen sich beliebig mischen. Einzelheiten in der Einrichtungsanleitung, Kapitel 10 und 15.

## Gehäuse

`gehaeuse/gehaeuse_tapgrid_lcd.svg` – Variante für LCD 1602 (110 × 135 × 44 mm, Pi auf der Rückwand): `python3 gehaeuse.py --variante lcd`.

Gravur auf der Front: Kartensymbol, „KARTE HIER VORHALTEN“, das tapGrid-Logo (Bildmarke mit Namen, ohne Unterzeile) mittig zwischen den LEDs, klein oben rechts das Zeichen TI von Taxis Instruments. Alle Texte sind als Flächen (Pfade) angelegt, damit Buchstaben wie O oder A ihre Löcher behalten. Farben in den SVG-Dateien: rot = schneiden, blau = gravieren, grau = gravieren mit wenig Leistung (das i im Zeichen TI), schwarz = das T mit voller Leistung. Grau zuerst lasern. Englische Gravurtexte: `python3 gehaeuse.py --sprache en` (→ `gehaeuse_tapgrid_en.svg`, `gehaeuse_tapgrid_lcd_en.svg`).

`gehaeuse/gehaeuse_tapgrid.svg` – 2 mm Sperrholz, Fingerzinken mit Presspassung, außen 128 × 150 × 50 mm, rot = schneiden, blau = gravieren.
`gehaeuse/gehaeuse_tapgrid_versatz0.075.svg` – dieselben Teile, Konturen je Seite um 0,075 mm (= 0,15 mm gesamt) versetzt.
Nimm die erste Datei, wenn deine Lasersoftware die Kerf-Kompensation macht; sonst die zweite. Andere Werte: `python3 gehaeuse.py --offset 0.1`.
3 mm Sperrholz: Dateien mit `_3mm` (`python3 gehaeuse.py --variante lcd --material 3`); gleiche Innenmaße, außen je Richtung 2 mm größer. Der RC522 liest durch 3 mm genauso.

Teile: Front (Displayfenster, Kartensymbol, 2 LED-Löcher), Rückwand (2 Schlüssellöcher für Wandmontage, Langlöcher für M2,5-Abstandsbolzen zum Pi, Lüftung), Deckel (Lüftungslöcher), Boden (Lüftung und Kabelöffnung, durch die USB-C- und Netzwerkstecker passen), Kabelblende (wird mit 2× M3 unter den Boden geschraubt, Schlitze für USB- und Netzwerkkabel), 2 Seiten, Displayrahmen und RFID-Rahmen.

**3D-Druck:** `gehaeuse/3d/` – Gehäuse aus einem Stück (Front nach unten drucken) und Deckel mit vier Rastzungen, die in Fenster der Seitenwände einschnappen; gleiche Maße, Ausschnitte und Gravur (0,6 mm vertieft) wie die Laserfassung, je Variante `dsi`, `lcd`, `esp32` und Sprache. STL in `gehaeuse/3d/stl/`, OpenSCAD-Quellen `gehaeuse/3d/*.scad`, erzeugt mit `python3 gehaeuse/gehaeuse3d.py`. PETG empfohlen.


Aufbau:
1. Display in den Displayrahmen legen, Rahmen so hinter die Front leimen, dass die aktive Fläche im Fenster sitzt.
2. RFID-Rahmen hinter das Kartensymbol leimen, RC522 mit der glatten Rückseite nach vorne, Stiftleiste (abgewinkelt, auf der Bauteilseite) nach rechts zu den Funkwellen, damit die Antenne hinter dem Kartensymbol liegt (Heißkleber/Klebepad). Lesen durch 2 mm Holz funktioniert; der Treiber stellt die maximale Empfangsverstärkung ein.
3. Pi mit Abstandsbolzen am Display befestigen; die Rückwand wird über die Langlöcher mit M2,5-Schrauben an die hinteren Abstandsbolzen geschraubt.
4. LEDs von innen in die Front drücken.

**Vor dem Lasern im Generator prüfen:** `DISP_W/DISP_H` (Glasmaß, Waveshare gibt je nach Version 106,1 × 67,8 oder 112,4 × 75,1 mm an), `AKTIV_DX/DY` (falls die sichtbare Fläche nicht mittig sitzt), `INNEN_TIEFE` (Höhe deines Stapels Display + Pi) und `PI_DX/DY` (Lage des Pi hinter dem Display).

## Fritzing

`schaltplan/tapgrid.fzz` öffnet in Fritzing mit Breadboard- und Schaltplanansicht. Alle Bauteile sind eingebettet (eigene, vereinfachte Teile), Leitungen sind gezogen. In der Leiterplattenansicht stehen nur Luftlinien. Wenn du lieber die Fritzing-Originalteile nutzt, ist `schaltplan_uebersicht.svg` die Vorlage zum Nachbauen. Neu erzeugen: `python3 fritzing_erzeugen.py`.
KiCad-Schaltpläne (Pi, ESP32, ESP32-C3, je mit LCD 1602 bzw. Touch und mit Farbdisplay ST7789, deutsch und englisch): `schaltplan/kicad/`, als PDF in `schaltplan/kicad/export/tapGrid_Schaltplaene_de.pdf` bzw. `tapGrid_schematics_en.pdf`; erzeugt mit `python3 schaltplan/kicad/kicad_erzeugen.py`, geprüft per KiCad-ERC im Workflow.

## Entwicklung / Development

Aufbau, Datenfluss, Datenmodell, Schnittstellen und Konventionen: [docs/ENTWICKLER.md](docs/ENTWICKLER.md). Der Quellcode (Python und ESP32-Firmware) ist durchgehend mit Docstrings bzw. Kommentaren dokumentiert.

## Testen am PC

```bash
python3 tests/test_alles.py
printf "[allgemein]\ndatenbank=/tmp/z.db\n[web]\nhttps=nein\n[terminal]\nleser=tastatur\nvollbild=nein\nmauszeiger=ja\n" > /tmp/z.ini
ZEIT_CONFIG=/tmp/z.ini python3 tools/init_db.py --admin admin --passwort admin1234 --demo
ZEIT_CONFIG=/tmp/z.ini python3 -m web.app          # http://localhost:8080
ZEIT_CONFIG=/tmp/z.ini python3 -m terminal.terminal  # UID 04A1B2C3 tippen + Enter
```

## Datenschutz / Recht (kurz)

HTTPS ist Standard (`[web] https = ja`, nginx mit eigenem Zertifikat). Den Port 443 nicht ins Internet freigeben, Zugriff von außen per VPN.


Arbeitszeiterfassung ist mitbestimmungspflichtig, wenn es einen Betriebsrat gibt. Mitarbeiter sind zu informieren (Art. 13 DSGVO). Nachweise sind mindestens 2 Jahre aufzubewahren; deshalb deaktiviert „Löschen“ nur den Mitarbeiter und gibt die Karte frei. Das ist keine Rechtsberatung.

## Lizenz

tapGrid ist freie Software unter der **GNU General Public License Version 3** (GPL-3.0-or-later), siehe [LICENSE](LICENSE). Sie dürfen das Programm nutzen, verändern und weitergeben; veränderte Versionen müssen ebenfalls unter der GPL mit Quellcode weitergegeben werden. Es gibt keine Gewährleistung.

Copyright (C) 2026 Taxis Instruments

<p align="center"><a href="https://github.com/franzhefekranz"><img src="docs/taxis_instruments_logo.svg" alt="Taxis Instruments" width="180"></a><br>
tapGrid ist ein Projekt von Taxis Instruments – wie auch der <a href="https://github.com/franzhefekranz/PLC_Logger">PLC_Logger</a>.</p>
