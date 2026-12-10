# tapGrid – Dokumentation für Entwickler

Diese Seite beschreibt, wie tapGrid innen aufgebaut ist: welche Teile es gibt, wie eine Buchung durch das System läuft, wie die Daten gespeichert sind und wo man etwas ändert. Die Einzelheiten stehen als Docstrings bzw. Kommentare direkt im Quellcode; diese Seite ist der Wegweiser dorthin.

Für die Einrichtung und Bedienung gibt es die Anleitungen unter `docs/anleitung/`.

## 1. Überblick

![Aufbau von tapGrid](anleitung/bilder/de/e_aufbau.png)

tapGrid besteht aus genau einem **Server** und beliebig vielen Stellen, an denen gestempelt wird:

| Teil | Sprache | Ort im Repository | läuft auf |
| --- | --- | --- | --- |
| Server: Datenbank, Weboberfläche, API | Python 3 (Flask) | `zeit/`, `web/` | Raspberry Pi, Linux- oder Windows-PC |
| Terminal mit Touch-Display | Python 3 (PyQt6) | `terminal/terminal.py` | Pi (ohne Desktop), PC |
| Terminal mit LCD 1602 oder Farbdisplay | Python 3 | `terminal/headless.py` | Pi, auch Zero 2 W |
| Terminal mit ESP32 | C++ (Arduino) | `client_esp32/` | ESP32 DevKit, ESP32-C3 Super Mini |
| Handy-App | JavaScript (Web-App) | `web/static/mobil.js`, `web/templates/mobil.html` | Browser des Handys |
| Spiegel-Dienst | Python 3 | `zeit/spiegel.py` | Server |

Grundregeln, die sich durch den ganzen Code ziehen:

- **Eine Datenbank, eine Wahrheit.** Nur der Server schreibt in die Datenbank. Terminals und Handys kennen keine Mitarbeiter; sie melden „Karte X um Zeit Y“, und der Server entscheidet, ob das ein Kommen oder ein Gehen ist.
- **Nichts geht verloren.** Ist der Server nicht erreichbar, puffern Terminals und Handys und reichen später nach. Der Server erkennt doppelte Lieferungen.
- **Nichts wird überschrieben.** Korrekturen erzeugen neue Buchungen; das Original wird nur als gelöscht markiert. Jede Änderung steht im Protokoll (`audit`).
- **Alle Texte kommen aus `i18n/texte.csv`.** Im Code steht kein angezeigter Text, sondern `t("schluessel")`.

## 2. Verzeichnisse

```
zeit/            gemeinsame Module ohne Oberfläche (siehe zeit/__init__.py)
  config.py        config.ini lesen, Vorgaben, Pfade je Installation
  db.py            Schema, Migration, Einstellungen, stempeln()  ← Herzstück
  calc.py          Tagesauswertung, Pausen (ArbZG), Feiertage, Saldo, Urlaub
  i18n.py          Texte und Formate aller Sprachen
  kartennummer.py  UIDs verschiedener Leser vereinheitlichen
  mobil.py         Handys koppeln, signierte Buchungen prüfen
  auftraege.py     Aufträge, CSV-Import, Stundenzuordnung, Montageeinsätze
  spiegel.py       Echtzeit-Kopie in PostgreSQL/MariaDB/SQLite
  zertifikat.py    eigene CA und Server-Zertifikat
  rfid_mfrc522.py  RC522-Treiber (SPI)
  hardware.py      Summer und LEDs
web/
  app.py           alle Seiten und die API (Flask)
  export.py        CSV, Excel, PDF
  server.py        eingebauter HTTPS-Server (Windows), Einrichtung, Sicherung
  templates/       Jinja2-Vorlagen (base.html = Rahmen, makros.html = Bausteine)
  static/          CSS, Logos, Handy-App (mobil.js, mobil_sw.js)
terminal/
  kern.py          gemeinsame Logik aller Terminals: Backends, Puffer, Leser, Meldungen
  terminal.py      Touch-Oberfläche (PyQt6)
  headless.py      ohne Desktop: LCD 1602 oder Farbdisplay ST7789
  anzeige.py       Qt ohne Desktop (eglfs/linuxfb), Drehung
  lcd1602.py, st7789.py   Display-Treiber
  farben.py        Meldungsfarben aller Displays (ESP32: Konstanten F_…)
  piktogramme.py   Bilder Kommen/Gehen/… als Vektorformen: Pillow, Qt, SVG, ESP32-Bitmaps, LCD-Zeichen
client_esp32/    Firmware für ESP32 (config.example.h; texte.h und piktogramme.h werden erzeugt)
i18n/            texte.csv und die Bausteintabellen der Anleitungen
systemd/         Dienste für die Installation aus dem Quellcode
pakete/          deb-Pakete, Windows-Installer, config-Vorlage
tools/           Werkzeuge: Übersetzungen, Bilder, PDFs, Website, Wiki, Datenbank
gehaeuse/        Lasercut- und 3D-Druck-Gehäuse (parametrisch)
schaltplan/      Fritzing, KiCad, Übersichtsbilder
tests/           Tests ohne Hardware
docs/            Anleitungen (Markdown, Bilder), diese Seite
```

