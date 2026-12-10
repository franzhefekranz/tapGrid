---
title: "tapGrid – Einrichtung Server und Terminals"
subtitle: "Server, Terminals, Hardware und Betrieb"
---

## 0. Aufbauvarianten

tapGrid besteht immer aus genau einem **Server** und beliebig vielen Stellen, an denen gestempelt wird. Der Server hält die einzige Datenbank, stellt die Weboberfläche per HTTPS bereit und nimmt alle Buchungen an. Gestempelt wird an **Terminals** (Raspberry Pi, ESP32 oder PC mit RFID-Leser) oder mit dem **Handy**. Terminals speichern selbst nichts: Sie buchen per HTTPS beim Server und puffern nur, solange er nicht erreichbar ist. Optional überträgt der Server jede Änderung in Echtzeit in eine externe Datenbank (5.7).

Welche Geräte man kauft und welche Kapitel man durcharbeitet, hängt davon ab, wo der Server laufen soll und wie gestempelt wird. Die drei Grundvarianten für Firmen und eine Einzelplatz-Variante für Selbstständige (0.6):

![Bild 0: Aufbauvarianten A, B und C](../bilder/de/e_varianten.png)

| | A: Pi als Server | B: PC als Server | C: nur Handys |
| --- | --- | --- | --- |
| Server | Raspberry Pi 4 mit SSD und Echtzeituhr | vorhandener Windows- oder Linux-PC, der dauernd läuft | Pi wie in A oder PC wie in B |
| Stempeln am Server selbst | ja, mit RC522 und Touch-, LCD- oder Farbdisplay | optional mit USB-Leser | nein |
| weitere Terminals | Pi- und ESP32-Terminals | Pi-, ESP32- und PC-Terminals | keine |
| Handys | optional | optional | ja, einziger Weg |
| Hardware-Aufwand | ein Pi-Terminal mit SSD | keiner, nur USB-Leser 13,56 MHz | keiner |
| geeignet für | Betrieb ohne vorhandenen Server, kleiner Standort mit Stempelstelle am Eingang | Firmen mit Server oder Dauer-PC und Datensicherung | Außendienst, Montage, Homeoffice, Büros ohne festen Eingang |

Die Varianten lassen sich mischen, weil alle Geräte über dieselbe Schnittstelle buchen: Ein PC-Server kann gleichzeitig Pi-Terminals in der Halle, ein ESP32-Terminal im Lager und Handys im Außendienst bedienen. Später dazukommen kann jedes Gerät, ohne am Server etwas umzubauen.

### 0.1 Variante A: Raspberry Pi als Server und Terminal

Ein Raspberry Pi 4 ist Server und meist zugleich die erste Stempelstelle: RC522-Leser und Display hängen direkt am Server-Pi, gebucht wird ohne Netzwerkumweg in die Datenbank. Weitere Eingänge bekommen Pi-Terminals (Touch, LCD 1602 oder Farbdisplay) oder ESP32-Terminals, die per WLAN buchen.

**Benötigt:** Raspberry Pi 4 mit M.2-SSD auf GeeekPi-Adapterplatine, DS3231-Echtzeituhr, RC522, Display, LEDs, Summer (Teileliste in Kapitel 1). Je weiterem Terminal ein Pi oder ESP32 mit Leser und Display.

**Weg durch die Anleitung:**

1. Server-Pi: Betriebssystem auf die SSD (2, 2.1), Hardware anschließen (3), System konfigurieren mit Echtzeituhr und Zeitserver (4, 4.6).
2. Pakete installieren und Rolle `server-touch`, `server-lcd` oder `server-tft` wählen (5.1, 5.2); nur `server`, wenn am Server-Pi nicht gestempelt wird.
3. Erster Administrator, HTTPS mit fester IP (5.4, 5.5), testen (6), Dienste und Sicherung prüfen (7, 8.1).
4. In der Weboberfläche Firma, Mitarbeiter und Karten anlegen (Bedienungsanleitung).
5. Je weiterem Terminal: Pi-Client (2–4, 5.1, 5.2 Rolle `client-…`, 5.6, 7.6, 7.7) oder ESP32 (12).
6. Optional Handys (0.4), Gehäuse einbauen (8.4), Abnahme (8.5).

### 0.2 Variante B: PC als Server

Ein vorhandener Windows- oder Linux-PC, der ohnehin dauernd läuft und gesichert wird (z. B. der Firmenserver), übernimmt Datenbank und Weboberfläche. Ein Raspberry Pi als Server entfällt. Mit einem USB-Leser (13,56 MHz, Tastatur-Emulation oder PC/SC) wird der Server-PC selbst zur Stempelstelle, etwa am Empfang. Pi-, ESP32- und weitere PC-Terminals buchen genauso beim PC wie bei einem Pi-Server.

**Benötigt:** Windows 10/11 oder Debian/Ubuntu/Mint mit fester IP-Adresse; optional USB-Leser (15.5). Terminals wie in Variante A.

**Weg durch die Anleitung:**

1. Anforderungen an den PC prüfen: läuft immer, feste IP, Firewall, Datensicherung (10.1).
2. Windows: Installer mit Aufgabe „Server“ (10.2, 15.3). Linux: deb-Paket (10.3, 15.2).
3. Zeitserver auf dem PC einschalten, wenn Pi-Terminals dazukommen (10.2 Schritt 6 bzw. 10.3 Schritt 4).
4. Optional am Server-PC stempeln: USB-Leser anschließen und tapGrid Terminal starten (10.2 Schritt 8, 10.3 Schritt 7, 15.5).
5. In der Weboberfläche Firma, Mitarbeiter und Karten anlegen.
6. Terminals: Pi-Client (2–4, 5.1, 5.2, 5.6, 4.7 mit der IP des PCs, 7.6, 7.7), ESP32 (12) oder weitere PCs (10.4, 10.5).
7. Optional Handys (0.4).

### 0.3 Variante C: Server ohne Terminal, gestempelt wird nur mit dem Handy

Für Teams ohne festen Eingang – Außendienst, Montage, Homeoffice – reicht ein Server ohne jede Stempelhardware. Jeder Mitarbeiter stempelt mit seinem Handy über die Web-App; die Buchungen werden auf dem Handy signiert gespeichert und übertragen, sobald es wieder im Firmen-WLAN ist. Der Server bleibt von außen unerreichbar.

**Server:** ein PC wie in Variante B (am einfachsten, wenn einer läuft) oder ein Raspberry Pi 4 mit SSD und Echtzeituhr ohne Display und Leser. Die Uhrzeit des Servers muss stimmen, weil die Handyuhr mit ihr verglichen wird.

**Weg durch die Anleitung:**

1. Server einrichten: Pi mit Rolle `server` (2, 2.1, 3.5, 4, 4.6, 5.1–5.5, 7, 8.1) oder PC (10.1–10.3, ohne USB-Leser und ohne Zeitserver).
2. Firma und Mitarbeiter in der Weboberfläche anlegen; Karten sind nicht nötig.
3. Mobil stempeln einschalten und die feste IP-Adresse festlegen (14.2).
4. Je Handy einmal das Stammzertifikat installieren (14.3), HR erzeugt einen Kopplungscode, der Mitarbeiter koppelt im Firmen-WLAN (Bedienungsanleitung 3.7).
5. Optional NFC-Aufkleber, z. B. im Firmenwagen (14.4).

### 0.4 Zusatz zu A und B: mit dem Handy stempeln

In jeder Variante können einzelne Mitarbeiter zusätzlich oder ausschließlich mit dem Handy stempeln, z. B. Monteure neben den Kollegen am Terminal in der Halle. Am Server ist dafür nur ein Schalter nötig; die Einrichtung je Handy dauert wenige Minuten (Kapitel 14). Unauffällige Handy-Buchungen gelten sofort und stehen bei HR zur Stichprobe, auffällige landen unter **Validierung**.

### 0.5 Mehrmals am Tag stempeln und Aufträge zuordnen

In allen Varianten darf man beliebig oft am Tag kommen und gehen. Wer mit dem Handy stempelt, kann beim Kommen einen Auftrag aus der Liste wählen (Bedienungsanleitung 3.7); der Block bis zum nächsten Gehen wird diesem Auftrag automatisch gutgeschrieben. Die Auswahl ist freiwillig: Ohne Auftrag gestempelte Zeit wird später in der Weboberfläche zugeordnet (Bedienungsanleitung 3.8, 4.12).

### 0.6 Variante D: Einzelplatz für Selbstständige – Handy und eigenes Notebook

Für einen selbstständigen Monteur oder Servicetechniker, der seine Zeit für die eigene Abrechnung erfasst: Gestempelt wird mit dem Handy beim Kunden, je Auftrag ein Block. Server ist das eigene Windows- oder Linux-Notebook; einen Firmenserver, Terminals oder Karten gibt es nicht. Die Buchungen gelangen auf zwei Wegen aufs Notebook:

- **Per WLAN, automatisch:** Sind Handy und Notebook im selben Netz (Büro-WLAN oder Handy-Hotspot), überträgt die Handy-App bei jedem Öffnen. Wechselt die IP-Adresse des Notebooks, versucht die App alle bekannten Adressen; das Zertifikat des Notebooks erneuert sich dabei selbst.
- **Als Datei:** Ohne gemeinsames Netz exportiert die App eine signierte Datei, die man per Mail, Messenger, USB-Kabel oder Cloud aufs Notebook bringt und dort unter **Mobil stempeln → Datei vom Handy importieren** importiert. Doppelt eingelesene Buchungen werden erkannt.

Im **Einzelplatzmodus** entfallen Anträge, Kartenverwaltung, Terminals und das Vier-Augen-Prinzip bei der Validierung: Der einzige Benutzer ist Administrator und Mitarbeiter zugleich. Mobil stempeln, Aufträge und Montagetage (ohne automatischen Pausenabzug) sind eingeschaltet.

**Benötigt:** Notebook mit Windows 10/11 oder Debian/Ubuntu/Mint, ein Android- oder iPhone-Handy mit aktuellem Browser.

**Weg durch die Anleitung:**

1. Windows: Installer mit den Aufgaben „Server“ und „Einzelplatz“ (10.2). Linux: deb-Paket installieren und `sudo tapgrid-server --einrichten --einzelplatz` (10.3).
2. Ersten Benutzer anlegen, Firmenname eintragen, sich selbst als Mitarbeiter anlegen (Bedienungsanleitung 5).
3. Aufträge anlegen oder als CSV importieren (Bedienungsanleitung 4.12).
4. Handy im gemeinsamen WLAN koppeln (14.3, Bedienungsanleitung 3.7). Für den Hotspot-Betrieb die Notebook-Adresse in der App eintragen, falls sie nicht automatisch gefunden wird.
5. Unterwegs stempeln; abends übertragen (WLAN oder Datei) und die Auftragsauswertung als CSV oder Excel für die Rechnung exportieren.

### 0.7 Geräte im Überblick

![Bild 0a: Aufbau im Detail](../bilder/de/e_aufbau.png)

| Gerät | Hardware | Betriebssystem | Abschnitte |
| --- | --- | --- | --- |
| Server (Pi) | Raspberry Pi 4, M.2-SSD auf GeeekPi-Adapterplatine, DS3231-RTC; optional Touch-Display, LCD 1602 oder Farbdisplay + RC522 als eigenes Terminal | Raspberry Pi OS Lite (64-bit), von SSD | 1–5, 7, 8; Remotedesktop 4.8 |
| Server (PC) | Windows- oder Linux-PC, der dauernd läuft; optional USB-Leser als eigenes Terminal | Windows 10/11, Debian, Ubuntu | 10.1–10.3, 15 |
| Client mit Touch | Raspberry Pi 4 (oder 3/5), 4,3"-DSI-Display, RC522, LEDs, Summer | Raspberry Pi OS Lite (64-bit) | 1–4, 5.6, 6, 7.2, 7.6, 7.7 |
| Client mit LCD oder Farbdisplay | Raspberry Pi Zero 2 W, 3, 4 oder 5, LCD 1602 mit I²C-Adapter oder Farbdisplay ST7789, RC522, LEDs, Summer | Raspberry Pi OS Lite (64-bit) | 1–4, 5.6, 6, 7.4, 7.6, 7.7 |
| Client am PC | Windows- oder Linux-PC mit USB-Leser (13,56 MHz) | Windows 10/11, Debian, Ubuntu | 10.4, 10.5, 15.5 |
| Client mit ESP32 (WLAN) | ESP32 DevKit oder C3 Super Mini, LCD 1602 mit I²C-Adapter oder Farbdisplay ST7789, RC522, LEDs, Summer | Arduino-Firmware aus `client_esp32/` | 5.5, 12 |

Reihenfolge: zuerst den Server vollständig einrichten (inklusive HTTPS), dann je Client das Terminal in der Weboberfläche anlegen und den Client einrichten.

## 1. Überblick

Die Einrichtung dauert etwa 1–2 Stunden und läuft in dieser Reihenfolge: SD-Karte (oder SSD) beschreiben → Hardware verdrahten → System konfigurieren → tapGrid-Pakete installieren und Rolle festlegen → testen → ins Gehäuse einbauen. Alle Befehle werden auf dem Pi ausgeführt, entweder direkt im Terminalfenster oder per SSH von einem PC.

| Teil | für | Hinweis |
| --- | --- | --- |
| Raspberry Pi 4 (2 GB reicht) | Server, Client | Clients mit LCD auch Pi Zero 2 W oder Pi 3 |
| Netzteil USB-C, 5 V / 3 A (Pi 5: 5 V / 5 A) | alle | offizielles Netzteil empfohlen |
| M.2-NVMe-SSD + GeeekPi-M.2-Adapterplatine (USB 3) | Server | System und Datenbank auf SSD statt SD-Karte |
| DS3231-RTC-Modul + Knopfzelle | Server | richtige Uhrzeit auch ohne Internet |
| microSD-Karte ab 16 GB (A1/A2) | Clients | wird nach der Einrichtung schreibgeschützt |
| Waveshare 4.3inch DSI LCD (800 × 480, Touch) | Touch-Clients, optional Server | mit DSI-Flachbandkabel |
| LCD 1602 mit I²C-Adapter (PCF8574) | LCD-Clients | Adresse meist 0x27, sonst 0x3F |
| RC522 RFID-Modul 13,56 MHz | jedes Terminal | dazu MIFARE-Karten oder Schlüsselanhänger |
| LED 5 mm grün und rot, 2× 330 Ω | jedes Terminal |  |
| Aktiver Summer 5 V, BC547, 1 kΩ | jedes Terminal |  |
| Dupont-Kabel Buchse–Buchse | alle | ca. 15 je Terminal |
| M2,5-Abstandsbolzen und Schrauben | alle | Pi am Display bzw. an der Rückwand |
| 4 Schrauben M2 × 8 mm mit Muttern | Farbdisplay ST7789 | Displayplatine an der Front |
| Gehäuse (Lasercut, 2 mm Sperrholz) | Terminals | Touch-Variante oder LCD-Variante aus `gehaeuse/` |

Benötigt wird außerdem ein PC mit SD-Kartenleser bzw. USB-Anschluss für die SSD und Internetzugang am Pi (die Pakete kommen von GitHub).

**Software:** tapGrid wird als deb-Paket installiert (Kapitel 5); dabei ist egal, wie der eigene Benutzer auf dem Pi heißt. Für Windows- und Linux-PCs gibt es ebenfalls Pakete (Kapitel 10 und 15).

## 2. Betriebssystem installieren

Alle Geräte laufen mit **Raspberry Pi OS Lite (64-bit)**, also ohne Desktop. Auch das Touch-Terminal braucht keinen: Es zeichnet direkt auf das Display und startet als Dienst (7.2). Einen Desktop zum Verwalten gibt es am Server bei Bedarf per Remotedesktop (4.8); der Pi selbst startet ohne Oberfläche.

1. Auf dem PC den **Raspberry Pi Imager** von raspberrypi.com installieren und starten.
2. **Gerät**: Raspberry Pi 4 (bzw. 5). **Betriebssystem**: Raspberry Pi OS Lite (64-bit) (unter „Raspberry Pi OS (other)“). **Speicher**: die SD-Karte bzw. die SSD im USB-Adapter.
3. Bei der Frage nach Anpassungen **Einstellungen bearbeiten** wählen und eintragen:
   - Hostname: `tapgrid` (dann ist die Weboberfläche später unter `https://tapgrid.local` erreichbar)
   - Benutzername `pi` und ein sicheres Passwort. Ein anderer Name geht auch, dann in allen Pfaden dieser Anleitung `pi` ersetzen.
   - WLAN (falls kein Netzwerkkabel), WLAN-Land `DE`
   - Zeitzone `Europe/Berlin`, Tastatur `de`
   - Reiter **Dienste**: SSH aktivieren (Passwort-Authentifizierung)
4. Schreiben, Karte in den Pi stecken. Noch nicht einschalten, zuerst die Hardware anschließen (Abschnitt 3).

Netzwerkkabel ist für ein fest montiertes Terminal zuverlässiger als WLAN. Das Kabel läuft wie das Netzteilkabel von unten durch die Kabelöffnung im Boden; die Kabelblende hat dafür einen eigenen Schlitz.

Anmelden per SSH vom PC (nach dem ersten Start; Benutzername wie im Raspberry Pi Imager vergeben):

```bash
ssh <benutzer>@tapgrid.local
```

### 2.1 Server: System auf der SSD

Der Server läuft dauerhaft und schreibt ständig in die Datenbank; eine SSD hält das deutlich länger aus als eine SD-Karte.

1. SSD in die GeeekPi-M.2-Adapterplatine einsetzen und mit einem USB-Adapter (oder direkt über die Platine am Pi) an den PC anschließen.
2. Im Raspberry Pi Imager als **Speicher** die SSD wählen und wie oben beschreiben (Hostname `tapgrid`).
3. Platine mit dem U-Verbinder an einen **blauen USB-3-Anschluss** des Pi stecken, keine SD-Karte einlegen, einschalten.

Neuere Pi 4 starten ohne SD-Karte automatisch von USB. Startet er nicht: einmal mit einer SD-Karte booten und `sudo raspi-config` → **Advanced Options → Boot Order → USB Boot** wählen, dann ohne Karte neu starten. Prüfen, dass das System wirklich auf der SSD läuft:

```bash
findmnt /            # erwartet: /dev/sda2 (SSD), nicht /dev/mmcblk0p2 (SD-Karte)
```

### 2.2 Clients: eigener Hostname

Lite startet schneller, braucht weniger Speicher und läuft als LCD-Client auch auf einem Pi Zero 2 W. Hostnamen je Terminal eindeutig vergeben, z. B. `terminal-werkstatt`; der Server heißt weiter `tapgrid`.

## 3. Hardware anschließen

Alles nur im ausgeschalteten Zustand verdrahten. Die Pin-Nummern sind die physischen Nummern der 40-poligen Leiste: Pin 1 (3V3) ist die Ecke neben dem SD-Kartenschlitz, ungerade Pins innen, gerade Pins am Platinenrand.

![Bild 1: Schaltplan mit Pinbelegung (aus `schaltplan/schaltplan_uebersicht.png`, als Fritzing-Datei `tapgrid.fzz`)](../bilder/de/e_schaltplan.png)

Denselben Schaltplan gibt es als KiCad-Projekt und PDF, siehe Kapitel 13.

### 3.1 Display

1. Flachbandkabel in den DSI-Anschluss des Pi stecken: Verriegelung hochziehen, Kabel bis zum Anschlag einschieben (Kontakte zur Platine), Verriegelung herunterdrücken. Beim Pi 5 den Anschluss DSI1 verwenden und das mitgelieferte 22-polige Kabel.
2. Pi mit M2,5-Abstandsbolzen auf die Rückseite des Displays schrauben.
3. Stromversorgung: Laut Waveshare-Wiki wird das 4.3inch DSI LCD über die DSI-Schnittstelle versorgt (ca. 1,2 W). Hat deine Display-Revision zusätzlich 5V/GND-Pins oder Pogo-Pins, diese an Pin 2 (5 V) und Pin 6 (GND) anschließen; sonst entfallen diese beiden Leitungen im Schaltplan.

### 3.2 RFID-Leser RC522

| RC522 | Pi-Pin | Funktion |
| --- | --- | --- |
| 3.3V | 17 | Versorgung – **niemals an 5 V** |
| RST | 22 | GPIO25 |
| GND | 20 | Masse |
| IRQ | – | nicht anschließen |
| MISO | 21 | GPIO9 (SPI MISO) |
| MOSI | 19 | GPIO10 (SPI MOSI) |
| SCK | 23 | GPIO11 (SPI SCLK) |
| SDA | 24 | GPIO8 (SPI CE0) |

Die Stiftleiste des RC522 nach hinten zeigen lassen (weg von der Front), damit die Antenne flach hinter dem Holz liegt.

### 3.3 LEDs und Summer

| Bauteil | Verdrahtung |
| --- | --- |
| LED grün | Pin 16 (GPIO23) → 330 Ω → Anode (langes Bein); Kathode (kurzes Bein, abgeflachte Seite) → Pin 25 (GND) |
| LED rot | Pin 18 (GPIO24) → 330 Ω → Anode; Kathode → Pin 30 (GND) |
| Summer | Pin 12 (GPIO18) → 1 kΩ → Basis BC547; Emitter → Pin 14 (GND); Kollektor → Summer −; Summer + → Pin 4 (5 V) |

BC547 von vorne (flache Seite mit Schrift zu dir, Beine nach unten): links Kollektor, Mitte Basis, rechts Emitter. Bei einem magnetischen Summer (mit Spule) zusätzlich eine Diode 1N4148 antiparallel zum Summer löten (Ring zur 5-V-Seite); Piezo-Summer brauchen keine.

Hinweis: Waveshare nutzt GPIO18 nur dann für die Helligkeitssteuerung per PWM, wenn das Display dafür umgebaut wurde. Wer das macht, legt den Summer auf einen anderen freien GPIO und ändert `summer_gpio` in der `config.ini`.

### 3.4 Optional: LCD 1602 (I²C)

Das zweizeilige Display hängt über den I²C-Adapter an vier Leitungen. Es ersetzt bei LCD-Clients das Touch-Display, kann aber auch zusätzlich betrieben werden.

| LCD-Adapter | Pi-Pin | Funktion |
| --- | --- | --- |
| GND | 39 | Masse |
| VCC | 4 | 5 V (teilt sich den Pin mit dem Summer) |
| SDA | 3 | GPIO2 (I²C SDA) |
| SCL | 5 | GPIO3 (I²C SCL) |

Der Adapter zieht SDA und SCL mit Widerständen auf 5 V; die Pins des Pi vertragen eigentlich nur 3,3 V. In der Praxis funktioniert das meist; wer sicher gehen will, entfernt die beiden Pull-up-Widerstände auf dem Adapter oder setzt einen Pegelwandler dazwischen. Den Kontrast stellt das blaue Potentiometer auf dem Adapter ein: ohne Einstellung zeigt das Display oft nur leere oder volle Kästchen.

**Farbdisplay ST7789 statt LCD 1602:** Kleine Farbdisplays mit Controller ST7789 und SPI-Anschluss (z. B. 1,69", 240 × 280 Pixel, ohne Touch) zeigen statt zweier Textzeilen eine große Uhr und bei jeder Buchung einen farbigen Bildschirm: grün Kommen, blau Gehen, gelb Hinweis, orange „gespeichert“ (Server nicht erreichbar), rot Fehler. Das Display teilt sich den SPI-Bus mit dem RC522 und nimmt die zweite Chip-Select-Leitung.

![Bild 1d: Farbdisplay ST7789 – Ruhe, Kommen, Gehen, Schon gebucht, Karte unbekannt, offline gespeichert](../bilder/de/e_st7789.png)

| Display | Pi-Pin | Funktion |
| --- | --- | --- |
| VCC | 1 | 3,3 V (nicht 5 V) |
| GND | 6 | Masse |
| SCL | 23 | GPIO11 (SPI SCLK, gemeinsam mit RC522) |
| SDA | 19 | GPIO10 (SPI MOSI, gemeinsam mit RC522) |
| CS | 26 | GPIO7 (SPI CE1; der RC522 hängt an CE0) |
| DC | 13 | GPIO27 |
| RES | 15 | GPIO22 |
| BLK | 33 | GPIO13 (Hintergrundlicht; oder fest an 3,3 V) |

In der `config.ini` `anzeige = st7789` setzen, am einfachsten mit `sudo tapgrid-rolle server-tft` bzw. `client-tft` (5.2). Andere Pins, Größe oder Lage des Panels stehen unter `[hardware]` (`tft_dc_gpio`, `tft_rst_gpio`, `tft_bl_gpio`, `tft_breite`, `tft_hoehe`, `tft_x_versatz`, `tft_y_versatz`); `drehung = 90` legt das Display quer. Ist das Bild um einige Pixel verschoben oder am Rand verrauscht, stimmt der Versatz nicht: 1,69" mit 240 × 280 braucht `tft_y_versatz = 20`, 1,3"/1,54" mit 240 × 240 meist `0`. Passende Gehäuse (Pi, ESP32, ESP32-C3) beschreibt 8.4.

### 3.5 Server: Echtzeituhr DS3231

| DS3231 | Pi-Pin | Funktion |
| --- | --- | --- |
| VCC | 1 | 3,3 V (nicht 5 V) |
| GND | 9 | Masse |
| SDA | 3 | GPIO2 (I²C SDA) |
| SCL | 5 | GPIO3 (I²C SCL) |

Die verbreiteten Module ZS-042 haben eine Ladeschaltung für einen Akku (LIR2032). Mit einer normalen Batterie CR2032 die Ladeschaltung abklemmen (Diode oder 200-Ω-Widerstand neben dem Batteriehalter auslöten), sonst kann die Batterie auslaufen. LCD und DS3231 können gleichzeitig am selben I²C-Bus hängen (Adressen 0x27/0x3F und 0x68).

**Alternative DS1307** (z. B. Modul „Tiny RTC“): geht ebenfalls, mit drei Unterschieden. Der DS1307 braucht 5 V an VCC (Pin 2 oder 4 statt Pin 1). Die Pull-up-Widerstände des Moduls ziehen SDA und SCL auf 5 V; sie müssen entfernt werden (auf dem Tiny RTC R2 und R3), die Pull-ups des Pi genügen. Der DS1307 geht ohne Netz um etwa 1–2 Minuten im Monat falsch, der DS3231 um etwa 1 Minute im Jahr; solange der Server Internetzeit hat, gleicht chrony das laufend aus. Auch der Tiny RTC hat eine Ladeschaltung für LIR2032: Mit einer CR2032 die Diode D1 entfernen. In Abschnitt 4.6 dann `dtoverlay=i2c-rtc,ds1307` statt `ds3231` eintragen.

![Bild 1a: Gehäuse-Zuschnitt der LCD-Variante (110 × 135 × 44 mm), Pi auf der Rückwand](../bilder/de/e_gehaeuse_lcd.png)

### 3.6 Vor dem ersten Einschalten prüfen

- [ ] RC522 an 3,3 V (Pin 17), nicht an 5 V
- [ ] Kein Kabel verrutscht (häufigster Fehler: eine Reihe versetzt)
- [ ] LEDs richtig herum
- [ ] DSI-Kabel richtig herum und verriegelt

## 4. System konfigurieren

Pi einschalten. Das Display bleibt beim ersten Start eventuell schwarz, bis Abschnitt 4.1 erledigt ist; die Einrichtung geht dann per SSH (oder mit HDMI-Monitor). Zuerst das System aktualisieren:

```bash
sudo apt update && sudo apt full-upgrade -y
```

### 4.1 Display-Treiber

Die Datei `/boot/firmware/config.txt` öffnen:

```bash
sudo nano /boot/firmware/config.txt
```

Am Ende unter `[all]` eintragen (die Zeile `dtoverlay=vc4-kms-v3d` steht meist schon in der Datei, dann nicht doppelt):

```bash
dtoverlay=vc4-kms-v3d
dtoverlay=vc4-kms-dsi-7inch
```

Das ist die Angabe aus dem Waveshare-Wiki für das 4,3"-DSI-Display mit 800 × 480 ([Waveshare-Wiki 43H-800480](https://waveshare.com/wiki/43H-800480-IPS)). Am Pi 5 ist DSI1 der empfohlene Anschluss; nur wenn das Display an DSI0 hängt, lautet die zweite Zeile `dtoverlay=vc4-kms-dsi-7inch,dsi0`. Speichern (Strg+O, Enter, Strg+X) und neu starten: `sudo reboot`. Touch funktioniert danach ohne weiteren Treiber.

Neuere Waveshare-Modelle mit der Bezeichnung **4.3-DSI-TOUCH-A** (480 × 800, Hochformat) brauchen einen anderen Treiber. Steht diese Bezeichnung auf deinem Display, gilt die [Anleitung für 4.3-DSI-TOUCH-A](https://docs.waveshare.com/4.3-DSI-TOUCH-A/User-Guide-Rpi) statt der beiden Zeilen oben.

### 4.2 SPI und Bildschirmschoner

```bash
sudo raspi-config nonint do_spi 0          # SPI einschalten (für den RC522)
sudo raspi-config nonint do_boot_behaviour B1   # Textkonsole, keine automatische Anmeldung
sudo raspi-config nonint do_blanking 1     # Bildschirmabschaltung aus
```

Dasselbe geht interaktiv mit `sudo raspi-config` unter **Interface Options → SPI**, **System Options → Boot / Auto Login → Console** und **Display Options → Screen Blanking → No**. Ohne die letzte Einstellung kann das Display nach etwa zehn Minuten ohne Berührung ausgehen, und Mitarbeiter sehen beim Stempeln nichts. Danach neu starten.

Prüfen, ob SPI aktiv ist:

```bash
ls /dev/spidev0.*        # erwartet: /dev/spidev0.0  /dev/spidev0.1
```

Mit LCD 1602 oder DS3231 zusätzlich I²C einschalten und die Geräte suchen:

```bash
sudo raspi-config nonint do_i2c 0
sudo apt install -y i2c-tools
i2cdetect -y 1          # erwartet: 27 (oder 3f) für das LCD, 68 für die DS3231
```

Ohne Touch-Display (LCD-Client, Server mit LCD oder ganz ohne Terminal) entfallen Bildschirmabschaltung und 4.1/4.3.

### 4.3 Bildschirm drehen (nur bei Bedarf)

Steht das Bild nach dem Einbau auf dem Kopf: in `/etc/tapgrid/config.ini` unter `[terminal]` `drehung = 180` eintragen (auch 90 oder 270) und das Terminal neu starten (`sudo systemctl restart tapgrid-terminal`). Bild und Touch werden zusammen gedreht.

### 4.4 Feste Adresse im Netzwerk

Damit die Weboberfläche immer unter derselben Adresse erreichbar ist, am einfachsten im Router (z. B. FRITZ!Box: Heimnetz → Netzwerk → Gerät → „Diesem Netzwerkgerät immer die gleiche IPv4-Adresse zuweisen“) eine feste Adresse für `tapgrid` vergeben. Alternativ direkt am Pi mit NetworkManager (Adressen an das eigene Netz anpassen):

```bash
nmcli con show                         # Namen der Verbindung ermitteln, z. B. "Wired connection 1"
sudo nmcli con mod "Wired connection 1" ipv4.method manual \
  ipv4.addresses 192.168.178.50/24 ipv4.gateway 192.168.178.1 ipv4.dns 192.168.178.1
sudo nmcli con up "Wired connection 1"
```

### 4.5 Uhrzeit

Die Buchungen sind nur so genau wie die Uhr des Pi. Mit Netzwerk stellt der Pi die Zeit automatisch über das Internet; kontrollieren mit:

```bash
timedatectl          # erwartet: Time zone: Europe/Berlin, System clock synchronized: yes
```

Ein Raspberry Pi 4 hat keine eigene Uhr mit Batterie. Startet er ohne Internet, stimmt die Zeit nicht, und alle Buchungen bis zur Synchronisation wären falsch. Deshalb bekommt der Server die DS3231 (4.6) und gibt seine Zeit an die Terminals weiter (4.7).

### 4.6 Server: DS3231 einrichten und Zeitquelle für die Terminals

In `/boot/firmware/config.txt` unter `[all]` ergänzen und neu starten:

```bash
dtoverlay=i2c-rtc,ds3231
```

Danach steht bei `i2cdetect -y 1` an Adresse 68 „UU“ (vom Treiber belegt). Die Ersatzuhr von Raspberry Pi OS entfernen und die Uhr beim Start auslesen lassen:

```bash
sudo apt install -y util-linux-extra     # enthält hwclock (fehlt in Raspberry Pi OS Lite)
sudo apt purge -y fake-hwclock
sudo hwclock -w        # aktuelle (per Internet gestellte) Zeit in die RTC schreiben
sudo hwclock -r        # prüfen
```

Den Dienst `tapgrid-rtc`, der die Systemzeit bei jedem Start aus der RTC setzt, bringt das Paket `tapgrid-raspberry` mit; `tapgrid-rolle` schaltet ihn ein (5.2).

chrony stellt die Zeit aus dem Internet, schreibt sie regelmäßig in die RTC und gibt sie an die Terminals im Netz weiter, auch wenn das Internet ausfällt. Die Vorlage kommt mit dem Paket, also nach der Installation (5.1):

```bash
sudo apt install -y chrony
sudo cp /usr/share/tapgrid-raspberry/chrony-server.conf /etc/chrony/conf.d/tapgrid.conf
sudo systemctl restart chrony
chronyc tracking       # Leap status: Normal
```

In `/etc/chrony/conf.d/tapgrid.conf` die `allow`-Zeilen auf das eigene Netz begrenzen, z. B. `allow 192.168.178.0/24`.

### 4.7 Client: Uhrzeit vom Server

Nach der Installation des Pakets (5.1):

```bash
sudo apt install -y chrony
sudo cp /usr/share/tapgrid-raspberry/chrony-client.conf /etc/chrony/conf.d/tapgrid.conf
sudo systemctl restart chrony
chronyc sources        # Zeile mit ^* zeigt auf den Server
```

In `/etc/chrony/conf.d/tapgrid.conf` steht `tapgrid.local`; bei anderem Namen oder fester IP anpassen. Live-Buchungen trägt der Server ohnehin mit seiner eigenen Uhrzeit ein; die Uhr des Clients zählt nur für Buchungen, die er während eines Netzausfalls zwischenspeichert, und für die Anzeige. Die Zeile `rtcsync` in der Datei meldet dem System, dass die Uhr gestellt ist; daran erkennt das Terminal eine sichere Uhrzeit für den Puffer (7.6).

### 4.8 Server: Remotedesktop bei Bedarf (XFCE und xrdp)

Der Server startet ohne Oberfläche; auf einem angeschlossenen Touch-Display oder LCD läuft das Terminal. Wer trotzdem einen Desktop zum Verwalten möchte (Weboberfläche im Browser auf dem Pi, Dateien, Terminalfenster), öffnet ihn nur bei Bedarf per Remotedesktop vom PC aus. Der Pi selbst zeigt dabei nichts an.

*a) Pakete installieren:* mit `--no-install-recommends`, sonst kommt der Anmeldebildschirm `lightdm` mit, der beim Start eine Oberfläche öffnen würde. `xorgxrdp` ist der Grafikteil von xrdp und muss ausdrücklich dabei sein.

```bash
sudo apt install -y --no-install-recommends xfce4 xfce4-terminal xfce4-taskmanager \
     thunar mousepad dbus-x11 xrdp xorgxrdp fonts-dejavu adwaita-icon-theme
sudo apt install -y chromium                     # Browser (optional)
```

*b) Beim Start keinen Desktop:* Der Pi bleibt im Textmodus, auch wenn später doch ein Anmeldebildschirm installiert wird.