## 3. Wie eine Buchung durch das System läuft

### 3.1 Terminal am Server

```
RC522 ──read_uid()──▶ kern.Leser (Thread) ──▶ Oberfläche ──▶ LokalBackend.stempeln()
                                                               │
                                                               ▼
                                                     zeit.db.stempeln(con, uid)
                                                      1. UID deuten (kartennummer)
                                                      2. unbekannt? → unknown_cards
                                                      3. inaktiv? → Fehler
                                                      4. Sperrzeit (60 s)?
                                                      5. anwesend? → out, sonst in
                                                               │
                                     kern.meldung_aus_ergebnis()◀┘
                                               │
                         Display, LEDs, Summer ◀┘
```

### 3.2 Client-Terminal (Pi, PC) und ESP32

Das Terminal schickt `POST /api/v1/stempeln` mit `{"uid": "04A1B2C3"}` und dem Header `Authorization: Bearer <token>`. Der Server prüft das Token (`db.terminal_pruefen`), ruft dieselbe Funktion `db.stempeln` auf und antwortet mit Status, Typ, Zeit, Name, heutiger Zeit und Saldo.

Antwortet der Server nicht, speichert das Terminal die Buchung:

| | Pi-/PC-Client (`kern.RemoteBackend`) | ESP32 (`tapgrid_esp32.ino`) |
| --- | --- | --- |
| Speicher | JSON-Lines-Datei auf `TGPUFFER`, jede Zeile mit `fsync` | NVS-Flash (Preferences), Ringpuffer |
| Größe | unbegrenzt | 300 Buchungen |
| Uhrzeit | Serverzeit über monotone Uhr fortgeschrieben; sonst eigene Uhr mit Kennzeichen „unsicher“ | NTP; ohne gültige Zeit wird nicht gepuffert |
| Nachreichen | Thread, alle 10 s (offline) bzw. 30 s | in `loop()`, alle 15 s |

Nachgereichte Buchungen tragen das Feld `ts`. Der Server nimmt sie bis 7 Tage rückwirkend an und vermerkt „offline nachgereicht“ in der Notiz.

Den Ablauf der ESP32-Firmware zeigt der Programmablaufplan:

![Programmablaufplan der ESP32-Firmware](anleitung/bilder/de/e_esp32_ablauf.png)

### 3.3 Handy

Die Handy-App (`/mobil/`) ist eine Web-App ohne App Store. Ablauf:

1. **Koppeln** (`POST /api/mobil/koppeln`): HR erzeugt einen Code (8 Zeichen, 24 h, einmalig). Das Handy löst ihn im Firmen-WLAN ein und erhält einen 256-Bit-Schlüssel, den der Browser als nicht exportierbaren WebCrypto-Schlüssel speichert.
2. **Stempeln** (offline): Jede Buchung erhält laufende Nummer, Handyzeit (UTC), Zeitzone, UTC-Abstand, den Fingerabdruck der vorigen Buchung und eine HMAC-SHA256-Signatur. Gespeichert wird in IndexedDB.
3. **Übertragen** (`POST /api/mobil/sync`), sobald `/api/mobil/ping` erreichbar ist: `zeit.mobil.uebertragen` prüft Signatur, Kette, Uhrabstand, Zeitraum und Plausibilität. Unauffällige Buchungen gelten sofort (Stichprobe durch HR), auffällige werden mit Begründung als „nicht validiert“ eingetragen.

Der signierte Text (`mobil.kanonisch` in Python, Gegenstück in `mobil.js`) muss auf beiden Seiten Zeichen für Zeichen gleich sein. Das Feld `auftrag` (Auftragsnummer beim Kommen) steht nur im signierten Text, wenn die Buchung es enthält; ältere Handys ohne das Feld bleiben gültig. Die Signatur der Anfrage selbst (`seq: "sync"` bzw. `"export"`) enthält es nie.

4. **Datei statt WLAN:** `exportieren()` in `mobil.js` schreibt `{"format": "tapgrid-mobil-1", "geraet", "ms", "mac", "eintraege"}` mit Anfrage-Signatur `seq: "export"`. `_mobil_datei_import` in `web/app.py` prüft sie und ruft `uebertragen(..., datei=True)`: Als Uhrabstand gilt der bei der letzten WLAN-Übertragung gemessene, weil Export- und Einlesezeit auseinanderliegen; bereits bekannte `seq` werden übersprungen.
5. **Mehrere Adressen:** Die Sync-Antwort nennt unter `adressen` alle IPs des Servers (`zertifikat.eigene_ips`). Die App probiert der Reihe nach eigene Herkunft, letzte funktionierende Adresse, genannte und von Hand eingetragene Adressen. Für fremde Herkunft setzt `_cors_mobil` CORS-Kopfzeilen auf `/api/mobil/*` – unbedenklich, weil jede Anfrage dort per HMAC authentifiziert ist und keine Cookies gelten. `server.zertifikat_beobachten` lädt das Zertifikat im laufenden TLS-Kontext neu, sobald sich die IPs ändern (Linux-Paket: NetworkManager-Hook + nginx reload).

## 4. Datenmodell

Alle Tabellen stehen mit Kommentaren in `zeit/db.py` (`SCHEMA`). Die wichtigsten Beziehungen:

```
users 1───n bookings        (user_id)
users 1───n absences        (user_id, ein Eintrag je Tag)
users 1───n requests        (user_id, bearbeiter_id)
users 1───n mobile_geraete  (user_id)
mobile_geraete 1───n bookings (geraet_id, nur quelle = 'mobil')
users 1───n tage            (user_id, datum: Montageeinsatz = kein Pausenabzug)
users 1───n auftrag_zeiten  (user_id, datum) n───1 auftraege (auftrag_id)
```

`bookings` im Einzelnen:

| Spalte | Bedeutung |
| --- | --- |
| `ts` | Zeitpunkt als lokale Zeit `YYYY-MM-DD HH:MM:SS` (bei Handys: Ortszeit am Einsatzort) |
| `typ` | `in` (Kommen) oder `out` (Gehen) |
| `quelle` | `terminal`, `korrektur`, `antrag`, `selbst`, `mobil` |
| `terminal` | Name des Terminals bzw. Handys |
| `geloescht` | 1 = durch Korrektur ersetzt oder abgelehnt (bleibt erhalten) |
| `validiert` | 0 = selbst erfasst oder auffällig, wartet auf HR |
| `ts_utc`, `tz`, `utc_offset` | nur Handy: echter Zeitpunkt und Zeitzone |
| `stichprobe` | nur Handy: 0 = von HR noch nicht angesehen |
| `auftrag_id` | nur `in` vom Handy: beim Kommen gewählter Auftrag |