```bash
sudo systemctl set-default multi-user.target
systemctl get-default                            # muss multi-user.target zeigen
```

*c) xrdp einrichten:* XFCE als Sitzung, Zugriff auf das Zertifikat, Dienst einschalten.

```bash
echo xfce4-session > ~/.xsession                 # für jeden Benutzer, der sich anmeldet
sudo adduser xrdp ssl-cert
sudo systemctl enable --now xrdp
systemctl status xrdp                            # active (running)
```

*d) Rückfrage „Authentifizierung erforderlich“ abstellen:* Ohne diese Regel fragt XFCE in der Remotesitzung bei jeder Anmeldung nach dem Passwort für ein „farbverwaltetes Gerät“. Datei `/etc/polkit-1/rules.d/45-xrdp-colord.rules` anlegen (`sudo nano …`):

```javascript
polkit.addRule(function(action, subject) {
    if (action.id.indexOf("org.freedesktop.color-manager.") == 0 && subject.isInGroup("sudo")) {
        return polkit.Result.YES;
    }
});
```

*e) Verbinden:* am PC mit der Remotedesktopverbindung (Windows: `mstsc`, Linux: Remmina, macOS: Windows App) zu `tapgrid` (Port 3389), Sitzung **Xorg**, Benutzer und Passwort des Pi. Abmelden über das XFCE-Menü beendet die Sitzung; nur das Fenster zu schließen lässt sie weiterlaufen.

Die Auflösung bestimmt der PC, nicht der Pi. Windows: vor dem Verbinden **Optionen einblenden → Anzeige** und die Größe wählen, mit **Speichern unter** als `.rdp`-Datei sichern; dort lassen sich auch Werte wie `desktopwidth:i:1600`, `desktopheight:i:900` und `smart sizing:i:1` (Bild passt sich der Fenstergröße an) eintragen. Remmina: im Profil **Auflösung** bzw. in der Sitzung **Dynamische Auflösungsaktualisierung**. Eine neue Auflösung gilt erst nach Abmelden über das XFCE-Menü und neuem Verbinden. Ist die Schrift zu klein: **Einstellungen → Erscheinungsbild → Schriften → DPI** erhöhen, z. B. auf 120.

Bleibt das Fenster nach der Anmeldung schwarz oder schließt sich sofort: `~/.xsession` prüfen und die Meldungen ansehen (`cat ~/.xsession-errors`, `sudo journalctl -u xrdp-sesman`). Port 3389 nur im Firmennetz freigeben, nie ins Internet.

## 5. Software installieren

tapGrid wird als deb-Paket installiert, auf dem Server genauso wie auf den Clients. `apt` holt dabei alle benötigten Bibliotheken selbst, auch die, die in Raspberry Pi OS Lite fehlen. Das Programm liegt danach unter `/usr/lib/tapgrid` und läuft als eigener Dienst-Benutzer `tapgrid`. Es spielt also keine Rolle, wie dein eigener Benutzer heißt. Wer am Programm selbst arbeiten will, installiert stattdessen aus dem Quellcode (5.8).

### 5.1 Pakete installieren

Auf jedem Pi, Server und Clients, die beiden Pakete der aktuellen Version herunterladen und installieren (Versionsnummer unter **Releases** auf GitHub):

```bash
cd ~ && V=1.1.0
wget https://github.com/franzhefekranz/tapGrid/releases/download/v$V/tapgrid_${V}_all.deb \
     https://github.com/franzhefekranz/tapGrid/releases/download/v$V/tapgrid-raspberry_${V}_all.deb
sudo apt install ./tapgrid_${V}_all.deb ./tapgrid-raspberry_${V}_all.deb
```

Das `./` vor dem Dateinamen ist wichtig, sonst sucht `apt` im Internet. Ohne Internet am Pi: die beiden Dateien am PC herunterladen und mit `scp` oder einem USB-Stick auf den Pi bringen. `tapgrid` enthält Server, Weboberfläche, Terminal-Programm und Werkzeuge; `tapgrid-raspberry` die Teile für die Hardware des Pi (RC522, LEDs, Summer, LCD, Touch-Display, Echtzeituhr, Offline-Puffer).

Nach der Installation läuft der Pi als Server: Die Ausgabe zeigt die Adresse der Weboberfläche und das erste Administrator-Passwort.

| Was | Ort |
| --- | --- |
| Programm | `/usr/lib/tapgrid` (nicht ändern, wird bei Updates ersetzt) |
| Konfiguration | `/etc/tapgrid/config.ini` (nur mit `sudo` lesbar, enthält Token und Passwörter) |
| Datenbank, erstes Passwort, Sicherungen | `/var/lib/tapgrid/` (`tapgrid.db`, `ERSTES_PASSWORT.txt`, `sicherung/`) |
| Zertifikate | `/etc/tapgrid/tls/`, Stammzertifikat zusätzlich `/etc/tapgrid/ca.crt` und `http://<Server>/ca.crt` |
| Offline-Puffer (Clients) | `/var/lib/tgpuffer` (Bereich TGPUFFER, 7.6) |
| Befehle | `tapgrid-rolle`, `tapgrid-lesertest`, `tapgrid-terminal`, `tapgrid-server`, `tapgrid-zertifikat`, `tapgrid-spiegel`, `tapgrid-puffer-einrichten` |

### 5.2 Rolle festlegen

Was der Pi tun soll, legt ein Befehl fest. Er schaltet die passenden Dienste ein und die anderen aus und trägt Modus und Anzeige in die `config.ini` ein:

| Befehl | Rolle |
| --- | --- |
| `sudo tapgrid-rolle server` | nur Server (Standard nach der Installation) |
| `sudo tapgrid-rolle server-touch` | Server und Touch-Terminal am selben Pi |
| `sudo tapgrid-rolle server-lcd` | Server und LCD-1602-Terminal am selben Pi |
| `sudo tapgrid-rolle server-tft` | Server und Farbdisplay-Terminal (ST7789) am selben Pi |
| `sudo tapgrid-rolle client-touch` | nur Touch-Terminal, bucht beim Server |
| `sudo tapgrid-rolle client-lcd` | nur LCD-Terminal, bucht beim Server |
| `sudo tapgrid-rolle client-tft` | nur Farbdisplay-Terminal (ST7789), bucht beim Server |
| `tapgrid-rolle` | zeigt Modus und eingeschaltete Dienste |

Bei den Server-Rollen sind danach Weboberfläche, nginx, die nächtliche Sicherung und die Echtzeituhr eingeschaltet, bei den Client-Rollen Terminal, Offline-Puffer und Echtzeituhr. Clients brauchen noch die Anmeldung beim Server (5.6).

### 5.3 config.ini anpassen

```bash
sudo nano /etc/tapgrid/config.ini       # speichern: Strg+O, Enter; beenden: Strg+X
```

| Abschnitt | Schlüssel | Wert | Bedeutung |
| --- | --- | --- | --- |
| terminal | name | z. B. `Eingang` | erscheint am Terminal und im Buchungsprotokoll |
| terminal | anzeige | `dsi`, `lcd1602` oder `st7789` | Touch-Display, LCD 1602 oder Farbdisplay (3.4); setzt `tapgrid-rolle` |
| terminal | lcd\_adresse | `0x27` | Adresse des LCD aus `i2cdetect -y 1` (oft `0x27` oder `0x3f`) |
| terminal | lcd | `nein` | `ja` für LCD zusätzlich zum Touch-Display |
| terminal | leser | `rc522` | `tastatur` bzw. `pcsc` für USB-Leser am PC (15.5) |
| terminal | uid\_format | `auto` | Schreibweise der Kartennummer bei USB-Lesern (15.5) |
| terminal | sperrzeit\_sekunden | `60` | gleiche Karte so lange nicht erneut buchen |
| terminal | drehung | `0` | `180` (auch 90, 270), wenn das Bild auf dem Kopf steht |
| terminal | sprache | leer | Sprache des Terminals (`de`, `en` …); leer = Standardsprache des Servers (Kapitel 11) |
| web | session\_minuten | `30` | automatische Abmeldung |
| hardware | rst\_gpio, summer\_gpio, led\_gruen\_gpio, led\_rot\_gpio | `25`, `18`, `23`, `24` | nur ändern, wenn anders verdrahtet |
| client | server\_url, token, ca\_datei | – | nur Clients, aus der Weboberfläche (5.6) |
| spiegel | aktiv, typ, … | `nein` | optional, nur Server (5.7) |

Danach den betroffenen Dienst neu starten, z. B. `sudo systemctl restart tapgrid-terminal-lcd`. `modus` (server/client) setzt `tapgrid-rolle`; die Datenbank liegt fest unter `/var/lib/tapgrid/tapgrid.db`. Kommentare am Zeilenende mit `#` oder `;` sind erlaubt.

### 5.4 Erster Administrator

Das Paket legt bei der Installation den Administrator **admin** mit einem Zufallspasswort an:

```bash
sudo cat /var/lib/tapgrid/ERSTES_PASSWORT.txt
```

Mit diesem Konto in der Weboberfläche anmelden (6.3); das Passwort muss dabei geändert werden. Danach die Datei löschen: `sudo rm /var/lib/tapgrid/ERSTES_PASSWORT.txt`. Ein vergessenes Passwort setzt `sudo -u tapgrid tapgrid-server --passwort-zuruecksetzen admin` auf ein neues Zufallspasswort zurück. Dieser Abschnitt gilt nur für den **Server**.

### 5.5 HTTPS (Server)

Die Weboberfläche und die Terminals verbinden sich nur verschlüsselt. Das Paket hat bei der Installation eine eigene Zertifizierungsstelle (CA) und damit ein Zertifikat für den Server erzeugt, ausgestellt auf den Hostnamen, `<Hostname>.local` und die IP-Adressen des Pi. nginx nimmt die Verbindungen an Port 443 an und leitet sie an die Anwendung weiter, die nur lokal lauscht; `http://` leitet auf `https://` um und liefert unter `/ca.crt` das Stammzertifikat aus.

Welche Adressen im Zertifikat stehen, und neu ausstellen (z. B. nach Wechsel der IP; die CA bleibt, Clients und PCs müssen nichts ändern):

```bash
openssl x509 -in /etc/tapgrid/tls/server.crt -noout -ext subjectAltName
sudo tapgrid-zertifikat --neu --ip 192.168.178.50 && sudo systemctl reload nginx
```

Das Server-Zertifikat gilt 825 Tage, die CA 10 Jahre.

Damit Browser keine Warnung zeigen, auf jedem Büro-PC das Stammzertifikat importieren. Es liegt unter `http://<Server>/ca.crt` (bzw. `/etc/tapgrid/tls/ca.crt`). Die Datei `ca.key` bleibt auf dem Server und wird nie weitergegeben.

| PC / Browser | So geht es |
| --- | --- |
| Windows (Edge, Chrome, meist auch Firefox) | Doppelklick auf `ca.crt` → Zertifikat installieren → Lokaler Computer → „Vertrauenswürdige Stammzertifizierungsstellen“ |
| Firefox (Windows und Linux) | Einstellungen → Datenschutz & Sicherheit → Zertifikate anzeigen → Reiter **Zertifizierungsstellen** → Importieren → Haken „Dieser CA vertrauen, um Websites zu identifizieren“ |
| Chrome/Chromium unter Linux | `chrome://certificate-manager` → Von Ihnen installiert → **Vertrauenswürdige Zertifikate** → Importieren, oder im Terminal `certutil -d sql:$HOME/.pki/nssdb -A -t "C,," -n "tapGrid CA" -i ca.crt` (Paket `libnss3-tools`) |
| Mac (Safari, Chrome) | `ca.crt` doppelklicken → Schlüsselbund **Anmeldung** → Hinzufügen; dann in der **Schlüsselbundverwaltung** „tapGrid CA“ doppelklicken → **Vertrauen** → „Bei Verwendung dieses Zertifikats: **Immer vertrauen**“ → schließen, mit Mac-Passwort bestätigen |
| iPhone / iPad (Safari) | in Safari `http://<Server>/ca.crt` öffnen → Zulassen → Einstellungen → **Profil geladen** → Installieren; danach **Einstellungen → Allgemein → Info → Zertifikatsvertrauenseinstellungen** → „tapGrid CA“ einschalten (ohne diesen Schritt bleibt die Warnung) |
| Android (Chrome) | in Chrome `http://<Server>/ca.crt` öffnen (wird heruntergeladen) → Einstellungen → Sicherheit und Datenschutz → Weitere Sicherheitseinstellungen → Verschlüsselung und Anmeldedaten → **Zertifikat installieren → CA-Zertifikat** → Datei wählen (Bezeichnungen je nach Hersteller; in den Einstellungen nach „Zertifikat“ suchen) |
| Linux systemweit (curl, Python, Terminal-Programm) | `sudo cp ca.crt /usr/local/share/ca-certificates/tapgrid-ca.crt && sudo update-ca-certificates` |

Danach den Browser ganz beenden und neu starten. Typische Stolpersteine:

- **„… nicht installiert, weil Sie den nötigen privaten Schlüssel nicht besitzen“:** Die Datei wurde unter „Ihre Zertifikate“ importiert. Sie gehört unter **Zertifizierungsstellen** bzw. **Vertrauenswürdige Zertifikate**.
- **Weiter „nicht sicher“, obwohl importiert:** Beim ersten Aufruf wurde „Risiko akzeptieren“ geklickt. Firefox merkt sich diese Ausnahme und nutzt die CA dann nicht: unter Zertifikate anzeigen → Reiter **Server** den Eintrag des Servers löschen.
- **Handy oder Mac zeigt weiter eine Warnung:** Browser bzw. Safari ganz schließen (iPhone: in der App-Übersicht nach oben wischen, Mac: ⌘Q) und die Seite neu öffnen. Auf dem iPhone ist meist der Schalter unter **Zertifikatsvertrauenseinstellungen** noch aus. Einzelheiten für Handys: 14.3.
- **Unter Linux öffnet ein Doppelklick die Datei nur im Editor:** Das ist normal, dort wird immer über den Browser bzw. die Befehle oben importiert. Firefox als Snap (Ubuntu) nutzt nur seinen eigenen Speicher.
- **Prüfen ohne Browser:** `curl --cacert ca.crt -o /dev/null -w "%{http_code}\n" https://<Server>/login` gibt `200` aus, wenn Zertifikat, CA und Adresse passen; dann liegt es nur am Browser. Die Adresse muss eine der Adressen im Zertifikat sein (`openssl x509 -in /etc/tapgrid/tls/server.crt -noout -ext subjectAltName`).

### 5.6 Client beim Server anmelden

1. Auf dem Server in der Weboberfläche als Administrator **Terminals** öffnen, Namen eingeben (z. B. „Werkstatt“), **Anlegen**.
2. Die angezeigten Zeilen (Serveradresse und Token) kopieren. Das Token erscheint nur einmal.
3. Auf dem Client die Rolle setzen, das Stammzertifikat vom Server holen und die Zeilen eintragen:

```bash
sudo tapgrid-rolle client-lcd                  # bzw. client-touch
sudo curl -o /etc/tapgrid/ca.crt http://tapgrid.local/ca.crt
sudo nano /etc/tapgrid/config.ini
```

```bash
[client]
server_url = https://tapgrid.local
token = <Token aus der Weboberfläche>
ca_datei = /etc/tapgrid/ca.crt

[terminal]
name = Werkstatt
```

`modus = client` und `anzeige` hat `tapgrid-rolle` schon eingetragen. Danach `sudo systemctl restart tapgrid-terminal-lcd` (bzw. `tapgrid-terminal`). Verbindung testen (erwartet: die Antwort mit dem Terminalnamen):

```bash
curl --cacert /etc/tapgrid/ca.crt -H "Authorization: Bearer <Token>" https://tapgrid.local/api/v1/ping
```

Statt `tapgrid.local` geht auch die feste IP des Servers; sie muss im Zertifikat stehen (5.5).

### 5.7 Optional: Spiegelung in eine externe Datenbank (Server)

Der Server arbeitet weiter mit seiner lokalen Datenbank. Der Dienst `tapgrid-spiegel` überträgt jede Änderung in etwa einer Sekunde in eine externe Datenbank, zum Auswerten oder als laufende Sicherung. Änderungen werden in SQLite protokolliert, auch wenn das Ziel gerade nicht erreichbar ist, und später nachgeholt. Passwort-Hashes, Terminal-Token, Handy-Schlüssel und der Sitzungsschlüssel werden nicht übertragen. In der externen Datenbank geänderte Werte fließen nicht zurück.

PostgreSQL vorbereiten (auf dem Datenbankserver):

```bash
sudo -u postgres psql -c "CREATE USER tapgrid_spiegel PASSWORD 'geheim';"
sudo -u postgres psql -c "CREATE DATABASE tapgrid OWNER tapgrid_spiegel;"
```

Für MariaDB entsprechend `CREATE DATABASE tapgrid; CREATE USER 'tapgrid_spiegel'@'%' IDENTIFIED BY 'geheim'; GRANT ALL ON tapgrid.* TO 'tapgrid_spiegel'@'%';`. Die Tabellen legt der Dienst selbst an.

Auf dem tapGrid-Server:

```bash
sudo apt install -y python3-psycopg2      # für MariaDB: python3-pymysql
sudo nano /etc/tapgrid/config.ini         # Abschnitt [spiegel]: aktiv = ja, typ, host, benutzer, passwort
sudo -u tapgrid tapgrid-spiegel --voll    # Erstübertragung, zeigt die Zahl der Datensätze
sudo systemctl enable --now tapgrid-spiegel
sudo -u tapgrid tapgrid-spiegel --status
```

Der Zustand steht in der Weboberfläche unter **Einstellungen → Spiegelung in externe Datenbank**: grün „Synchron“ mit Rückstand 0, rot mit Fehlermeldung, wenn das Ziel nicht erreichbar ist. Abschalten: `sudo -u tapgrid tapgrid-spiegel --aus` und `sudo systemctl disable --now tapgrid-spiegel`.

Als Ziel geht auch eine SQLite-Datei auf einem eingehängten NAS-Laufwerk (`typ = sqlite`, `datei = /mnt/nas/tapgrid_spiegel.db`; der Benutzer `tapgrid` muss dort schreiben dürfen). Getestet ist die Spiegelung mit PostgreSQL 16 und SQLite; MariaDB ist umgesetzt, aber noch nicht gegen einen echten Server geprüft.

### 5.8 Alternative: Installation aus dem Quellcode

Nur für die Arbeit am Programm selbst. Das Projekt liegt dann im eigenen Home-Ordner, und alles läuft unter dem eigenen Benutzer. Pakete aus 5.1 und Quellcode nicht gleichzeitig betreiben.

```bash
sudo apt install -y git unzip i2c-tools util-linux-extra chrony sqlite3 \
     python3-flask python3-openpyxl python3-reportlab python3-waitress python3-cryptography nginx \
     python3-pyqt6 libgbm1 libdrm2 libegl1 python3-spidev python3-gpiozero python3-lgpio python3-smbus
git clone https://github.com/franzhefekranz/tapGrid.git ~/tapgrid
cd ~/tapgrid && mkdir -p daten && cp config.example.ini config.ini
nano config.ini                            # datenbank = /home/<benutzer>/tapgrid/daten/tapgrid.db
python3 tools/init_db.py                   # fragt Benutzername und Passwort des Administrators
sudo sh tools/zertifikat.sh "$(hostname)" 192.168.178.50
sudo cp systemd/nginx-tapgrid.conf /etc/nginx/sites-available/tapgrid
sudo ln -sf /etc/nginx/sites-available/tapgrid /etc/nginx/sites-enabled/tapgrid
sudo rm -f /etc/nginx/sites-enabled/default && sudo nginx -t && sudo systemctl reload nginx
```

Die Dienstdateien in `systemd/` sind für den Benutzer `pi` geschrieben. Nach dem Kopieren die Kopien auf den eigenen Benutzer umstellen (die Dateien im Projektordner bleiben unverändert, damit `git pull` sauber durchläuft):

```bash
sudo cp systemd/tapgrid-web.service systemd/tapgrid-terminal-lcd.service /etc/systemd/system/   # nach Bedarf
sudo sed -i "s/^User=pi$/User=$USER/; s#/home/pi#$HOME#g; s/chown pi:pi/chown $USER:$USER/" /etc/systemd/system/tapgrid-*.service
sudo systemctl daemon-reload && sudo systemctl enable --now tapgrid-web tapgrid-terminal-lcd
```

Updates: `cd ~/tapgrid && git pull`, danach die Dienste neu starten. Die Befehle der folgenden Kapitel lauten dann `python3 -m zeit.rfid_mfrc522` statt `tapgrid-lesertest`, `nano ~/tapgrid/config.ini` statt `/etc/tapgrid/config.ini`, `~/tapgrid/tools/puffer_einrichten.sh` statt `tapgrid-puffer-einrichten`; die Datensicherung (8.1) per `crontab` einrichten. Umstieg auf die Pakete: 15.1.

## 6. Testen

### 6.1 RFID-Leser

Terminal-Dienst anhalten (sonst ist der Leser belegt) und den Leser direkt abfragen:

```bash
sudo systemctl stop tapgrid-terminal tapgrid-terminal-lcd
sudo tapgrid-lesertest
```

Erwartet: `RC522 Version: 0x92 – Karte vorhalten`. Originale Chips melden 0x91 oder 0x92, Nachbauten oft 0x12, 0x88 oder 0xB2; das funktioniert ebenfalls. Beim Vorhalten einer Karte erscheint `UID: 04A1B2C3` o. ä. **Diese UIDs notieren**, falls du Karten vorab zuordnen willst. Beenden mit Strg+C, danach den Dienst wieder starten (`sudo systemctl start tapgrid-terminal-lcd` bzw. `tapgrid-terminal`).

| Ausgabe | Ursache |
| --- | --- |
| `RC522 antwortet nicht (VersionReg=0x00)` oder `0xFF` | Terminal-Dienst noch aktiv; Verdrahtung nach Beschriftung prüfen (meist MISO/MOSI vertauscht, SDA nicht an Pin 24 oder 3,3 V fehlt); Stiftleiste am RC522 verlötet? RST testweise an 3,3 V. SPI-Schleifentest: MISO (Pin 21) und MOSI (Pin 19) am Pi brücken, `python3 -c "import spidev; s = spidev.SpiDev(); s.open(0, 0); print(s.xfer2([0x12, 0x34]))"` muss `[18, 52]` zeigen – dann ist der Pi in Ordnung und das Modul vermutlich defekt |
| `No such file or directory: /dev/spidev0.0` | SPI nicht aktiviert (4.2) oder kein Neustart |
| Version ok, aber keine UID | Karte ist kein 13,56-MHz-Typ (z. B. 125-kHz-Karte) oder zu weit entfernt |

### 6.2 Terminal

Nach `tapgrid-rolle` läuft das Terminal bereits als Dienst. Das Touch-Terminal erscheint bildschirmfüllend mit Uhr und dem Hinweis „Bitte Karte vorhalten“; unten steht „RFID-Leser bereit“. Das LCD zeigt Datum, Uhrzeit und „Karte vorhalten“. Eine noch nicht zugeordnete Karte vorhalten: „Karte unbekannt“, die rote LED leuchtet, der Summer gibt einen langen Ton.

![Bild 2: Terminal nach dem Start](../bilder/de/bild02.png)

Meldungen live ansehen:

```bash
journalctl -u tapgrid-terminal -f          # bzw. tapgrid-terminal-lcd
```

**LCD:** Bleibt es leer oder zeigt nur Kästchen, Kontrast am Potentiometer drehen und `lcd_adresse` prüfen (`i2cdetect -y 1`). Steht in Zeile 2 „! Server offline“, stimmen Adresse, Token oder `ca.crt` nicht (Meldung im Journal).

### 6.3 Weboberfläche

Im Browser am PC `https://<Hostname>.local` oder `https://<IP-Adresse>` öffnen (IP mit `hostname -I`) und mit `admin` und dem Passwort aus 5.4 anmelden. Die Zertifikatswarnung verschwindet, sobald das Stammzertifikat importiert ist (5.5). Dann in dieser Reihenfolge:

1. **Einstellungen**: Firmenname, Bundesland und Standardsprache eintragen, speichern.
2. **Mitarbeiter → + Neuer Mitarbeiter**: sich selbst als Test anlegen.
3. **Karten**: die in 6.2 gelesene unbekannte Karte dem Testmitarbeiter zuordnen.
4. Karte erneut vorhalten: grün „KOMMEN“.
5. In der Weboberfläche unter **Meine Zeiten** des Testmitarbeiters die Buchung prüfen.

## 7. Dienste und Autostart

Alle Teile laufen als Systemdienste unter dem Benutzer `tapgrid` und starten nach jedem Einschalten von selbst, ohne Desktop. Welche eingeschaltet sind, legt `tapgrid-rolle` fest (5.2); `tapgrid-rolle` ohne Angabe zeigt den Zustand.

| Dienst | Aufgabe |
| --- | --- |
| `tapgrid-web` + `nginx` | Weboberfläche und Schnittstelle für Terminals und Handys (Server) |
| `tapgrid-terminal` | Touch-Terminal ohne Desktop |
| `tapgrid-terminal-lcd` | LCD-1602-Terminal |
| `tapgrid-rtc` | stellt die Systemzeit beim Start aus der DS3231 |
| `tapgrid-puffer` | hängt den Offline-Puffer TGPUFFER ein (Clients, 7.6) |
| `tapgrid-sicherung.timer` | nächtliche Datensicherung (Server, 8.1) |
| `tapgrid-spiegel` | Spiegelung in eine externe Datenbank (optional, 5.7) |

Jeder Dienst startet nach einem Absturz nach 3 Sekunden neu. Zustand und Fehlermeldungen: `systemctl status <Dienst>` und `journalctl -u <Dienst> -n 50`.

### 7.1 Weboberfläche

```bash
systemctl status tapgrid-web nginx --no-pager    # erwartet: active (running)
curl -k -o /dev/null -w "%{http_code}\n" https://localhost/login     # 200 = läuft
```

`502 Bad Gateway` im Browser heißt: nginx läuft, `tapgrid-web` nicht.

### 7.2 Touch-Terminal ohne Desktop

Das Terminal zeichnet ohne Desktop direkt auf das Display: über den Grafiktreiber (Qt-Plattform `eglfs`), ohne ihn über den Bildspeicher (`linuxfb`). Es wählt das selbst. Der Dienst übernimmt die erste Textkonsole (tty1), auf dem Display erscheint also keine Anmeldung. Im Journal steht beim Start „Anzeige ohne Desktop: eglfs“.

Bleibt das Display schwarz oder bricht der Start mit „Could not open display“ ab: `sudo apt install -y libgbm1 libdrm2 libegl1` und neu starten. Hilft das nicht, mit `sudo systemctl edit tapgrid-terminal` unter `[Service]` die Zeile `Environment=QT_QPA_PLATFORM=linuxfb` ergänzen. Meldet das Terminal „Kein Bildschirm angeschlossen“, erkennt der Pi kein DSI/HDMI-Display; für ein LCD 1602 ist die Rolle `…-lcd` richtig.

### 7.3 Wartung am Terminal

5× oben links tippen beendet das Touch-Terminal; der Dienst startet es nach 3 Sekunden neu. Für Wartung per SSH anhalten und danach wieder starten:

```bash
sudo systemctl stop tapgrid-terminal          # bzw. tapgrid-terminal-lcd; Leser, LEDs und Display sind frei
sudo systemctl start tapgrid-terminal
```

Das Protokoll steht im Journal: `journalctl -u tapgrid-terminal -n 100`.

### 7.4 LCD-Terminal

Läuft auf Clients und auf einem Server mit LCD gleich (Rolle `client-lcd` bzw. `server-lcd`). Auf dem Server bucht es direkt in die Datenbank, auf Clients über HTTPS beim Server. Der Dienst schreibt keine Protokolldateien auf die SD-Karte.

```bash
journalctl -u tapgrid-terminal-lcd -f        # erwartet: „RFID-Leser bereit (RC522 v0x92)“
```

Zeigt das LCD noch eine alte Uhrzeit, schreibt kein Dienst darauf: In der `config.ini` fehlt `anzeige = lcd1602`, oder der Dienst läuft nicht.

### 7.5 Spiegel-Dienst

Einrichten und Einschalten: 5.7.

### 7.6 Client: Offline-Puffer, der einen Stromausfall übersteht

Ist der Server oder das Netz nicht erreichbar, speichert der Client Buchungen zwischen und reicht sie nach, sobald der Server wieder antwortet. Damit diese Buchungen auch einen Stromausfall oder Neustart des Clients überstehen, obwohl die SD-Karte schreibgeschützt ist (7.7), bekommt der Client einen kleinen eigenen Speicherbereich namens `TGPUFFER` (64 MB). Nur dorthin wird geschrieben, nur während eines Ausfalls, und jede Buchung wird sofort fest gespeichert.

Zwei Möglichkeiten:

**a) Partition auf der SD-Karte (empfohlen).** Client herunterfahren, SD-Karte entnehmen und mit einem USB-Kartenleser an den Server (oder einen anderen Linux-Rechner mit dem Paket `tapgrid-raspberry`) stecken. Die Karte muss vorher schon einmal im Client gestartet sein.

```bash
lsblk                                            # Kartenleser finden: Größe prüfen!
sudo tapgrid-puffer-einrichten sd /dev/sdb
```

Das Skript verkleinert die Systempartition der Karte um 64 MB und legt dahinter `TGPUFFER` an; die Daten auf der Karte bleiben erhalten. Es fragt vorher nach und verändert nie den Datenträger des laufenden Systems. Achtung am Server: Dessen SSD hängt ebenfalls an USB (meist `/dev/sda`), der Kartenleser ist dann meist `/dev/sdb`.

**b) USB-Stick.** Einen kleinen USB-Stick am Client einstecken und formatieren (löscht den Stick):

```bash
lsblk
sudo tapgrid-puffer-einrichten usb /dev/sda
```

Den Dienst `tapgrid-puffer`, der den Bereich beim Start einhängt, schaltet `tapgrid-rolle client-…` schon ein. Danach neu starten und prüfen:

```bash
sudo reboot
sudo tapgrid-puffer-einrichten status        # erwartet: TGPUFFER eingehängt … sync … data=journal
```

Der Bereich wird bewusst nicht über `/etc/fstab` eingehängt, denn das Overlay-Dateisystem würde ihn sonst ebenfalls schreibschützen. In der `config.ini` ist nichts zu ändern (`puffer = /var/lib/tgpuffer/puffer.jsonl` ist voreingestellt). Fehlt `TGPUFFER`, läuft das Terminal trotzdem und puffert nur im Arbeitsspeicher; die Statuszeile zeigt dann „Puffer nur im RAM (TGPUFFER fehlt)“.

Uhrzeit gepufferter Buchungen: Hatte der Client seit dem Start schon Kontakt zum Server, rechnet er mit dessen Uhrzeit weiter. Startet der Client während eines Ausfalls neu, ist seine Uhr nur sicher, wenn sie synchronisiert ist (4.7). Sonst merkt er sich, wie lange die Buchung zurückliegt, und datiert sie beim ersten Kontakt mit der Serverzeit. Geht auch das nicht (ein weiterer Neustart dazwischen), kommt die Buchung mit dem Hinweis „offline nachgereicht – Uhrzeit des Terminals unsicher, bitte prüfen“ an und sollte in der Monatsansicht kontrolliert werden.

### 7.7 Client: SD-Karte schreibschützen

Wenn der Client fertig eingerichtet und getestet ist, das Overlay-Dateisystem einschalten. Danach schreibt der Pi nichts mehr auf die SD-Karte außer in den Puffer-Bereich aus 7.6; alle anderen Änderungen landen im Arbeitsspeicher und sind nach einem Neustart weg. Stromausfälle können die Karte dann nicht mehr beschädigen.

```bash
sudo raspi-config     # Performance Options → Overlay File System → Ja, Boot-Partition schreibgeschützt → Ja
sudo reboot
```

Prüfen: `findmnt /` zeigt danach `overlay`, `findmnt /var/lib/tgpuffer` den Puffer-Bereich mit `rw`.

Änderungen später (Updates, neues Token, andere Serveradresse): Overlay im selben Menü ausschalten, neu starten, ändern, Overlay wieder einschalten, neu starten.

## 8. Betrieb

### 8.1 Automatische Datensicherung

Nur auf dem Server. Zusätzlich zum Backup-Knopf in der Weboberfläche (und zur Spiegelung, falls eingerichtet) sichert der Dienst `tapgrid-sicherung.timer` die Datenbank jede Nacht um 02:15 nach `/var/lib/tapgrid/sicherung` und hebt 30 Tage auf.

```bash
sudo ls -l /var/lib/tapgrid/sicherung          # vorhandene Sicherungen
sudo systemctl start tapgrid-sicherung         # sofort sichern
systemctl list-timers tapgrid-sicherung        # nächster Termin
```

Diese Sicherung liegt auf demselben Datenträger wie die Daten. Mindestens einmal pro Woche eine Kopie außerhalb des Pi ablegen (Backup-Knopf, NAS oder USB-Stick). Zurückspielen: `sudo systemctl stop tapgrid-web`, die gewünschte Datei als `/var/lib/tapgrid/tapgrid.db` kopieren, `sudo chown tapgrid:tapgrid /var/lib/tapgrid/tapgrid.db`, `sudo systemctl start tapgrid-web`.

### 8.2 Updates

Einmal im Monat außerhalb der Arbeitszeit:

```bash
sudo apt update && sudo apt full-upgrade -y && sudo reboot
```

Neue Versionen von tapGrid: die neuen Pakete herunterladen (5.1) und genauso installieren. `config.ini`, Datenbank und Zertifikate bleiben erhalten, die Dienste starten selbst neu. Auf Clients mit Schreibschutz vorher das Overlay ausschalten (7.7).

### 8.3 Zugriff absichern

Weboberfläche und Terminals sind per HTTPS verschlüsselt (5.5), die Clients prüfen das Zertifikat des Servers gegen die eigene CA. Den Port 443 trotzdem nie im Router ins Internet freigeben; für Zugriff von außen ein VPN verwenden (z. B. FRITZ!Box-VPN oder WireGuard). Ein verlorenes oder gestohlenes Terminal unter **Terminals** sofort sperren.

SSH-Zugang schützen: sicheres Passwort für den eigenen Benutzer, und wenn möglich Anmeldung per Schlüssel statt Passwort.

### 8.4 Ins Gehäuse einbauen

![Bild 3: Zuschnitt des Gehäuses (rot schneiden, blau gravieren, Logo in seinen Grautönen)](../bilder/de/e_gehaeuse_zuschnitt.png)