In `auftrag_zeiten` markiert `buchung_id IS NOT NULL` automatisch erzeugte Zeilen: `auftraege.aus_buchungen(con, user_id, datum)` löscht und erzeugt sie aus den Paaren Kommen-mit-Auftrag → nächstes Gehen neu. Aufgerufen wird es nach jeder Übertragung, Korrektur und Ablehnung für den Tag und den Vortag (Nachtschicht). Von Hand eingetragene Zeilen (`buchung_id IS NULL`) bleiben unberührt.

Einstellung `einzelplatz` = 1 (Variante D): Vier-Augen-Prüfung bei Validierung entfällt, Menü ohne Anträge/Anwesenheit/Karten/Terminals; `tapgrid-server --einrichten --einzelplatz` setzt zusätzlich `mobil_aktiv`, `auftraege_aktiv`, `montage_mitarbeiter`.

Auftragszeiten sind eine reine Zuordnung der Nettozeit eines Tages zu Aufträgen; sie ändern weder Buchungen noch Saldo. Montageeinsätze wirken nur auf den automatischen Pausenabzug in `calc.auswertung`.

Änderungen am Schema: neue Spalte in `SCHEMA` **und** in `db.migrieren()` ergänzen (`ALTER TABLE … ADD COLUMN`), damit bestehende Datenbanken beim nächsten Start nachziehen. Der Spiegel-Dienst legt neue Spalten im Zielsystem selbst an.

## 5. HTTP-Schnittstellen

### 5.1 Terminals (`/api/v1`, Bearer-Token)

| Anfrage | Antwort |
| --- | --- |
| `GET /api/v1/ping` | `ok`, `terminal`, `zeit` (Serverzeit), `firma`, `begruessung`, `sperrzeit`, `sprache` |
| `POST /api/v1/stempeln` `{"uid", "ts"?, "uhr_unsicher"?}` | `status` (`ok`, `gesperrt`, `unbekannt`, `inaktiv`), `typ`, `ts`, `uid`, `text`, `name`, `vorname`, `heute_min`, `saldo_min` |

401 = Token unbekannt oder Terminal gesperrt (nicht puffern). 400 = Anfrage ungültig oder `ts` außerhalb des Zeitfensters (Buchung verwerfen).

### 5.2 Handys (`/api/mobil`, HMAC-Signatur)

| Anfrage | Zweck |
| --- | --- |
| `GET /api/mobil/ping` | Erreichbarkeit (nur im Firmen-WLAN), Serverzeit in ms |
| `POST /api/mobil/koppeln` `{"code", "ms"}` | Schlüssel abholen (genau einmal) |
| `POST /api/mobil/sync` `{"geraet", "ms", "mac", "eintraege"}` | Buchungen übertragen; Antwort mit `bis_seq`, Heute, Saldo, letzter Buchung (mit `auftrag`), `auftraege` (offene, falls eingeschaltet), `stundenformat`, `adressen` |
| `POST /verwaltung/mobil` `aktion=import`, Datei | Exportdatei der App einlesen (Weboberfläche, HR) |

### 5.3 Weboberfläche

Alle Seiten stehen in `web/app.py`; die Moduldokumentation dort enthält die Übersicht über Adressen, Rollen und Sicherheitsmaßnahmen. Neue Seite: Funktion mit `@app.route(...)` und `@login_noetig("<rolle>")`, Vorlage in `web/templates/` von `base.html` ableiten, Texte in `texte.csv` eintragen, Menüpunkt in `base.html`.

## 6. Sprachen