1. Displayrahmen hinter die Front leimen, sodass die sichtbare Fläche des Displays mittig im Fenster sitzt; Display einlegen.
2. RFID-Rahmen hinter das gravierte Kartensymbol leimen. RC522 mit der glatten Rückseite (ohne Bauteile) nach vorne an die Front legen, die Stiftleiste nach rechts zu den Funkwellen; so liegt die Antenne hinter dem Kartensymbol. Abgewinkelte Stiftleiste auf der Bauteilseite einlöten, damit keine Pins nach vorne stehen. Mit Heißkleber oder Klebepad fixieren. Lage und Maße: Bild 3b und Tabelle unten.
3. LEDs von innen in die Löcher der Front drücken (grün links bei „OK“, rot rechts bei „FEHLER“).
4. Seiten, Deckel und Boden einstecken; Deckel und Boden haben die Lüftungslöcher.
5. Netzteil- und ggf. Netzwerkkabel von unten durch die Öffnung im Boden führen (die Stecker passen durch) und anschließen. Die Kabelblende von außen darüberschieben: USB-Kabel in den schmalen, Netzwerkkabel in den breiten Schlitz. Blende mit zwei M3-Schrauben (10 mm) und Muttern innen festschrauben; danach bleibt nur Platz für die Kabel.
6. Rückwand über die Langlöcher an die Abstandsbolzen schrauben und aufstecken.
7. Zwei Schrauben im Abstand von 80 mm waagerecht in die Wand setzen (Kopf ca. 3 mm vorstehen lassen), Gehäuse mit den Schlüssellöchern einhängen und nach unten ziehen.

Montagehöhe: Kartensymbol etwa 110–130 cm über dem Boden, nicht in direkter Sonne und nicht über einem Heizkörper.

**Lage des RC522** (Maße in mm ab Außenkante der Front, Blick von vorne; gilt für Lasergehäuse und 3D-Druck):

![Bild 3b: Lage des RC522 in der Front](../bilder/de/e_rc522_masse.png)

| Gehäuse | Front außen | Platine ab oben | ab unten | ab links/rechts | Mitte (von links / von oben) | RFID-Rahmen 70,5 × 50: ab oben / links |
| --- | --- | --- | --- | --- | --- | --- |
| Touch (DSI), 2 mm und 3D-Druck | 128 × 150 | 89,2 | 21,2 | 34 | 64 / 109 | 84 / 28,8 |
| LCD, ESP32, ESP32-C3, 2 mm und 3D-Druck | 110 × 135 | 60,2 | 35,2 | 25 | 55 / 80 | 55 / 19,8 |
| Touch (DSI), 3 mm | 130 × 152 | 90,2 | 22,2 | 35 | 65 / 110 | 85 / 29,8 |
| LCD, ESP32, ESP32-C3, 3 mm | 112 × 137 | 61,2 | 36,2 | 26 | 56 / 81 | 56 / 20,8 |
| Farbdisplay (Pi, ESP32, C3), 2 mm und 3D-Druck | 110 × 150 | 75,2 | 35,2 | 25 | 55 / 95 | 70 / 19,8 |
| Farbdisplay (Pi, ESP32, C3), 3 mm | 112 × 152 | 76,2 | 36,2 | 26 | 56 / 96 | 71 / 20,8 |

Die Platine (60 × 39,5 mm) sitzt waagerecht und mittig, die Stiftleiste rechts (von vorne gesehen). Die Antennenspule liegt dann links hinter dem gravierten Kartensymbol. Die Rückseite der Front hat eine leichte Gravur als Anschlag für den RFID-Rahmen. Bei einem eigenen Gehäuse: Abstand zwischen Antenne und Außenseite höchstens etwa 5 mm Holz oder Kunststoff, kein Metall davor oder direkt dahinter; mindestens 10 mm Abstand zu Display, Pi und Kabeln. Maße für alle Varianten ausgeben: `python3 gehaeuse/rc522_masse.py --tabelle`.

**LCD-Variante** (`gehaeuse_tapgrid_lcd.svg`): Das LCD-Modul von innen mit vier M3-Schrauben an die Front schrauben, sodass der schwarze Rahmen im Ausschnitt sitzt. Der Pi sitzt quer mit Abstandsbolzen auf der Rückwand (Langlöcher): Bauteilseite nach vorne, GPIO-Leiste oben, USB-C-Buchse unten zur Kabelöffnung, USB- und Netzwerkbuchsen von vorne gesehen rechts. Die Langlöcher sind so versetzt, dass die Platine dann mittig im Gehäuse sitzt. RFID-Rahmen und LEDs wie oben.

**Farbdisplay ST7789** (`gehaeuse_tapgrid_tft.svg` mit Pi, `gehaeuse_tapgrid_esp32_tft.svg`, `gehaeuse_tapgrid_c3_tft.svg`): wie die LCD- bzw. ESP32-Gehäuse, aber 15 mm höher (110 × 150 mm). Die Front hat ein Fenster für die sichtbare Fläche (29 × 33,6 mm, Ecken gerundet).

![Bild 3c: Zuschnitt mit Farbdisplay ST7789 (110 × 150 × 44 mm)](../bilder/de/e_gehaeuse_tft.png)

1. Den Displayrahmen innen so hinter die Front leimen, dass seine Öffnung mittig um das Fenster liegt (die leichte Gravur auf der Innenseite zeigt die Lage). Die Displayplatine (31,4 × 48,6 mm) sitzt senkrecht, die Anschlussleiste unten; die Platine beginnt 9 mm unter der Oberkante (Bild 3b).
2. Das Display mit dem Glas nach vorne in den Rahmen legen: Das Glas (30,5 × 37,6 mm, Eckradius 5 mm) liegt im Rahmen an der Front an, die Platine liegt hinten auf dem Rahmen auf. Vier Schrauben M2 × 8 mm von vorne durch Front, Rahmen und die Löcher der Platine stecken (Mittenabstand 24,1 × 44 mm) und hinten mit Muttern M2 handfest anziehen – nicht zu fest, sonst biegt sich die Platine und drückt auf das Glas. Beim 3D-Druckgehäuse liegt die Platine statt auf dem Rahmen auf vier angedruckten Pfosten.
3. Die Schutzfolie vorher abziehen. Zeigt das Bild auf dem Kopf, in der `config.ini` `drehung = 180` setzen (ESP32: `TFT_DREHUNG 2` in `config.h`).
4. Vor dem Lasern die Maße am eigenen Display nachmessen: Sie stehen als `TFT_GLAS_W/H/R` (Glas), `TFT_AKTIV_W/H` (sichtbare Fläche) und `TFT_LOCH_X/Y` (Lochabstand der Platine) in `gehaeuse/gehaeuse.py`. Sitzt das Glas nicht mittig auf der Platine, den Versatz in `TFT_GLAS_DY` eintragen und die Dateien neu erzeugen (`python3 gehaeuse.py --variante tft`).

**3 mm Sperrholz statt 2 mm:** die Dateien mit der Endung `_3mm` nehmen (z. B. `gehaeuse_tapgrid_lcd_3mm.svg`, erzeugt mit `python3 gehaeuse.py --variante lcd --material 3`). Die Innenmaße bleiben gleich, das Gehäuse wird außen in jeder Richtung 2 mm größer; Zinken, Ausschnitte und Gravur passen sich an. Der RC522 liest durch 3 mm Holz genauso zuverlässig; er muss nur direkt an der Innenseite der Front anliegen. Die Schrauben des LCD-Moduls brauchen 1 mm mehr Länge.

**3D-Druck statt Laser** (`gehaeuse/3d/`): Das Gehäuse ist aus einem Stück, der Deckel (Rückwand) schnappt mit vier Rastzungen ein. Maße, Ausschnitte und Gravur sind dieselben wie beim Lasergehäuse; Display- und RFID-Rahmen sind innen an die Front angedruckt.

![Bild 3a: 3D-Druck-Gehäuse (LCD-Variante), Deckel mit Rastzungen](../bilder/de/e_gehaeuse_3d.png)

- **Dateien:** `stl/tapgrid3d_<variante>_gehaeuse_de.stl` (englische Gravur: `_en`) und `stl/tapgrid3d_<variante>_deckel.stl`, Varianten `dsi`, `lcd`, `esp32`, `c3` sowie `tft`, `esp32_tft` und `c3_tft` mit Farbdisplay. Zum Anpassen die OpenSCAD-Dateien `tapgrid3d_<variante>_<sprache>.scad`.
- **Drucken:** Gehäuse mit der Front nach unten, Deckel mit der Außenseite nach unten, beides ohne Stützen. PETG ist am besten, weil die Rastzungen darin dauerhaft federn; PLA geht auch. 0,2 mm Schichthöhe, 3 Wandlinien.
- **Farbige Schrift:** Die Gravur ist 0,6 mm tief. Mit der Farbe der Front beginnen, nach 0,6 mm (bei 0,2 mm Schichthöhe nach der 3. Schicht) auf die Schriftfarbe wechseln und zwei Schichten später zurück.
- **Zusammenbau:** Display bzw. LCD, RC522 und LEDs wie oben einsetzen; den RC522 im angedruckten Rahmen mit Heißkleber fixieren. Pi bzw. ESP32 sitzen auf dem Deckel. Kabel von unten durch die Öffnung im Boden führen und die Kabelblende (`stl/tapgrid3d_kabelblende.stl`) mit zwei M3-Schrauben und Muttern festschrauben, dann den Deckel aufsetzen und eindrücken, bis alle vier Nasen hörbar in den Fenstern der Seitenwände einrasten.
- **Öffnen:** die vier Nasen nacheinander mit einem kleinen Schraubendreher durch die Fenster nach innen drücken und den Deckel abziehen.
- **Ändern:** nach Änderungen an `gehaeuse/gehaeuse.py` die Dateien mit `python3 gehaeuse/gehaeuse3d.py` neu erzeugen; STL und Vorschaubilder rendert der Workflow „3D-Gehäuse rendern“ nach dem Push.

### 8.5 Abnahme-Checkliste

- [ ] Pi startet nach Stromunterbrechung ohne Eingriff, Terminal erscheint im Vollbild
- [ ] Display geht auch nach 15 Minuten ohne Berührung nicht aus
- [ ] Uhrzeit am Terminal stimmt (`timedatectl`: synchronized yes)
- [ ] Karte durch das Holz lesbar: grün „KOMMEN“, zweites Vorhalten nach 60 s blau „GEHEN“
- [ ] LEDs und Summer reagieren
- [ ] Unbekannte Karte erscheint unter **Karten** in der Weboberfläche
- [ ] Weboberfläche von einem Büro-PC erreichbar, Anmeldung als Admin klappt
- [ ] Firma, Bundesland, Sprache und Feiertage eingestellt, alle Mitarbeiter angelegt und Karten zugeordnet
- [ ] Zweites Admin-Konto angelegt
- [ ] Nächtliches Backup läuft (am Folgetag Datei in `/var/lib/tapgrid/sicherung` prüfen), erste Kopie außerhalb des Pi abgelegt
- [ ] Testbuchungen gelöscht bzw. Testmitarbeiter deaktiviert

Zusätzlich bei Server und Clients:

- [ ] Server läuft von der SSD (`findmnt /` zeigt `/dev/sda2`)
- [ ] `sudo hwclock -r` liefert die richtige Zeit; nach Neustart ohne Netzwerkkabel stimmt die Uhr
- [ ] Weboberfläche nur noch per `https://` erreichbar, `http://` leitet um; kein Zertifikatsfehler auf den Büro-PCs
- [ ] Jeder Client erscheint unter **Terminals** als online
- [ ] Netzwerkkabel am Client ziehen, Karte vorhalten: orange „GESPEICHERT“; Kabel wieder stecken: Buchung erscheint innerhalb von 30 s in der Weboberfläche
- [ ] Clients: `findmnt /` zeigt `overlay`, `sudo tapgrid-puffer-einrichten status` zeigt `TGPUFFER eingehängt`
- [ ] Netzwerkkabel am Client ziehen, Karte vorhalten, Client vom Strom trennen und wieder starten, Kabel stecken: Buchung kommt trotzdem an
- [ ] Spiegelung (falls eingerichtet): Einstellungen zeigen „Synchron“, neue Buchung ist in der externen Datenbank sichtbar

## 9. Fehlerbehebung

### Terminal und Hardware

| Problem | Prüfen / Lösung |
| --- | --- |
| Display bleibt schwarz | Zeilen in `config.txt` (4.1), DSI-Kabel richtig herum und verriegelt; beim Pi 5 DSI1 bzw. `,dsi0` |
| Display zeigt Bild, Touch geht nicht | Displaymodell prüfen (4.3-DSI-TOUCH-A braucht eigenen Treiber); Neustart |
| Display geht nach einigen Minuten aus | Bildschirmabschaltung aus (4.2), Neustart |
| Terminal startet nicht automatisch | `systemctl status tapgrid-terminal`, `journalctl -u tapgrid-terminal -n 50`; Display schwarz: Hinweise in 7.2 |
| „RFID-Leser Fehler“ am Terminal | Terminal stoppen und `sudo tapgrid-lesertest` ausführen (6.1) |
| Karte wird durch das Holz nicht gelesen | RC522 direkt an der Front-Innenseite? Metall in der Nähe? Karte flach und mittig halten |
| Summer/LEDs ohne Funktion | Polung der LEDs, BC547-Anschlüsse; im Journal (`journalctl -u tapgrid-terminal`) nach „GPIO-Rückmeldung deaktiviert“ suchen |
| Weboberfläche nicht erreichbar | `systemctl status tapgrid-web`, `journalctl -u tapgrid-web -n 50`; IP-Adresse mit `hostname -I` prüfen; `.local`-Namen funktionieren nicht in jedem Netz, dann die IP verwenden |
| Uhrzeit falsch | `timedatectl`; Internetzugang; Pi 4 ohne Internet: RTC-Modul (4.5) |
| Admin-Passwort vergessen | `sudo -u tapgrid tapgrid-server --passwort-zuruecksetzen admin` (zeigt ein neues Zufallspasswort) |

### Server, Clients und Netzwerk

| Problem | Prüfen / Lösung |
| --- | --- |
| Client: „Server NICHT erreichbar – Zertifikat ungültig“ | `ca.crt` fehlt oder stammt von einer anderen CA; Serveradresse muss zum Zertifikat passen (Name oder IP aus 5.5) |
| Client: „Terminal am Server nicht freigegeben“ | Token falsch oder Terminal gesperrt (Weboberfläche → **Terminals**) |
| Client puffert, obwohl der Server läuft | `curl`-Test aus 5.6; nginx läuft? (`systemctl status nginx`) |
| Änderungen am Client weg nach Neustart | Overlay ist an (gewollt); zum Ändern ausschalten (7.7) |
| Statuszeile „Puffer nur im RAM“ | `sudo tapgrid-puffer-einrichten status`; `systemctl status tapgrid-puffer`; Bereich anlegen (7.6) |
| Buchung mit „Uhrzeit des Terminals unsicher“ | Client war offline, wurde neu gestartet und hatte keine gestellte Uhr; Zeit prüfen und korrigieren |
| LCD bleibt leer oder zeigt alte Uhrzeit | Kontrast-Potentiometer, `i2cdetect -y 1`, `anzeige = lcd1602` und `lcd_adresse` in `/etc/tapgrid/config.ini`, `journalctl -u tapgrid-terminal-lcd` |
| `hwclock: command not found` | `sudo apt install -y util-linux-extra` |
| `hwclock: Cannot access the Hardware Clock` | Zeile `dtoverlay=i2c-rtc,ds3231` fehlt oder I²C-Verkabelung |
| Spiegelung rot in den Einstellungen | Zugangsdaten in `[spiegel]`, Firewall/Port der externen Datenbank, `journalctl -u tapgrid-spiegel -n 50` |
| Browser zeigt „502 Bad Gateway“ | nginx läuft, die Anwendung nicht: `systemctl status tapgrid-web` |

Nützliche Befehle:

```bash
hostname -I                               # IP-Adresse des Pi
vcgencmd measure_temp                     # Temperatur (im Gehäuse unter 70 °C)
vcgencmd get_throttled                    # 0x0 = Stromversorgung in Ordnung
journalctl -u tapgrid-terminal -f              # bzw. tapgrid-terminal-lcd
```

Quellen für die Display-Einrichtung: [Waveshare-Wiki 4.3inch DSI LCD](https://waveshare.com/wiki/4.3inch_DSI_LCD), [Waveshare-Wiki 43H-800480](https://waveshare.com/wiki/43H-800480-IPS).

## 10. PC als Server oder Terminal (Windows und Linux)

Server und Terminals müssen keine Raspberry Pis sein. Jeder Windows- oder Linux-PC kann Server sein, als Stempelstation mit USB-Leser dienen oder beides. Alle Arten lassen sich mischen: Ein Windows-Server bedient Pi-Terminals, ESP32-Terminals, Handys und PC-Terminals genauso wie ein Pi-Server, denn alle buchen über dieselbe HTTPS-Schnittstelle.

| Aufgabe | Windows 10/11 | Linux-PC (Debian, Ubuntu, Mint) |
| --- | --- | --- |
| Server | Installer mit Aufgabe „Server“ (10.2) | deb-Paket (10.3) |
| Server, der selbst stempelt | dazu das Terminal-Programm (10.2, Schritt 8) | `sudo tapgrid-rolle pc-terminal` (10.3) |
| nur Terminal, bucht beim Server | Installer ohne „Server“ (10.4) | deb-Paket + `sudo tapgrid-rolle client` (10.5) |

Pakete herunterladen: Kapitel 15. Leser für PCs: 15.5.

### 10.1 Was ein Server-PC braucht

- **Läuft immer**, solange gestempelt wird: kein Energiesparmodus, kein Ruhezustand. Fällt der Server aus, puffern die Terminals und reichen nach, die Weboberfläche ist aber weg.
- **Feste IP-Adresse** im Firmennetz (im Router dem PC immer dieselbe Adresse geben). Terminals und Handys sprechen den Server über diese Adresse an, und sie steht im Zertifikat.
- **Firewall** offen für TCP 443 (HTTPS) und 80 (Stammzertifikat, Weiterleitung), für Pi-Terminals zusätzlich UDP 123 (Uhrzeit).
- **Datensicherung:** Die Pakete sichern die Datenbank jede Nacht um 02:15 und heben 30 Tage auf. Diese Sicherungen liegen auf demselben PC – den Sicherungsordner zusätzlich in die vorhandene Datensicherung (NAS, Server-Backup) aufnehmen.
- **Uhrzeit:** Der Server stempelt mit seiner Uhrzeit. Windows und Linux stellen sie selbst über das Internet bzw. die Domäne. Pi-Terminals holen ihre Uhrzeit vom Server (4.7); dafür muss der PC Zeitserver sein (10.2 Schritt 6, 10.3 Schritt 4).

Ein vorhandener Firmenserver eignet sich gut, wenn er ohnehin dauernd läuft und gesichert wird. Eine virtuelle Maschine ist nicht nötig: tapGrid läuft direkt unter Windows oder Linux.

### 10.2 Windows-PC als Server

1. Dem PC im Router eine feste Adresse geben, z. B. `192.168.178.20`.
2. `tapGrid-Setup-<Version>.exe` als Administrator ausführen und die Aufgaben **Server auf diesem PC**, **Stammzertifikat vertrauen** und **Firewall öffnen** angehakt lassen (Einzelheiten 15.3).
3. Am Ende zeigt der Editor das erste Passwort; der Browser öffnet `https://localhost/`. Mit `admin` und diesem Passwort anmelden, neues Passwort vergeben, Datei `C:\ProgramData\tapGrid\ERSTES_PASSWORT.txt` löschen.
4. In der Weboberfläche Firma, Bundesland und Mitarbeiter anlegen (Bedienungsanleitung, Kapitel 4 und 5).
5. **Energieoptionen:** Einstellungen → System → Netzbetrieb und Energiesparen → Bildschirm darf ausgehen, aber **Energiesparmodus: Nie**. Windows-Updates mit Neustart in die Nacht legen (Einstellungen → Windows Update → Erweiterte Optionen → Nutzungszeit). Nach einem Neustart startet der Server von selbst, auch ohne Anmeldung.
6. **Zeitserver für Pi-Terminals** (nur nötig, wenn Pi-Terminals dazukommen) – in einer PowerShell als Administrator:

```bash
reg add HKLM\SYSTEM\CurrentControlSet\Services\W32Time\TimeProviders\NtpServer /v Enabled /t REG_DWORD /d 1 /f
reg add HKLM\SYSTEM\CurrentControlSet\Services\W32Time\Config /v AnnounceFlags /t REG_DWORD /d 5 /f
sc.exe config w32time start= auto
net stop w32time; net start w32time
netsh advfirewall firewall add rule name="tapGrid Zeit" dir=in action=allow protocol=UDP localport=123
```

Auf den Pi-Terminals in `/etc/chrony/conf.d/tapgrid.conf` statt `tapgrid.local` die IP des PCs eintragen (4.7).
7. **Datensicherung:** jede Nacht nach `C:\ProgramData\tapGrid\daten\sicherung` (geplante Aufgabe „tapGrid Sicherung“), sofort über Startmenü → tapGrid → **Jetzt sichern**. Diesen Ordner in die Firmensicherung aufnehmen.
8. **Am Server-PC selbst stempeln:** USB-Leser anschließen und **tapGrid Terminal** starten. Es bucht direkt in die Datenbank, ohne Token. Für einen Stempel-PC am Eingang beim Installieren **Terminal bei der Anmeldung starten** anhaken und in der `config.ini` `vollbild = ja` setzen (Beenden mit Strg+Q).

Danach die Terminals anlegen (5.6) und Handys einrichten (Kapitel 14) – mit der IP des PCs, z. B. `https://192.168.178.20`.

### 10.3 Linux-PC als Server

1. Feste Adresse wie in 10.2 Schritt 1.
2. Paket installieren: `sudo apt install ./tapgrid_<Version>_all.deb`. Die Ausgabe zeigt Adresse und erstes Passwort (auch in `/var/lib/tapgrid/ERSTES_PASSWORT.txt`). Anmelden, Passwort ändern, Datei löschen.
3. **Firewall** (falls `ufw` aktiv ist):

```bash
sudo ufw allow 80/tcp && sudo ufw allow 443/tcp && sudo ufw allow 123/udp
```

4. **Zeitserver für Pi-Terminals:** `sudo apt install chrony`, dann in `/etc/chrony/conf.d/tapgrid.conf` die Zeilen `allow 192.168.0.0/16` und `local stratum 10` eintragen (Netz anpassen) und `sudo systemctl restart chrony`.
5. **Ruhezustand abschalten** (Desktop-PCs schlafen sonst ein):

```bash
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
```

6. **Datensicherung:** jede Nacht nach `/var/lib/tapgrid/sicherung` (Timer `tapgrid-sicherung.timer`), sofort mit `sudo systemctl start tapgrid-sicherung`. Den Ordner in die Firmensicherung aufnehmen.
7. **Am Server-PC selbst stempeln:** `sudo tapgrid-rolle pc-terminal`, dann in der Weboberfläche unter **Terminals** ein Terminal anlegen und dessen Token in `/etc/tapgrid/config.ini` unter `[client]` eintragen. Den eigenen Benutzer in die Gruppe `tapgrid` aufnehmen (`sudo adduser $USER tapgrid`, neu anmelden) und **tapGrid Terminal** aus dem Startmenü starten. Unter Linux bucht das Terminal am Server über HTTPS wie ein Client, weil nur der Dienst die Datenbank beschreiben darf.

**Einzelplatz-Notebook (Variante D, 0.6):** Ein Notebook ist kein Dauer-Server; deshalb gelten hier Abweichungen:

- Windows: im Installer zusätzlich die Aufgabe **Einzelplatz für Selbstständige** anhaken. Linux: nach der Installation `sudo tapgrid-server --einrichten --einzelplatz`. Beides schaltet Einzelplatzmodus, Mobil stempeln, Aufträge und Montagetage ein; nachträglich auch unter **Einstellungen → Einzelplatz** (Bedienungsanleitung 5.3).
- Eine feste IP-Adresse ist nicht nötig, Zeitserver, Terminals und das Abschalten des Ruhezustands entfallen (Schritte 1, 4–6 bzw. 1, 3–5 überspringen; die Firewall für 443/tcp bleibt offen).
- Wechselt das Netz (Büro-WLAN, Handy-Hotspot), nimmt der Server die neue IP-Adresse binnen 30 Sekunden ins Zertifikat auf, unter Linux über einen NetworkManager-Hook. Die aktuellen Adressen stehen unter **Mobil stempeln**. Im Hotspot ist das Notebook ein Gast im Netz des Handys; das Handy erreicht es unter der dort angezeigten Adresse (meist `192.168.43.x` oder `172.20.10.x`). Findet die App sie nicht von selbst, trägt man sie einmal in der App ein (Bedienungsanleitung 3.7).
- Ohne gemeinsames Netz: Datei aus der Handy-App exportieren und am Notebook einlesen (Bedienungsanleitung 4.11).

### 10.4 Windows-PC als Terminal

1. Auf dem **Server** in der Weboberfläche **Terminals** → Name (z. B. „Büro Empfang“) → **Anlegen**; Serveradresse und Token notieren (5.6).
2. Auf dem Terminal-PC `tapGrid-Setup-<Version>.exe` ausführen, **Server auf diesem PC** abhaken, **Terminal bei der Anmeldung starten** anhaken.
3. Stammzertifikat des Servers holen: im Browser `http://<Server>/ca.crt` öffnen (Pi-Server, Linux-Server oder Windows-Server) und die Datei als `C:\ProgramData\tapGrid\ca.crt` speichern. Lädt sie nicht, `https://<Server>/ca.crt` nehmen und die Warnung einmal bestätigen.
4. Startmenü → tapGrid → **Konfiguration bearbeiten** und ändern:

```bash
[allgemein]
modus = client

[client]
server_url = https://192.168.178.20
token = <Token aus Schritt 1>
ca_datei = C:\ProgramData\tapGrid\ca.crt

[terminal]
name = Büro Empfang
leser = tastatur        ; oder pcsc (15.5)
vollbild = ja           ; Stempel-PC am Eingang
```

5. **tapGrid Terminal** starten; die Statuszeile unten zeigt den Leser und die Verbindung zum Server. Eine Karte vorhalten. Unbekannte Karten erscheinen auf dem Server unter **Karten**.

Ohne Netz puffert das Terminal in `C:\ProgramData\tapGrid\puffer.jsonl` und reicht nach. Die Uhrzeit des PCs stellt Windows; gepufferte Buchungen tragen die Zeit des PCs.

### 10.5 Linux-PC als Terminal

1. Terminal auf dem Server anlegen wie in 10.4 Schritt 1.
2. Auf dem PC:

```bash
sudo apt install ./tapgrid_<Version>_all.deb
sudo tapgrid-rolle client
sudo curl -o /etc/tapgrid/ca.crt http://<Server>/ca.crt
sudo adduser $USER tapgrid           # danach ab- und wieder anmelden
sudo nano /etc/tapgrid/config.ini    # [client] server_url, token; [terminal] name, leser
```

3. **tapGrid Terminal** aus dem Startmenü starten. Automatisch bei der Anmeldung: `mkdir -p ~/.config/autostart && cp /usr/share/applications/tapgrid-terminal.desktop ~/.config/autostart/`.

`tapgrid-rolle client` schaltet Weboberfläche und nginx auf diesem PC ab und legt den Offline-Puffer in `/var/lib/tapgrid-puffer` an. PC/SC-Leser: 15.2.

## 11. Sprachen

tapGrid ist vollständig übersetzbar: Weboberfläche, Terminal (Touch und LCD), Exporte und diese Anleitungen. Mitgeliefert sind Deutsch und Englisch. Weitere Sprachen lassen sich ohne Programmierkenntnisse ergänzen, auch mit einem Online-Übersetzer.

### 11.1 Sprache einstellen

| Wo | Einstellung |
| --- | --- |
| Weboberfläche | Sprachauswahl unten auf jeder Seite oder unter **Passwort**; ohne eigene Wahl die Browsersprache, sonst die Standardsprache |
| Standardsprache | Weboberfläche → **Einstellungen → Standardsprache** |
| Terminal | folgt der Standardsprache des Servers; eigene Sprache mit `sprache = en` im Abschnitt `[terminal]` der `config.ini` |
| Exporte | in der Sprache der Person, die exportiert |

### 11.2 Wo die Texte stehen

Alle Texte liegen als Tabellen im Ordner `i18n/`: eine Zeile je Text, eine Spalte je Sprache. Die Dateien sind CSV (UTF-8, Semikolon) und lassen sich direkt mit Excel oder LibreOffice Calc öffnen und speichern.

| Datei | Inhalt |
| --- | --- |
| `i18n/texte.csv` | Weboberfläche, Terminal, LCD und Exporte; Spalten `schluessel`, `bereich`, `max`, `hinweis`, danach je Sprache eine Spalte |
| `i18n/anleitung_bedienung.csv` | Bedienungsanleitung, ein Absatz, Listenpunkt oder eine Tabellenzeile je Zeile |
| `i18n/anleitung_einrichtung.csv` | Einrichtungsanleitung |

Regeln für Übersetzungen:

- Text in geschweiften Klammern wie `{name}` oder `{n}` ist ein Platzhalter und bleibt unverändert; `\n` ist ein Zeilenumbruch.
- Spalte `max`: höchstens so viele Zeichen (das LCD 1602 hat 16 Zeichen je Zeile).
- Zeilen mit dem Bereich `format` sind Datums- und Zahlenformate wie `%d.%m.%Y`: nur Reihenfolge und Trennzeichen anpassen.
- In den Anleitungen bleiben Markdown-Zeichen erhalten: `**fett**`, `` `Code` `` und Links `[Text](Adresse)`; übersetzt wird nur der Text.
- Leere Zellen zeigen den deutschen Text.

### 11.3 Neue Sprache mit einem Online-Übersetzer

Beispiel Französisch. Auf einem PC mit Python 3 und `openpyxl` oder direkt auf dem Server im Projektordner:

1. Sprache anlegen: `python3 tools/sprachen.py neu fr "Français"`. Das fügt in allen Tabellen die Spalte `fr` hinzu.
2. Zu übersetzende Texte exportieren: `python3 tools/sprachen.py export fr`. Es entstehen `uebersetzung/fr.xlsx` (nur Spalte A mit den deutschen Texten, ohne Schlüssel) und `uebersetzung/fr.zuordnung.json`.
3. `fr.xlsx` bei einem Online-Übersetzer hochladen, z. B. DeepL (**Dateien übersetzen**) oder Google Übersetzer (**Dokumente**), Zielsprache wählen und die übersetzte Datei herunterladen. Zeilen dabei nicht umsortieren oder löschen.
4. Zurückholen: `python3 tools/sprachen.py import fr uebersetzung/fr_uebersetzt.xlsx`. Das Werkzeug schreibt die Texte in die Spalte `fr` und warnt, wenn ein Platzhalter verändert wurde.
5. Prüfen: `python3 tools/sprachen.py pruefen --ausfuehrlich`. Gemeldete Zellen (kaputte Platzhalter, zu lange LCD-Texte) in Excel von Hand korrigieren.
6. In `texte.csv` die Zeilen `format.*` für die Sprache anpassen, z. B. `%d/%m/%Y` und `,` als Dezimalzeichen.
7. Anleitungen erzeugen: `python3 tools/sprachen.py anleitungen`. Das schreibt `docs/anleitung/fr/`.
8. Weboberfläche neu starten (`sudo systemctl restart tapgrid-web`): „Français“ erscheint in der Sprachauswahl. Die neue Version auch auf die Terminals kopieren (8.2).

Befehle in den Codeblöcken der Anleitungen werden nicht maschinell übersetzt; sie erscheinen in der englischen Fassung, bis jemand die Zellen von Hand füllt. Kostenlose Online-Übersetzer begrenzen die Dateigröße; dann mit `--teil texte`, `--teil bedienung` und `--teil einrichtung` einzeln exportieren und importieren. Mit `python3 tools/sprachen.py liste` sehen Sie, wie vollständig jede Sprache ist.

### 11.4 Ohne Werkzeug: direkt in Excel

1. `i18n/texte.csv` mit Excel öffnen (Doppelklick genügt, Umlaute bleiben erhalten).
2. Rechts eine neue Spalte anlegen und in Zeile 1 den Sprachcode eintragen, z. B. `fr`.
3. Spalte `de` markieren, kopieren, in das Textfeld eines Online-Übersetzers einfügen, das Ergebnis kopieren und ab Zeile 2 in die neue Spalte einfügen. Bei sehr vielen Zeilen in Blöcken arbeiten.
4. In der Zeile `sprache.name` den Namen der Sprache eintragen (`Français`) und die Zeilen `format.*` anpassen.
5. Speichern als **CSV UTF-8 (durch Trennzeichen getrennt)**. tapGrid erkennt Semikolon und Komma als Trennzeichen.
6. `python3 tools/sprachen.py pruefen` ausführen.

Bei den Anleitungs-Tabellen geht es genauso; danach `python3 tools/sprachen.py anleitungen`.

### 11.5 Anleitungen, Bilder und PDFs

- Vorlage sind die deutschen Anleitungen in `docs/anleitung/de/`. Nach Änderungen dort `python3 tools/sprachen.py anleitungen` ausführen: Neue oder geänderte Absätze erscheinen in den Tabellen mit leerer Übersetzung, unveränderte behalten ihre Übersetzung.
- Bilder: Liegt ein Bild gleichen Namens in `docs/anleitung/bilder/<sprache>/`, wird es statt des deutschen verwendet. Screenshots der Weboberfläche und die Terminalbilder erzeugt `python3 tools/screenshots.py fr` mit Testdaten in der jeweiligen Sprache (braucht Playwright und Chrome, siehe Kopf der Datei).
- PDFs: `python3 tools/anleitungen_pdf.py` baut für jede Sprache beide Anleitungen nach `dist/anleitungen/`. Auf GitHub erledigt das der Workflow **Anleitungen als PDF** bei jeder Änderung unter `docs/anleitung/` oder `i18n/`.

### 11.6 Grenzen

- Das LCD 1602 kennt nur lateinische Buchstaben und deutsche Umlaute; Akzente werden weggelassen (é → e), andere Schriften erscheinen als „?“.
- Der PDF-Export nutzt die Schrift DejaVu Sans, wenn sie installiert ist (Paket `fonts-dejavu-core`, auf Raspberry Pi OS vorhanden). Damit gehen auch Griechisch und Kyrillisch; für Chinesisch, Japanisch oder Arabisch fehlt die Schrift.
- Feiertage und Pausenregeln folgen deutschem Recht, unabhängig von der Sprache.

## 12. ESP32-Terminal (WLAN)

Statt eines Raspberry Pi kann auch ein ESP32 als Client-Terminal dienen. Er bucht wie die Pi-Clients per HTTPS mit eigenem Token beim Server, zeigt die Meldungen auf einem LCD 1602 und gibt dieselben Signale über LEDs und Summer. Vorteile: Bauteile für etwa 15 €, kein Betriebssystem und keine SD-Karte, Start in wenigen Sekunden, und gepufferte Buchungen überstehen im Flash-Speicher auch einen Stromausfall. Ein Touch-Display gibt es in dieser Variante nicht.

| Teil | Hinweis |
| --- | --- |
| ESP32 DevKit (ESP32-WROOM-32, 30 oder 38 Pins) | mit USB-Anschluss; „ESP32 Dev Module“ in der Arduino IDE; kleiner und günstiger: ESP32-C3 Super Mini (12.7) |
| RC522 RFID-Modul 13,56 MHz | wie beim Pi |
| LCD 1602 mit I²C-Adapter (PCF8574) | Adresse 0x27 oder 0x3F |
| Pegelwandler I²C (BSS138, 2 Kanäle) | oder die Pull-up-Widerstände auf dem LCD-Adapter entfernen |
| LED grün und rot, 2× 330 Ω, BC547, 1 kΩ, Summer 5 V | wie beim Pi |
| USB-Netzteil 5 V / 1 A und USB-Kabel | Micro-USB oder USB-C, je nach Board |
| Gehäuse `gehaeuse_tapgrid_esp32.svg` | 110 × 135 × 38 mm, 2 mm Sperrholz |

### 12.1 Verdrahtung

![Bild 4: Schaltplan des ESP32-Terminals](../bilder/de/e_esp32_schaltplan.png)

Der ESP32 arbeitet mit 3,3 V. Der RC522 hängt deshalb an 3V3. Das LCD braucht 5 V (Pin VIN bzw. 5V, kommt vom USB-Anschluss), seine I²C-Leitungen ziehen die Widerstände auf dem Adapter aber auf 5 V hoch. Dazwischen gehört ein Pegelwandler, oder die beiden Pull-up-Widerstände auf dem Adapter werden entfernt; die internen Pull-ups des ESP32 genügen für die kurze Leitung. Die GPIO-Nummern stehen auf der Platine; die Lage der Pins unterscheidet sich zwischen 30- und 38-Pin-Boards.

**Farbdisplay ST7789 statt LCD 1602:** In `config.h` die Zeile `#define ANZEIGE_ST7789` aktivieren und in der Arduino IDE zusätzlich die Bibliotheken „Adafruit ST7735 and ST7789 Library“ und „Adafruit GFX Library“ installieren. Das Display hängt mit eigenem CS am SPI-Bus des RC522 und braucht weder Pegelwandler noch I²C. Es zeigt dieselben Bildschirme wie am Pi (Bild 1d); Umlaute werden umschrieben (ä → ae), weil die Schriften der Bibliothek nur ASCII kennen.

| Display | ESP32 DevKit | ESP32-C3 Super Mini |
| --- | --- | --- |
| VCC, GND | 3V3, GND | 3V3, GND |
| SCL, SDA | GPIO18, 23 (wie RC522 SCK, MOSI) | GPIO4, 6 (wie RC522 SCK, MOSI) |
| CS | GPIO13 | GPIO9 (statt LCD-SCL) |
| DC | GPIO4 | GPIO8 (statt LCD-SDA) |
| RES | GPIO16 | an 3V3 |
| BLK | GPIO17 | an 3V3 |

Größe und Lage stellen `TFT_BREITE`, `TFT_HOEHE` und `TFT_DREHUNG` in `config.h` ein.

### 12.2 Server vorbereiten

1. Das Server-Zertifikat muss die IP-Adresse des Servers enthalten (Abschnitt 5.5, zweiter Parameter von `zertifikat.sh`). Der ESP32 kann `.local`-Namen nicht auflösen; er verbindet sich über die feste IP-Adresse.
2. In der Weboberfläche unter **Terminals** ein neues Terminal anlegen (z. B. „ESP32 Werkstatt“) und das Token notieren.
3. Den Inhalt von `/etc/tapgrid/tls/ca.crt` anzeigen und kopieren: `cat /etc/tapgrid/tls/ca.crt`.

### 12.3 Firmware aufspielen

1. Arduino IDE 2 installieren, unter **Datei → Einstellungen → Zusätzliche Boardverwalter-URLs** `https://espressif.github.io/arduino-esp32/package_esp32_index.json` eintragen und im Boardverwalter **esp32** von Espressif installieren (Version 3.0 oder neuer).
2. Im Bibliotheksverwalter **MFRC522** und **LiquidCrystal I2C** (Frank de Brabander) installieren.
3. Den Ordner `client_esp32/tapgrid_esp32/` öffnen, `config.example.h` nach `config.h` kopieren und ausfüllen: WLAN, `SERVER_URL` mit der IP-Adresse, `NTP_SERVER`, Token, Name und den Inhalt von `ca.crt`.
4. Board **ESP32 Dev Module** und den USB-Port wählen, **Hochladen**.
5. Im seriellen Monitor (115200 Baud) erscheinen I²C-Adresse des LCD, Version des RC522, WLAN-Adresse und Uhrzeit. Ist die LCD-Adresse nicht 0x27, `LCD_ADRESSE` in `config.h` ändern und erneut hochladen.

Das Terminal zeigt danach Datum, Uhrzeit und „Karte vorhalten“; unter **Terminals** erscheint es als online. Die Sprache folgt der Standardsprache des Servers, außer `SPRACHE` in `config.h` ist gesetzt. Nach Änderungen an den LCD-Texten in `i18n/texte.csv` erzeugt `python3 tools/esp32_texte.py` die Datei `texte.h` neu; danach die Firmware neu hochladen.

### 12.4 Verhalten im Betrieb

| Situation | Anzeige |
| --- | --- |
| Ruhezustand | Wochentag, Datum, Uhrzeit; darunter die Begrüßung aus den Einstellungen oder „Karte vorhalten“ |
| Buchung | wie am LCD-Terminal mit Pi: Art, Uhrzeit, Name, danach Heute und Saldo |
| Server nicht erreichbar | „Gespeich.“ mit Uhrzeit; im Ruhezustand „Puffer: n“. Bis zu 300 Buchungen bleiben im Flash und werden alle 15 Sekunden nachgereicht, sobald der Server wieder antwortet |
| Kein WLAN | „! WLAN fehlt“; der ESP32 verbindet sich selbstständig neu |
| Keine Uhrzeit | „Uhrzeit fehlt“: Ohne Uhrzeit kann er nicht puffern; NTP-Server und Netz prüfen |

Den Ablauf der Firmware zeigt Bild 12a als Programmablaufplan: `setup()` läuft einmal nach dem Einschalten, `loop()` danach ununterbrochen, `karteGelesen()` bei jeder neuen Karte. Ausführlich kommentiert ist er in `client_esp32/tapgrid_esp32/tapgrid_esp32.ino`, Hintergründe stehen in `docs/ENTWICKLER.md`.

![Bild 12a: Programmablaufplan der ESP32-Firmware](../bilder/de/e_esp32_ablauf.png)

### 12.5 Gehäuse

![Bild 5: Zuschnitt des ESP32-Gehäuses (110 × 135 × 38 mm)](../bilder/de/e_gehaeuse_esp32.png)

Die Front ist dieselbe wie bei der LCD-Variante. Auf die Innenseite der Rückwand werden die drei Halteleisten geleimt: mittig hinter dem RFID-Feld, das offene Ende nach unten. Das ESP32-Board dient beim Leimen als Lehre. Das Board liegt mit den Stiftleisten nach vorne zwischen den Leisten und wird mit einem Tropfen Heißkleber gesichert. Das USB-Kabel läuft nach unten durch die Kabelöffnung im Boden und die Kabelblende.

### 12.6 Fehlerbehebung

| Problem | Prüfen / Lösung |
| --- | --- |
| LCD bleibt leer oder zeigt Kästchen | Kontrastregler am Adapter, `LCD_ADRESSE`, Pegelwandler bzw. Pull-ups |
| „! Server offline“, serieller Monitor meldet einen SSL-Fehler | `ca.crt` vollständig eingefügt? IP-Adresse in `SERVER_URL` steht im Zertifikat? Uhrzeit vorhanden? |
| „Fehler HTTP 401“ | Token falsch oder Terminal gesperrt (Weboberfläche → **Terminals**) |
| Karte wird nicht gelesen | RC522 an 3V3, SPI-Leitungen nach Schaltplan; serieller Monitor zeigt die Version (0x00 oder 0xFF = Verdrahtung) |
| „Uhrzeit fehlt“ | `NTP_SERVER` muss erreichbar sein; chrony auf dem Server erlaubt das eigene Netz (4.6) |
| ESP32-C3 Super Mini findet das WLAN nicht oder verliert es | `WLAN_SENDELEISTUNG` in `config.h` (12.7); Stiftleiste an Pin 21 nicht bestücken; näher an den Access Point |

### 12.7 ESP32-C3 Super Mini statt ESP32 DevKit

Der ESP32-C3 Super Mini (etwa 22 × 18 mm, USB-C) reicht ebenfalls: Er hat genug Speicher für HTTPS und den Flash-Puffer und 13 nutzbare GPIOs, von denen das Terminal 10 braucht. Die Firmware ist dieselbe; in `config.h` wird nur die Zeile `#define BOARD_C3_SUPERMINI` aktiviert.

| Anschluss | ESP32-C3 Super Mini |
| --- | --- |
| RC522 SCK, MISO, MOSI, SDA (CS), RST | GPIO4, 5, 6, 7, 10 – RC522 an 3V3 |
| LCD SDA, SCL | GPIO8, 9 über den Pegelwandler; LCD-VCC an 5V |
| LED grün, rot | GPIO0, 1 (je 330 Ω) |
| Summer | GPIO3 → 1 kΩ → BC547 |
| frei lassen | GPIO2 (Boot-Pin), GPIO20/21 (UART; Pin 21 liegt am Quarz) |

GPIO8 und GPIO9 sind Boot-Pins und müssen beim Start auf high liegen; die Pull-ups des I²C-Busses sorgen dafür. In der Arduino IDE das Board **ESP32C3 Dev Module** wählen und **USB CDC On Boot: Enabled** einstellen, sonst bleibt der serielle Monitor leer.

**WLAN:** Viele Super-Mini-Boards haben eine schwache Antenne und verlieren bei voller Sendeleistung die Verbindung. Die Firmware stellt deshalb 8,5 dBm ein (`WLAN_SENDELEISTUNG` in `config.h`); bei gutem Empfang geht auch mehr. Hilft das nicht: die Stiftleiste an Pin 21 weglassen, das Terminal näher am Access Point montieren oder ein Board einer anderen Charge nehmen. Beim Kauf auf Boards mit Flash-Speicher achten (es gibt Exemplare ohne).

**Gehäuse:** `gehaeuse_tapgrid_c3.svg` (Laser) bzw. `gehaeuse/3d/stl/tapgrid3d_c3_*.stl` (3D-Druck) – wie die ESP32-Variante, nur mit kleinerer Halterung für das Board, USB-C nach unten.

## 13. Schaltpläne (KiCad)

Alle Schaltungen gibt es zusätzlich als KiCad-Projekt (KiCad 8 oder 9) im Ordner `schaltplan/kicad/`, mit eigener Bauteilbibliothek `tapgrid.kicad_sym`. Verbunden wird über Netzlabels: gleiche Namen sind miteinander verbunden. Die Pinbelegung ist dieselbe wie in Kapitel 3 und 12; die elektrische Regelprüfung (ERC) meldet keine Fehler.

- **Ansehen und drucken:** `schaltplan/kicad/export/tapGrid_Schaltplaene_de.pdf` enthält alle Pläne (englisch: `tapGrid_schematics_en.pdf`), dazu je Plan eine SVG-Datei.
- **Farbdisplay ST7789:** Dieselben drei Pläne mit Farbdisplay statt LCD 1602 heißen `tapgrid_pi_st7789`, `tapgrid_esp32_st7789` und `tapgrid_esp32c3_st7789`. Am ESP32 entfällt der Pegelwandler, weil Display und RC522 beide mit 3,3 V arbeiten.
- **Bearbeiten:** die passende `.kicad_pro`-Datei (z. B. `tapgrid_pi.kicad_pro`) in KiCad öffnen.
- **Neu erzeugen:** Die Pläne entstehen aus `python3 schaltplan/kicad/kicad_erzeugen.py`; nach dem Push prüft der Workflow „KiCad-Schaltpläne“ sie mit KiCad und exportiert PDF und SVG neu.

![Bild 5: Raspberry Pi (Terminal oder Server) mit RC522, LEDs, Summer, LCD 1602 und DS3231](../bilder/de/e_kicad_pi.png)

![Bild 6: ESP32-Terminal mit Pegelwandler und LCD 1602](../bilder/de/e_kicad_esp32.png)

![Bild 7: Terminal mit ESP32-C3 Super Mini](../bilder/de/e_kicad_esp32c3.png)

![Bild 7a: Raspberry Pi mit Farbdisplay ST7789 (Display an SPI0 CE1, RC522 an CE0)](../bilder/de/e_kicad_pi_st7789.png)

![Bild 7b: ESP32-Terminal mit Farbdisplay ST7789, ohne Pegelwandler](../bilder/de/e_kicad_esp32_st7789.png)

![Bild 7c: ESP32-C3 Super Mini mit Farbdisplay ST7789](../bilder/de/e_kicad_esp32c3_st7789.png)

## 14. Mobil stempeln mit dem Handy

Mitarbeiter im Außendienst, im Homeoffice oder auf Montage (auch im Ausland) stempeln mit dem Handy. Es gibt keine App aus dem App Store: Das Handy öffnet die Seite `https://<Server>/mobil/` und legt sie als Web-App auf den Startbildschirm. Die Buchungen werden auf dem Handy gespeichert und übertragen, sobald es wieder im Firmen-WLAN ist. **Der Server bleibt von außen unerreichbar**; Port 443 wird nicht freigegeben, ein VPN ist nicht nötig.

### 14.1 Wie es funktioniert

- **Koppeln:** HR erzeugt einen Kopplungscode (8 Zeichen, 24 h, einmalig). Beim Koppeln im Firmen-WLAN erhält das Handy einen eigenen 256-Bit-Schlüssel. Der Browser speichert ihn als nicht auslesbaren Schlüssel (WebCrypto, `extractable=false`); auch der Mitarbeiter selbst kann ihn nicht kopieren.
- **Stempeln:** Jede Buchung erhält eine laufende Nummer, die Handyzeit in UTC, Zeitzone und UTC-Abstand, den Fingerabdruck der vorigen Buchung (Kette) und eine HMAC-SHA256-Signatur.
- **Übertragen:** sobald `/api/mobil/ping` erreichbar ist (also nur im Firmen-WLAN), beim Öffnen der App, beim Zurückwechseln in die App und jede Minute, solange sie offen ist. Doppelt gesendete Buchungen erkennt der Server an der Nummer.
- **Prüfen** (`zeit/mobil.py`): Signatur, lückenlose Kette, Abstand Handyuhr/Serveruhr seit der letzten Verbindung (verstellte Uhr, Toleranz 2 min; Zeitzonenwechsel zählen nicht), Zeit vor der letzten Übertragung, in der Zukunft oder älter als *n* Tage, Reihenfolge, Kommen/Gehen im Wechsel, Arbeitsblock länger als *n* Stunden.
- **Übernehmen:** Unauffällige Buchungen gelten sofort und stehen bei HR zur Stichprobe. Auffällige werden mit Begründung als „nicht validiert“ eingetragen und erscheinen zusätzlich unter **Validierung**.
- **Zeitzonen:** gespeichert werden Ortszeit (bestimmt Arbeitstag und angezeigte Uhrzeit) und UTC (für Dauer, Pausen und Saldo). Eine Schicht von 07:30 bis 17:15 Ortszeit in Shanghai ergibt 9:45 brutto, auch wenn der Server in Deutschland steht.

**Grenzen, die man kennen sollte:** Wer die Handyuhr kurz verstellt, bucht und sie vor der nächsten Verbindung zurückstellt, wird nicht immer erkannt (der Abstand ist dann wieder gleich); erkannt werden aber unplausible Reihenfolgen und Lücken. Ganz ausschließen lässt sich das nur mit Firmenhandys, deren Uhrzeit per MDM gesperrt ist. Wer die Browserdaten löscht, verliert noch nicht übertragene Buchungen (sie lassen sich nicht fälschen, aber unterdrücken) – fehlende Zeiten fallen beim Mitarbeiter selbst auf. Mobil stempeln ersetzt also nicht das Vertrauen, macht Manipulation aber aufwendig und sichtbar; die Stichprobe durch HR gehört dazu.

### 14.2 Server vorbereiten

1. **Einschalten:** Weboberfläche → **Einstellungen** → **Mobil stempeln mit dem Handy erlauben**. Bei Bedarf die beiden Prüfgrenzen anpassen (Standard: 30 Tage, 14 Stunden).
2. **Stammzertifikat erreichbar:** `http://<Server>/ca.crt` muss im Browser die Datei laden. Mit dem Paket ist das eingerichtet. Bei einer Installation aus dem Quellcode vor Dezember 2026 einmal `git pull` und `systemd/nginx-tapgrid.conf` erneut nach `/etc/nginx/sites-available/tapgrid` kopieren (5.8).

3. **Adresse festlegen:** Handys lösen `.local`-Namen nicht zuverlässig auf. Die feste IP verwenden, z. B. `https://192.168.178.50/mobil/`. Sie muss im Zertifikat stehen (5.5). **Immer dieselbe Adresse benutzen** – Speicher und Schlüssel gehören zur Adresse; mit einer anderen Adresse ist das Handy nicht gekoppelt.
4. **WLAN:** Das Handy muss im Firmen-WLAN den Server erreichen. Ein Gäste-WLAN mit Client-Isolation funktioniert nicht.

### 14.3 Stammzertifikat auf dem Handy installieren

Die Handy-Seite braucht eine sichere Verbindung (für Service Worker, Speicher und Schlüssel). Dafür muss das Handy der tapGrid-CA vertrauen. Einmal je Handy, im Firmen-WLAN:

**Android:**

1. In Chrome `http://192.168.178.50/ca.crt` öffnen (mit **http**); die Datei wird heruntergeladen.
2. **Einstellungen → Sicherheit und Datenschutz → Weitere Sicherheitseinstellungen → Verschlüsselung und Anmeldedaten → Zertifikat installieren → CA-Zertifikat** (Bezeichnungen je nach Hersteller etwas anders; in den Einstellungen nach „Zertifikat“ suchen). Warnung bestätigen und `ca.crt` aus den Downloads wählen.
3. Chrome neu starten und `https://192.168.178.50/mobil/` öffnen: kein Warnhinweis mehr.

**iPhone / iPad:**

1. In **Safari** `http://192.168.178.50/ca.crt` öffnen → **Zulassen**. Es erscheint „Profil geladen“.
2. **Einstellungen → Profil geladen** (oben) → **Installieren**, Code eingeben, **Installieren** bestätigen.
3. **Wichtig:** **Einstellungen → Allgemein → Info → Zertifikatsvertrauenseinstellungen** → bei „tapGrid CA …“ das volle Vertrauen einschalten. Ohne diesen Schritt bleibt die Warnung.

Danach koppelt der Mitarbeiter das Handy mit dem Code von HR (Bedienungsanleitung 3.7) und legt die Seite auf den Startbildschirm. Auf dem iPhone ist das wichtig: Safari darf Daten von Websites löschen, die sieben Tage nicht benutzt wurden; Web-Apps auf dem Home-Bildschirm sind davon ausgenommen.

### 14.4 NFC: mit Tag stempeln

- **Android (Chrome):** In der App erscheinen **NFC-Tag lesen** (die Firmenkarte oder ein beliebiger Tag ans Handy halten, Kommen/Gehen im Wechsel) und **Tag beschreiben**. Letzteres schreibt die Adresse `https://<Server>/mobil/?stempeln=1` auf einen beschreibbaren NFC-Aufkleber (NTAG213/215). Antippen öffnet dann die App und bucht sofort. Ein solcher Aufkleber kann z. B. im Firmenwagen oder am Homeoffice-Schreibtisch kleben. Firmenkarten (MIFARE Classic) lassen sich nicht beschreiben, nur lesen.
- **iPhone:** Websites dürfen dort kein NFC lesen. Zwei Wege: (a) einen wie oben beschriebenen Aufkleber verwenden – das iPhone zeigt beim Antippen eine Mitteilung, ein Tipp darauf öffnet die Seite und bucht; (b) in der App **Kurzbefehle → Automation → Neue Automation → NFC** den Tag einlesen, Aktion **URL öffnen** mit `https://<Server>/mobil/?stempeln=1`, **Sofort ausführen** wählen. Den Aufkleber beschreibt man einmal mit einem Android-Handy oder einer NFC-App.
- `?stempeln=kommen` bzw. `?stempeln=gehen` statt `?stempeln=1` bucht fest die eine Art (z. B. zwei Aufkleber an der Haustür).

### 14.5 Betrieb

- **Handy verloren oder ausgetauscht:** HR sperrt es unter **Mobil stempeln** und koppelt das neue mit einem neuen Code.
- **Mitarbeiter deaktiviert:** Kopplung mit neuem Code ist nicht mehr möglich; gekoppelte Handys sperren.
- **Zeit am Server:** Die Prüfung der Handyuhr vergleicht mit der Serveruhr. Diese muss stimmen (DS3231/Zeitserver, 4.5 und 4.6).
- **Protokoll:** Kopplungscodes, Kopplung, Sperren, Übertragungen (Anzahl, davon zur Prüfung) und Stichproben stehen unter **Protokoll**.
- **Spiegelung (5.7):** Die neuen Spalten der Buchungen (`ts_utc`, `tz`, `utc_offset`, `geraet_id`, `stichprobe`) legt der Spiegel-Dienst in der externen Datenbank selbst an. Die Tabelle `mobile_geraete` wird ohne Schlüssel und Kopplungscode gespiegelt.

| Problem | Ursache | Lösung |
| --- | --- | --- |
| „braucht eine sichere Verbindung (https)“ | Zertifikat fehlt/kein volles Vertrauen (iPhone) oder Seite mit `http://` geöffnet | 14.3 vollständig ausführen, Adresse mit `https://` |
| `http://…/ca.crt` lädt nicht | alte nginx-Konfiguration | 14.2 Schritt 2 |
| Zertifikatswarnung trotz installierter CA | Adresse steht nicht im Zertifikat | `zertifikat.sh` mit der IP erneut ausführen (5.5) |
| Koppeln: „Server nicht erreichbar“ | Handy nicht im Firmen-WLAN, Gäste-WLAN, Server aus | WLAN prüfen, im Browser `https://<Server>/api/mobil/ping` öffnen |
| Koppeln: „Mobil stempeln ist ausgeschaltet“ | Einstellung aus | 14.2 Schritt 1 |
| Viele Buchungen „Uhr des Handys wurde verstellt“ | automatische Uhrzeit am Handy aus oder Serveruhr falsch | am Handy automatische Uhrzeit einschalten; Serverzeit prüfen (`timedatectl`) |
| Nach Adresswechsel „nicht gekoppelt“ | Speicher gehört zur alten Adresse | alte Adresse weiter benutzen oder neu koppeln (offene Buchungen vorher mit alter Adresse übertragen) |
| Buttons NFC fehlen | iPhone oder Browser ohne Web NFC | normal; auf Android Chrome verwenden, iPhone siehe 14.4 |

## 15. Fertige Pakete: Windows, Linux-PC und Raspberry Pi

Alle Pakete stehen bei jeder Version unter **Releases** im GitHub-Projekt (`https://github.com/franzhefekranz/tapGrid/releases`):

| Datei | für | enthält |
| --- | --- | --- |
| `tapGrid-Setup-<Version>.exe` | Windows 10/11 (64 Bit) | Installer: Server mit Weboberfläche (startet mit Windows), Terminal-Programm |
| `tapGrid-portabel-<Version>.zip` | Windows, ohne Installation | dasselbe zum Entpacken, z. B. auf einen USB-Stick; alle Daten im Programmordner |
| `tapgrid_<Version>_all.deb` | Debian, Ubuntu, Raspberry Pi OS (PC und Pi) | Server hinter nginx/HTTPS, Terminal-Programm, Werkzeuge |
| `tapgrid-raspberry_<Version>_all.deb` | zusätzlich am Raspberry Pi | RC522, LEDs/Summer, LCD 1602, Touch-Terminal ohne Desktop, RTC, Offline-Puffer |

Alle Pakete legen beim ersten Start den Administrator **admin** mit einem **Zufallspasswort** an. Das Passwort steht in der Datei `ERSTES_PASSWORT.txt` (Ort siehe unten) und muss bei der ersten Anmeldung geändert werden; danach die Datei löschen. Ein Update behält Datenbank, Konfiguration und Zertifikate.

### 15.1 Raspberry Pi mit deb-Paket

Installation, Rollen, Konfiguration und Dienste am Raspberry Pi: Kapitel 5 bis 8. Zusätzlich hier:

**Entfernen:** `sudo apt remove tapgrid-raspberry tapgrid`; die Zeitdaten in `/var/lib/tapgrid` bleiben auch bei `purge` erhalten.

**Umstieg von einer Installation aus dem Quellcode** (Ordner `~/tapgrid`, 5.8): Pakete installieren (5.1), dann alte Dienstdateien entfernen – sie haben Vorrang vor denen aus dem Paket –, die Datenbank übernehmen und die Rolle setzen:

```bash
for f in /etc/systemd/system/tapgrid*.service; do sudo systemctl disable --now "$(basename "$f")"; done
sudo rm -v /etc/systemd/system/tapgrid*.service && sudo systemctl daemon-reload
sudo systemctl stop tapgrid-web
sudo cp ~/tapgrid/daten/tapgrid.db /var/lib/tapgrid/tapgrid.db
sudo chown tapgrid:tapgrid /var/lib/tapgrid/tapgrid.db
sudo tapgrid-rolle server-lcd               # bzw. die Rolle des Pi (5.2)
```

Eigene Einträge aus `~/tapgrid/config.ini` (z. B. `[hardware]`, `[terminal]`, `[spiegel]`) nach `/etc/tapgrid/config.ini` übertragen. Einen alten `crontab`-Eintrag für die Sicherung entfernen (`crontab -e`); das Paket sichert selbst (8.1). Die Zertifikate in `/etc/tapgrid/tls` bleiben gültig; Clients und Handys müssen nichts neu installieren. Läuft alles, den alten Ordner erst umbenennen (`mv ~/tapgrid ~/tapgrid_alt`) und nach ein paar Tagen löschen.

### 15.2 Linux-PC (Debian, Ubuntu, Mint)

```bash
sudo apt install ./tapgrid_1.1.0_all.deb
```

Der PC ist danach Server mit Weboberfläche unter `https://<PC>/`. Das Terminal-Programm startet aus dem Startmenü (**tapGrid Terminal**) oder mit `tapgrid-terminal`; es arbeitet mit USB-Lesern (15.5). Soll der PC nur Terminal sein und beim Server buchen: in `/etc/tapgrid/config.ini` `modus = client`, `server_url`, `token` eintragen, Stammzertifikat nach `/etc/tapgrid/ca.crt` kopieren und `sudo systemctl disable --now tapgrid-web nginx`.

Für PC/SC-Leser (ACR122U) zusätzlich `sudo apt install pcscd python3-pyscard`. Bei ACR122U blockiert unter Linux oft das NFC-Kernelmodul den Leser: `echo "blacklist pn533_usb" | sudo tee /etc/modprobe.d/tapgrid-acr122u.conf` und neu starten.

### 15.3 Windows mit Installer

`tapGrid-Setup-<Version>.exe` ausführen (Administratorrechte). Die Aufgaben im Installer:

- **Server auf diesem PC** (Standard): Datenbank, Weboberfläche und HTTPS auf Port 443. Läuft als geplante Aufgabe „tapGrid Server“ beim Systemstart unter dem Konto SYSTEM – auch ohne angemeldeten Benutzer, ohne Fenster, nach einem Absturz startet sie nach einer Minute neu.
- **Stammzertifikat vertrauen:** trägt die tapGrid-CA in Windows ein, damit Edge, Chrome und Firefox auf diesem PC nicht warnen.
- **Firewall öffnen** für Port 80 und 443: nötig für Handys, andere PCs und Terminals.
- **Terminal bei der Anmeldung starten** (aus): für einen Stempel-PC am Eingang.

Am Ende zeigt der Installer das erste Passwort an und öffnet die Weboberfläche. Im Startmenü unter **tapGrid** stehen Weboberfläche, Terminal, **Konfiguration bearbeiten**, **Datenordner** und das **Stammzertifikat** (für Handys und andere PCs: Datei kopieren bzw. vom Handy `http://<PC>/ca.crt` öffnen).

| Was | Ort |
| --- | --- |
| Programm | `C:\Program Files\tapGrid` |
| Konfiguration, Datenbank, Zertifikate, erstes Passwort | `C:\ProgramData\tapGrid` (`config.ini`, `daten\tapgrid.db`, `tls\`, `ERSTES_PASSWORT.txt`) |

Nach einer Änderung der `config.ini` den Server neu starten: Aufgabenplanung → „tapGrid Server“ → Beenden, dann Ausführen (oder den PC neu starten). **Update:** neuen Installer drüber installieren. **Deinstallieren:** Windows-Einstellungen → Apps; `C:\ProgramData\tapGrid` mit den Zeitdaten bleibt erhalten.

Sind Port 443 oder 80 schon belegt (z. B. IIS), in der `config.ini` unter `[server]` andere Ports eintragen (z. B. `https_port = 8443`); die Adresse lautet dann `https://<PC>:8443/`. Für Handys (Kapitel 14) muss der PC eine feste IP haben; der Server stellt sein Zertifikat beim Start automatisch auf die aktuellen IP-Adressen aus und behält die bisherigen.

### 15.4 Windows portabel

`tapGrid-portabel-<Version>.zip` entpacken, z. B. nach `D:\tapGrid` oder auf einen USB-Stick, und **tapGrid starten.cmd** doppelklicken. Ein Konsolenfenster zeigt Adresse und erstes Passwort, der Browser öffnet sich. Beenden: Fenster schließen. Alle Daten (`config.ini`, `daten\`, `tls\`, `ERSTES_PASSWORT.txt`) liegen im entpackten Ordner – erkennbar an der Datei `portabel.txt`. Gedacht zum Ausprobieren, für Vorführungen oder einen einzelnen Stempel-PC; für den Dauerbetrieb den Installer nehmen.

### 15.5 USB-Leser am PC

Am PC (Windows oder Linux) stempelt das Terminal-Programm mit einem USB-Leser. Es funktionieren dieselben Karten wie am Pi:

| Eigenschaft | Wert |
| --- | --- |
| Frequenz | 13,56 MHz, ISO/IEC 14443 Typ A |
| Karten/Tags | MIFARE Classic 1K/4K (übliche Karten und Schlüsselanhänger), MIFARE Ultralight, NTAG213/215/216, DESFire, MIFARE Plus |
| gelesen wird | nur die Seriennummer (UID, 4 oder 7 Byte); nichts wird geschrieben, kein Schlüssel nötig |
| **nicht** geeignet | 125-kHz-Leser und -Karten (EM4100/EM4102, T5577, HID Prox) – viele billige „RFID USB Reader“ sind 125 kHz |

Zwei Arten von Lesern, eingestellt in der `config.ini` unter `[terminal]`:

- **`leser = tastatur`** (Standard am PC): Leser, die die Nummer wie eine Tastatur tippen und mit Enter abschließen (Suchbegriff „13.56 MHz USB reader keyboard emulation“). Kein Treiber nötig. Das Terminalfenster muss im Vordergrund sein.
- **`leser = pcsc`**: Leser mit PC/SC-Treiber, z. B. **ACR122U**, ACR1252U, Identiv uTrust. Funktioniert auch, wenn das Fenster nicht im Vordergrund ist. Bei mehreren Lesern mit `pcsc_leser = ACR122` (Teil des Namens) den richtigen wählen.

**Schreibweise der Kartennummer:** Der RC522 und PC/SC-Leser liefern die UID als Hex, z. B. `A1B2C3D4`. Tastatur-Leser tippen sie oft dezimal und mit umgedrehter Bytefolge, z. B. `3569595041`. Mit `uid_format = auto` (Standard) erkennt tapGrid das selbst und sucht beim Stempeln alle Schreibweisen ab – eine am Pi angelernte Karte passt also auch am PC und umgekehrt. Nur wenn ein Leser ungewöhnlich ausgibt, das Format fest einstellen: `hex`, `hex_umgekehrt`, `dez` oder `dez_umgekehrt`. Auch beim Zuordnen einer Karte in der Weboberfläche (Feld Kartennummer) darf die dezimale Nummer eines USB-Lesers eingegeben werden; sie wird umgerechnet.

**Testen:** Editor öffnen und Karte an den Tastatur-Leser halten – die Nummer erscheint als Text. Im Terminal-Programm zeigt die Statuszeile „Tastatur-/USB-Leser aktiv“ bzw. „RFID-Leser bereit (ACS ACR122U …)“. Eine unbekannte Karte erscheint in der Weboberfläche unter **Karten** und kann dort zugeordnet werden.

**PC als Stempelstation, Server woanders:** in der `config.ini` `modus = client`, unter `[client]` `server_url` und `token` (Terminal in der Weboberfläche anlegen, 5.6), `ca_datei` auf das Stammzertifikat des Servers. Fällt das Netz aus, puffert das Terminal in `puffer.jsonl` im Konfigurationsordner und reicht nach.

### 15.6 Fehlerbehebung Pakete

| Problem | Ursache | Lösung |
| --- | --- | --- |
| `apt install` meldet fehlende Abhängigkeiten | Paketquellen veraltet | `sudo apt update`, dann erneut |
| nach der Installation „502 Bad Gateway“ | Dienst `tapgrid-web` läuft nicht | `sudo systemctl status tapgrid-web`, `journalctl -u tapgrid-web -n 50` |
| nginx startet nicht, Port 80 belegt | andere Webseite/Apache | `sudo ss -ltnp \| grep -E ':80 \|:443 '`; anderen Dienst abschalten |
| erstes Passwort verloren | – | `sudo cat /var/lib/tapgrid/ERSTES_PASSWORT.txt` bzw. `C:\ProgramData\tapGrid\ERSTES_PASSWORT.txt`; schon geändert und vergessen: `sudo -u tapgrid tapgrid-server --passwort-zuruecksetzen admin` bzw. unter Windows in einer Eingabeaufforderung als Administrator `"C:\Program Files\tapGrid\tapgrid-server.exe" --passwort-zuruecksetzen admin` |
| Windows: Weboberfläche nicht erreichbar | Aufgabe läuft nicht oder Port belegt | Aufgabenplanung → „tapGrid Server“ → Verlauf; zum Testen `tapgrid-server.exe` in einer Eingabeaufforderung starten, die Meldungen zeigen den Fehler |
| Windows: Browser warnt trotzdem | Zertifikat nicht vertraut | Startmenü → tapGrid → Stammzertifikat → Zertifikat installieren → Lokaler Computer → „Vertrauenswürdige Stammzertifizierungsstellen“ |
| `http://<PC>/ca.crt` meldet 404 oder lädt nicht | Port 80 unter Windows schon belegt (IIS, http.sys) | Stammzertifikat über `https://<PC>/ca.crt` laden (Warnung einmal bestätigen) oder Datei aus dem Startmenü kopieren |
| Tastatur-Leser bucht nicht | Terminalfenster nicht im Vordergrund, `leser` nicht `tastatur` | Fenster anklicken; `config.ini` prüfen |
| Karte am PC „unbekannt“, am Pi bekannt | 125-kHz-Leser oder ungewöhnliches Format | Leser prüfen (13,56 MHz?); im Editor angezeigte Nummer mit der UID in der Weboberfläche vergleichen, `uid_format` fest einstellen |
| PC/SC: „Kein PC/SC-Leser gefunden“ | Treiber/Dienst fehlt | Windows: Treiber des Herstellers; Linux: `pcscd` installieren, bei ACR122U `pn533_usb` sperren (15.2) |