- `i18n/texte.csv`: eine Zeile je Text, eine Spalte je Sprache, Semikolon als Trenner, UTF-8 mit BOM. In keiner Zelle dürfen `;` oder `"` stehen (sonst zeigt GitHub die Datei nicht als Tabelle an).
- Neuer Text: Zeile mit Schlüssel, Bereich (`web`, `terminal`, `lcd`, `export` …) und deutschem Text anlegen, englische Übersetzung ergänzen, `python3 tools/sprachen.py pruefen`.
- Texte für das LCD haben in der Spalte `max` die Höchstlänge (16).
- ESP32: Nach Änderungen an LCD-Texten `python3 tools/esp32_texte.py` (erzeugt `texte.h`).
- Anleitungen: Die deutschen Markdown-Dateien sind die Quelle. `python3 tools/sprachen.py anleitungen` zerlegt sie in Bausteine (`i18n/anleitung_*.csv`, Spalte `en` übersetzen) und erzeugt daraus die anderen Sprachen.

## 7. Testen und Bauen

```bash
python3 tests/test_alles.py                  # alle Tests ohne Hardware (auch: python3 -m pytest tests)
python3 tests/test_spiegel.py                # Spiegelung (SQLite; PostgreSQL mit PG_TEST)
python3 tools/sprachen.py pruefen            # Übersetzungen
python3 pakete/deb_bauen.py                  # deb-Pakete nach dist/pakete
python3 tools/anleitungen_pdf.py             # PDFs nach dist/anleitungen (pandoc + Chrome)
python3 tools/screenshots.py de --nur-diagramme   # Diagramme der Anleitung neu zeichnen
```

Ausprobieren am PC ohne Hardware:

```bash
printf "[allgemein]\ndatenbank=/tmp/z.db\n[web]\nhttps=nein\n[terminal]\nleser=tastatur\nvollbild=nein\nmauszeiger=ja\n" > /tmp/z.ini
ZEIT_CONFIG=/tmp/z.ini python3 tools/init_db.py --admin admin --passwort admin1234 --demo
ZEIT_CONFIG=/tmp/z.ini python3 -m web.app            # http://localhost:8080
ZEIT_CONFIG=/tmp/z.ini python3 -m terminal.terminal  # UID 04A1B2C3 tippen + Enter
```

GitHub-Workflows (`.github/workflows/`):

| Workflow | macht |
| --- | --- |
| `pakete.yml` | Tests, deb-Pakete, Windows-Installer und portable Fassung; hängt sie beim Veröffentlichen eines Releases an (vorher `VERSION` in `zeit/version.py` anpassen) |
| `esp32.yml` | übersetzt die Firmware für DevKit und C3, je mit LCD und Farbdisplay |
| `anleitungen-pdf.yml` | baut die PDFs der Anleitungen |
| `kicad.yml` | erzeugt die Schaltpläne und prüft sie mit dem KiCad-ERC |
| `gehaeuse3d.yml` | rendert die 3D-Druck-Gehäuse (OpenSCAD) |
| `website.yml`, `wiki.yml` | Projekt-Website und Wiki |

## 8. Konventionen

- Bezeichner, Kommentare und Docstrings auf Deutsch (wie die Fachsprache der Arbeitszeiterfassung); angezeigte Texte nur über `t()`.
- Zeiten intern in Minuten (`float`), formatiert erst zur Anzeige (`calc.fmt_min`).
- SQL immer mit Platzhaltern (`?`), nie mit eingesetzten Werten.
- Jede Änderung an Daten aus der Weboberfläche: `protokoll(...)` und `commit()` in derselben Funktion.
- Hardware-Bibliotheken (spidev, gpiozero, smbus, PyQt6) erst in der Funktion importieren, die sie braucht – so laufen Server und Tests auf jedem PC.
- Jede Datei beginnt mit der SPDX-Lizenzzeile (GPL-3.0-or-later) und dem Copyright von Taxis Instruments.
