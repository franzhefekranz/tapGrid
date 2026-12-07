// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
//
// tapGrid-Terminal mit ESP32 (WLAN), RC522 und LCD 1602 (I²C) oder Farbdisplay ST7789 (SPI).
// Bucht per HTTPS mit eigenem Token beim tapGrid-Server (/api/v1/stempeln), genau wie die Pi-Clients.
// Ist der Server nicht erreichbar, landen Buchungen im Flash (übersteht Stromausfall) und werden
// nachgereicht; Kommen/Gehen entscheidet dann der Server.
//
// Arduino IDE: Board „ESP32 Dev Module“ bzw. „ESP32C3 Dev Module“ für den ESP32-C3 Super Mini
// (dann in config.h BOARD_C3_SUPERMINI aktivieren); Paket esp32 von Espressif, ab 3.0.
// Bibliotheken: „MFRC522“ (GithubCommunity / miguelbalboa), „LiquidCrystal I2C“ (Frank de Brabander);
// mit ANZEIGE_ST7789 zusätzlich „Adafruit ST7735 and ST7789 Library“ und „Adafruit GFX Library“.
// Vor dem Hochladen: config.example.h nach config.h kopieren und ausfüllen.
//
// ================================================================== Überblick
//
// Das ESP32-Terminal macht dasselbe wie ein Pi-Client (terminal/kern.py, RemoteBackend), nur ohne
// Betriebssystem: Arduino ruft einmal setup() und danach endlos loop() auf. Es gibt keine Threads;
// alles, was „gleichzeitig“ passiert (LEDs blinken, Meldungsseiten wechseln, Uhr aktualisieren,
// Server fragen), ist in loop() als kurze, nicht blockierende Schritte mit millis()-Zeitstempeln
// gelöst. Einzig die HTTPS-Anfrage blockiert (höchstens ~5 s), währenddessen wird keine Karte gelesen.
//
// Ablauf von loop(), etwa 50-mal pro Sekunde:
//
//   1. LEDs und Summer weiterschalten (Blinker::tick)
//   2. Karte lesen; neue Karte -> karteGelesen():
//        Server erreichbar  -> POST /api/v1/stempeln, Antwort anzeigen (Kommen, Gehen, schon gebucht,
//                              unbekannt, gesperrt)
//        nicht erreichbar   -> Buchung mit eigener Uhrzeit (NTP) in den Flash-Puffer, „gespeichert“
//   3. Läuft eine Meldung, nur deren Seiten weiterschalten (LCD) bzw. warten (Farbdisplay) – fertig
//   4. sonst: alle 60 s ping() (offline alle 15 s), danach den Puffer nachreichen
//   5. Ruhebildschirm: Datum, Uhrzeit, Begrüßung oder Fehlerzustand (kein WLAN, Server offline)
//
// Kommen oder Gehen entscheidet immer der Server; das Terminal kennt keine Mitarbeiter. Darum
// funktioniert auch der Puffer ohne Server: Er speichert nur „Karte X um Zeit Y“.
//
// Anzeige: Mit #define ANZEIGE_ST7789 in config.h wird statt des LCD 1602 ein Farbdisplay benutzt.
// Beide werden über dieselben Funktionen angesprochen: zeigen() für zwei Textzeilen, melden() für
// eine Buchungsmeldung und ruhe() für den Ruhebildschirm. Der Präprozessor entscheidet beim
// Übersetzen, welcher Zweig im Programm landet; der andere kostet keinen Speicher.
//
// Sprache: texte.h enthält die Texte aller Sprachen (aus i18n/texte.csv erzeugt mit
// tools/esp32_texte.py). Die Sprache kommt aus config.h (SPRACHE) oder vom Server (Ping).

#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <SPI.h>
#include <Wire.h>
#include <MFRC522.h>
#include <LiquidCrystal_I2C.h>
#include <Preferences.h>
#include <time.h>

#include "config.h"
#include "texte.h"
// erst nach config.h: dort wird ANZEIGE_ST7789 festgelegt
#ifdef ANZEIGE_ST7789
#include <Adafruit_GFX.h>
#include <Adafruit_ST7789.h>
#include <Fonts/FreeSansBold24pt7b.h>
#include <Fonts/FreeSansBold12pt7b.h>
#include <Fonts/FreeSans9pt7b.h>
#include "piktogramme.h"   // Bilder für Kommen, Gehen usw. (nur Farbdisplay) – erzeugt aus terminal/piktogramme.py
#endif

#define VERSION "1.0"

static const uint32_t PING_MS = 60000;        // Server fragen: Firma, Begrüßung, Sprache, online?
static const uint32_t SYNC_MS = 15000;        // Puffer nachreichen
static const uint32_t SEITE_MS = 2500;        // Meldungsseite auf dem LCD
static const uint32_t GLEICHE_KARTE_MS = 3000;   // liegt die Karte weiter auf, nicht erneut senden
static const int PUFFER_MAX = 300;            // Buchungen im Flash bei Serverausfall

MFRC522 rfid(PIN_RC522_SS, PIN_RC522_RST);
LiquidCrystal_I2C lcd(LCD_ADRESSE, 16, 2);
#ifdef ANZEIGE_ST7789
Adafruit_ST7789 tft(PIN_TFT_CS, PIN_TFT_DC, PIN_TFT_RST);   // nutzt den SPI-Bus des RC522
#endif
Preferences puffer;

const Texte *T = texte_fuer("de");
String begruessung, serverSprache;
bool online = false;
uint32_t letzterPing = 0, letzterSync = 0;
String letzteUid;
uint32_t letzteUidMs = 0;

// ------------------------------------------------------------------ LCD
// Text (UTF-8) in den Zeichensatz des HD44780 übersetzen: Umlaute, Akzente entfernen.

String lcdText(const String &utf8) {
  static const char *LATIN1 = "AAAAAAACEEEEIIIIDNOOOOOxOUUUUYPsaaaaaaaceeeeiiiidnooooo/ouuuuypy";
  String out;
  for (size_t i = 0; i < utf8.length(); i++) {
    uint8_t c = utf8[i];
    if (c < 0x80) { out += (char)c; continue; }
    uint32_t cp = 0;
    int folge = 0;
    if ((c & 0xE0) == 0xC0) { cp = c & 0x1F; folge = 1; }
    else if ((c & 0xF0) == 0xE0) { cp = c & 0x0F; folge = 2; }
    else if ((c & 0xF8) == 0xF0) { cp = c & 0x07; folge = 3; }
    for (int k = 0; k < folge && i + 1 < utf8.length(); k++) cp = (cp << 6) | (utf8[++i] & 0x3F);
    switch (cp) {
      case 0xE4: case 0xC4: out += (char)0xE1; break;   // ä Ä
      case 0xF6: case 0xD6: out += (char)0xEF; break;   // ö Ö
      case 0xFC: case 0xDC: out += (char)0xF5; break;   // ü Ü
      case 0xDF: out += (char)0xE2; break;              // ß
      case 0xB0: out += (char)0xDF; break;              // °
      default: out += (cp >= 0xC0 && cp <= 0xFF) ? LATIN1[cp - 0xC0] : '?';
    }
  }
  return out;
}

// Auf genau 16 Zeichen bringen: abschneiden oder mit Leerzeichen auffüllen (überschreibt alte Zeichen).
String links16(const String &s) {
  String r = s.substring(0, 16);
  while (r.length() < 16) r += ' ';
  return r;
}

// Text links, Uhrzeit (o. ä.) rechtsbündig in 16 Zeichen – wie terminal/kern.py _lcd_zeile
String zeile(const String &links, const String &rechts) {
  int platz = 16 - rechts.length();
  String l = links.substring(0, max(0, platz - 1));
  while ((int)l.length() < platz) l += ' ';
  return l + rechts;
}

// Einen Text aus texte.h mit Platzhalter %s füllen, z. B. fmt(T->gespeichert, "07:42").
String fmt(const char *muster, const String &wert) {   // Platzhalter %s aus texte.h füllen
  char buf[48];
  snprintf(buf, sizeof(buf), muster, wert.c_str());
  return String(buf);
}

void farbText(const String &z1, const String &z2);   // weiter unten (nur ST7789)

// Piktogramm zu einer Meldung (wie terminal/piktogramme.py fuer_meldung): 0 kommen, 1 gehen, 2 schon,
// 3 offline, 4 unbekannt, 5 karte, 6 warnung, -1 keins. Fehler mit „?“ = Karte unbekannt, „X“ = gesperrt,
// sonst Warndreieck.
int piktoNr(const char *art, const String &gross) {
  if (!strcmp(art, "kommen")) return 0;
  if (!strcmp(art, "gehen")) return 1;
  if (!strcmp(art, "info")) return 2;
  if (!strcmp(art, "offline")) return 3;
  if (!strcmp(art, "fehler")) return gross == "?" ? 4 : gross == "X" ? 5 : 6;
  return -1;
}

// Zwei Zeilen anzeigen: LCD direkt; Farbdisplay als einfacher Textbildschirm (Start, Fehler)
void zeigen(const String &z1, const String &z2) {
  static String alt1, alt2;
  if (z1 == alt1 && z2 == alt2) return;
  alt1 = z1; alt2 = z2;
#ifdef ANZEIGE_ST7789
  farbText(z1, z2);
#else
  lcd.setCursor(0, 0); lcd.print(links16(z1));
  lcd.setCursor(0, 1); lcd.print(links16(z2));
#endif
}

// Meldung = bis zu drei Seiten zu je zwei Zeilen, nacheinander je 2,5 s.
// seitenAnzahl > 0 heißt „Meldung läuft“: loop() schaltet dann nur die Seiten weiter und zeigt keine Ruhe.
String seiten[3][2];
int seitenAnzahl = 0, seiteNr = 0;
uint32_t seiteSeit = 0;

// LCD-Meldung starten: n Seiten übernehmen und die erste sofort anzeigen.
void meldung(int n, const String s[][2]) {
  seitenAnzahl = n;
  for (int i = 0; i < n; i++) { seiten[i][0] = s[i][0]; seiten[i][1] = s[i][1]; }
  seiteNr = 0; seiteSeit = millis();
  zeigen(seiten[0][0], seiten[0][1]);
}

void farbMeldung(const char *art, const String &gross, const String &titel, const String &text);

// Eine Buchungsmeldung ausgeben. LCD: die Seiten s[0..n-1] nacheinander. Farbdisplay: ein Bildschirm
// aus art/gross/titel/text, der so lange stehen bleibt wie die LCD-Seiten zusammen (mind. 4 s).
void melden(const char *art, const String &gross, const String &titel, const String &text, int n, const String s[][2]) {
#ifdef ANZEIGE_ST7789
  farbMeldung(art, gross, titel, text);
  seitenAnzahl = max(2, n); seiteNr = 0; seiteSeit = millis();   // nur als Zeitgeber, ohne LCD-Ausgabe
  for (int i = 0; i < seitenAnzahl && i < 3; i++) { seiten[i][0] = ""; seiten[i][1] = ""; }
#else
  meldung(n, s);
#endif
}

// ------------------------------------------------------------------ Farbdisplay ST7789
// Gleiche Bildschirme wie terminal/st7789.py am Pi: Ruhe mit großer Uhr, farbige Buchungsbildschirme.
// Die Adafruit-Schriften kennen nur ASCII – Umlaute werden umschrieben (ä -> ae).
#ifdef ANZEIGE_ST7789
// Farben im 16-Bit-Format des Displays (RGB565) aus terminal/farben.py – dieselben wie am Touch-Display
// und am Pi-Farbdisplay. Ausgeben mit:  python3 -m terminal.farben   (tests/test_alles.py prüft sie)
static const uint16_t F_RUHE = 0x10A3, F_SCHRIFT = 0xEF7E, F_KOPF = 0x8D16, F_DATUM = 0xBE3A,
                      F_AKZENT = 0x1B7D, F_SYMBOL = 0x5D3F,
                      F_KOMMEN = 0x1BE6, F_GEHEN = 0x1A7B, F_INFO = 0xED81, F_INFO_SCHRIFT = 0x10C4,
                      F_OFFLINE = 0xEAC1, F_FEHLER = 0xB103, F_WEISS = 0xFFFF;
String farbRuheAlt;     // zuletzt gezeichneter Ruhebildschirm; leer = neu zeichnen

// UTF-8 dekodieren und für die Adafruit-Schriften (nur ASCII 0x20–0x7E) umschreiben:
// Umlaute als ae/oe/ue/ss, andere lateinische Buchstaben ohne Akzent, Unbekanntes entfällt.
String asciiText(const String &utf8) {          // UTF-8 -> ASCII für die GFX-Schriften
  String out;
  for (size_t i = 0; i < utf8.length(); i++) {
    uint8_t c = utf8[i];
    if (c < 0x80) { out += (char)c; continue; }
    uint32_t cp = 0; int folge = 0;
    if ((c & 0xE0) == 0xC0) { cp = c & 0x1F; folge = 1; }
    else if ((c & 0xF0) == 0xE0) { cp = c & 0x0F; folge = 2; }
    else if ((c & 0xF8) == 0xF0) { cp = c & 0x07; folge = 3; }
    for (int k = 0; k < folge && i + 1 < utf8.length(); k++) cp = (cp << 6) | (utf8[++i] & 0x3F);
    switch (cp) {
      case 0xE4: out += "ae"; break; case 0xC4: out += "Ae"; break;
      case 0xF6: out += "oe"; break; case 0xD6: out += "Oe"; break;
      case 0xFC: out += "ue"; break; case 0xDC: out += "Ue"; break;
      case 0xDF: out += "ss"; break;
      case 0xB7: case 0x2022: out += "-"; break;      // · •
      default: if (cp >= 0xC0 && cp <= 0xFF) out += "AAAAAAACEEEEIIIIDNOOOOOxOUUUUYPsaaaaaaaceeeeiiiidnooooo/ouuuuypy"[cp - 0xC0];
    }
  }
  return out;
}

// Text waagerecht mittig ab Höhe y (Oberkante) in Schrift f; gibt die Texthöhe zurück
int tftMitte(int y, const String &text, const GFXfont *f, uint16_t farbe) {
  String a = asciiText(text);
  tft.setFont(f);
  int16_t x1, y1; uint16_t w, h;
  tft.getTextBounds(a.c_str(), 0, 0, &x1, &y1, &w, &h);
  tft.setTextColor(farbe);
  tft.setCursor((tft.width() - (int)w) / 2 - x1, y - y1);
  tft.print(a);
  return h;
}

// Langen Text in Zeilen umbrechen, die in die Breite passen, und mittig ausgeben
int tftAbsatz(int y, const String &text, const GFXfont *f, uint16_t farbe, int abstand) {
  String rest = asciiText(text), aktuell;
  tft.setFont(f);
  int16_t x1, y1; uint16_t w, h;
  auto ausgeben = [&](const String &z) { y += tftMitte(y, z, f, farbe) + abstand; };
  while (rest.length()) {
    int sp = rest.indexOf(' ');
    String wort = sp < 0 ? rest : rest.substring(0, sp);
    rest = sp < 0 ? "" : rest.substring(sp + 1);
    String probe = aktuell.length() ? aktuell + " " + wort : wort;
    tft.getTextBounds(probe.c_str(), 0, 0, &x1, &y1, &w, &h);
    if ((int)w > tft.width() - 16 && aktuell.length()) { ausgeben(aktuell); aktuell = wort; }
    else aktuell = probe;
    if (y > tft.height() - 20) return y;
  }
  if (aktuell.length()) ausgeben(aktuell);
  return y;
}

// Buchungsbildschirm: art = kommen | gehen | info | offline | fehler.
// Hintergrundfarbe nach Art, darauf groß „gross“ (z. B. „Kommen 07:42“), darunter Titel (Name) und Text.
// Setzt farbRuheAlt zurück, damit danach der Ruhebildschirm vollständig neu gezeichnet wird.
void farbMeldung(const char *art, const String &gross, const String &titel, const String &text) {
  uint16_t hg = F_FEHLER, schrift = F_WEISS;
  if (!strcmp(art, "kommen")) hg = F_KOMMEN;
  else if (!strcmp(art, "gehen")) hg = F_GEHEN;
  else if (!strcmp(art, "info")) { hg = F_INFO; schrift = F_INFO_SCHRIFT; }
  else if (!strcmp(art, "offline")) hg = F_OFFLINE;
  farbRuheAlt = "";                                    // danach Ruhebildschirm neu zeichnen
  tft.fillScreen(hg);
  static const uint8_t *const PIKTO[] = {PIKTO_KOMMEN, PIKTO_GEHEN, PIKTO_SCHON, PIKTO_OFFLINE, PIKTO_UNBEKANNT, PIKTO_KARTE,
                                        PIKTO_WARNUNG};
  int nr = piktoNr(art, gross), y = 34;
  if (nr >= 0) {                                       // Piktogramm, z. B. Pfeil in die offene Tür
    tft.drawBitmap((tft.width() - PIKTO_GROESSE) / 2, 18, PIKTO[nr], PIKTO_GROESSE, PIKTO_GROESSE, schrift);
    y = 18 + PIKTO_GROESSE + 16;
  }
  if (nr < 4) y += tftMitte(y, gross, &FreeSansBold24pt7b, schrift) + 22;   // „X“/„!“ ersetzt das Piktogramm
  y = tftAbsatz(y, titel, &FreeSansBold12pt7b, schrift, 10) + 10;
  tftAbsatz(y, text, &FreeSans9pt7b, schrift, 8);
}

// Ruhebildschirm: Terminalname, Uhr, Datum, Kartensymbol, Aufforderung bzw. roter Fehlerbalken.
// Ein ganzer Bildschirm braucht über SPI rund 50–100 ms; deshalb wird nur neu gezeichnet, wenn sich der
// Inhalt geändert hat (in der Regel einmal pro Minute), erkennbar am zusammengesetzten Schlüssel.
void farbRuhe(const String &uhr, const String &datum, const String &zeile2, bool fehler) {
  String &alt = farbRuheAlt;
  String schluessel = uhr + "|" + datum + "|" + zeile2 + "|" + fehler;
  if (schluessel == alt) return;
  alt = schluessel;
  tft.fillScreen(F_RUHE);
  int y = 12;
  y += tftMitte(y, TERMINAL_NAME, &FreeSans9pt7b, F_KOPF) + 40;
  tft.setTextSize(2);                                   // Uhr: 24-pt-Schrift doppelt
  y += tftMitte(y, uhr, &FreeSansBold24pt7b, F_SCHRIFT) + 24;
  tft.setTextSize(1);
  y += tftMitte(y, datum, &FreeSansBold12pt7b, F_DATUM) + 26;
  int cx = tft.width() / 2;                             // Kartensymbol mit Funkwellen
  tft.drawRoundRect(cx - 30, y, 40, 26, 4, F_SYMBOL); tft.drawRoundRect(cx - 29, y + 1, 38, 24, 4, F_SYMBOL);
  for (int r = 8; r <= 20; r += 6) for (int d = -2; d <= 2; d++) {
    float a = d * 0.33f;
    tft.fillCircle(cx + 14 + r * cosf(a), y + 13 + r * sinf(a), 1, F_SYMBOL);
  }
  y += 38;
  if (fehler) {
    tft.fillRect(0, tft.height() - 36, tft.width(), 36, F_FEHLER);
    tftMitte(tft.height() - 28, zeile2, &FreeSansBold12pt7b, F_WEISS);
  } else {
    // Aufforderung als blaues Feld mit weißer Schrift – wie „Karte vorhalten“ am Touch-Display
    tft.fillRoundRect(12, y, tft.width() - 24, 38, 10, F_AKZENT);
    tftMitte(y + 9, zeile2, &FreeSansBold12pt7b, F_WEISS);
  }
}
#endif

#ifdef ANZEIGE_ST7789
// Einfacher Textbildschirm für Start- und Fehlermeldungen (Gegenstück zu zwei LCD-Zeilen).
void farbText(const String &z1, const String &z2) {
  farbRuheAlt = "";
  tft.fillScreen(F_RUHE);
  int y = tft.height() / 2 - 40;
  y += tftMitte(y, z1, &FreeSansBold12pt7b, F_SCHRIFT) + 16;
  tftAbsatz(y, z2, &FreeSans9pt7b, F_DATUM, 6);
}
#else
void farbText(const String &, const String &) {}
#endif

// ------------------------------------------------------------------ LEDs und Summer (nicht blockierend)
// Ein Blinker schaltet einen Pin n-mal für „an“ ms ein und „aus“ ms aus. los() startet das Muster,
// tick() (aus loop()) setzt den Pin anhand der seit dem Start vergangenen Zeit – ohne delay(),
// damit währenddessen weiter Karten gelesen werden. Die Muster entsprechen zeit/hardware.py.
struct Blinker {
  int pin; int an = 0, aus = 0, n = 0; uint32_t start = 0; bool aktiv = false;
  void los(int an_ms, int aus_ms, int anzahl) { an = an_ms; aus = aus_ms; n = anzahl; start = millis(); aktiv = true; }
  void tick() {
    if (!aktiv) return;
    uint32_t t = millis() - start, periode = an + aus;
    if (t >= periode * n) { digitalWrite(pin, LOW); aktiv = false; return; }
    digitalWrite(pin, (t % periode) < (uint32_t)an ? HIGH : LOW);
  }
};
Blinker gruen{PIN_LED_GRUEN}, rot{PIN_LED_ROT}, summer{PIN_SUMMER};

void sigKommen()  { summer.los(80, 80, 1);  gruen.los(1500, 150, 1); }   // wie zeit/hardware.py
void sigGehen()   { summer.los(80, 80, 2);  gruen.los(400, 150, 2); }
void sigHinweis() { summer.los(50, 100, 1); gruen.los(200, 150, 3); }
void sigFehler()  { summer.los(500, 100, 1); rot.los(1500, 150, 1); }

// ------------------------------------------------------------------ Zeit
// Die Uhrzeit kommt per NTP (configTzTime in setup()) vom Server bzw. pool.ntp.org und läuft danach
// auf dem internen Takt weiter. Ohne gültige Zeit wird nicht gepuffert, weil die Buchung sonst ein
// falsches Datum (1970) bekäme.
bool zeitOk() { return time(nullptr) > 1700000000; }   // nach Nov. 2023 = NTP hat geantwortet

// Aktuelle Ortszeit nach strftime-Muster, z. B. "%H:%M" oder "%Y-%m-%d %H:%M:%S".
String jetztText(const char *muster) {
  time_t t = time(nullptr);
  struct tm z;
  localtime_r(&t, &z);
  char buf[32];
  strftime(buf, sizeof(buf), muster, &z);
  return String(buf);
}

// ------------------------------------------------------------------ JSON (flache Antworten des Servers)
// Der Server antwortet mit flachen JSON-Objekten ohne Verschachtelung. Statt einer JSON-Bibliothek
// sucht jsonWert() einfach "feld": und liest den Wert dahinter – Text (mit \\uXXXX -> UTF-8), Zahl oder
// true/false; null und fehlende Felder ergeben "".
String jsonWert(const String &json, const char *feld) {
  String schluessel = String("\"") + feld + "\"";
  int i = json.indexOf(schluessel);
  if (i < 0) return "";
  i = json.indexOf(':', i + schluessel.length());
  if (i < 0) return "";
  i++;
  while (i < (int)json.length() && json[i] == ' ') i++;
  if (i >= (int)json.length()) return "";
  if (json[i] != '"') {                                    // Zahl, true/false/null
    int e = i;
    while (e < (int)json.length() && json[e] != ',' && json[e] != '}') e++;
    String v = json.substring(i, e);
    v.trim();
    return v == "null" ? "" : v;
  }
  String out;
  for (int k = i + 1; k < (int)json.length(); k++) {
    char c = json[k];
    if (c == '"') break;
    if (c == '\\' && k + 1 < (int)json.length()) {
      char e = json[++k];
      if (e == 'u' && k + 4 < (int)json.length()) {         // ä -> UTF-8
        uint32_t cp = strtoul(json.substring(k + 1, k + 5).c_str(), nullptr, 16);
        k += 4;
        if (cp < 0x80) out += (char)cp;
        else if (cp < 0x800) { out += (char)(0xC0 | (cp >> 6)); out += (char)(0x80 | (cp & 0x3F)); }
        else { out += (char)(0xE0 | (cp >> 12)); out += (char)(0x80 | ((cp >> 6) & 0x3F)); out += (char)(0x80 | (cp & 0x3F)); }
      } else out += (e == 'n') ? ' ' : e;
    } else out += c;
  }
  return out;
}

// Stunden wie zeit/calc.fmt_min: dezimal ("7,75") oder h:mm ("7:45") – Einstellung „stundenformat“ am
// Server, kommt mit dem Ping. Das Dezimalzeichen richtet sich nach der Sprache (de: Komma, en: Punkt).
bool stundenDezimal = true;
char dezimalZeichen = ',';

String hmm(long minuten, bool vorzeichen) {
  String s = minuten < 0 ? "-" : (vorzeichen && minuten > 0 ? "+" : "");
  minuten = labs(minuten);
  char buf[14];
  if (stundenDezimal) {
    long hundertstel = (minuten * 100 + 30) / 60;          // auf 2 Stellen gerundet
    snprintf(buf, sizeof(buf), "%ld%c%02ld", hundertstel / 100, dezimalZeichen, hundertstel % 100);
  } else {
    snprintf(buf, sizeof(buf), "%ld:%02ld", minuten / 60, minuten % 60);
  }
  return s + buf;
}

// Rechtsbündig auf „breite“ Zeichen auffüllen (für Zahlen auf dem LCD).
String rechts(const String &s, int breite) {
  String r = s;
  while ((int)r.length() < breite) r = " " + r;
  return r;
}

// ------------------------------------------------------------------ Server
// HTTPS-Anfrage an den tapGrid-Server. Das Zertifikat des Servers wird gegen CA_ZERTIFIKAT aus
// config.h geprüft (Inhalt von ca.crt des Servers) – ohne passende CA scheitert die Verbindung.
// Jede Anfrage trägt das Token des Terminals (Weboberfläche -> Terminals).
// Rückgabe: HTTP-Status (200, 401 …) oder -1/negativ bei Netzwerkfehlern; antwort = Text der Antwort.
int anfrage(const char *methode, const char *pfad, const String &daten, String &antwort) {
  if (WiFi.status() != WL_CONNECTED) return -1;
  WiFiClientSecure client;
  client.setCACert(CA_ZERTIFIKAT);
  HTTPClient http;
  http.setTimeout(5000);
  http.setConnectTimeout(4000);
  if (!http.begin(client, String(SERVER_URL) + pfad)) return -1;
  http.addHeader("Authorization", String("Bearer ") + TOKEN);
  http.addHeader("X-Terminal-Info", "ESP32 " TERMINAL_NAME " v" VERSION);
  int code;
  if (strcmp(methode, "POST") == 0) {
    http.addHeader("Content-Type", "application/json");
    code = http.POST(daten);
  } else {
    code = http.GET();
  }
  antwort = code > 0 ? http.getString() : "";
  http.end();
  if (code <= 0) Serial.printf("HTTP-Fehler %d (%s)\n", code, HTTPClient::errorToString(code).c_str());
  return code;
}

// Textsatz wählen: SPRACHE aus config.h hat Vorrang, sonst die Sprache des Servers, sonst Deutsch.
void sprache(const String &code) {
  const char *c = strlen(SPRACHE) ? SPRACHE : (code.length() ? code.c_str() : "de");
  T = texte_fuer(c);
  dezimalZeichen = strncmp(c, "en", 2) == 0 ? '.' : ',';
}

// GET /api/v1/ping: Ist der Server erreichbar? Liefert Begrüßung und Standardsprache.
// 401 heißt: Token falsch oder Terminal in der Weboberfläche gesperrt (steht im seriellen Monitor).
void ping() {
  String a;
  int code = anfrage("GET", "/api/v1/ping", "", a);
  online = code == 200;
  if (online) {
    begruessung = jsonWert(a, "begruessung");
    serverSprache = jsonWert(a, "sprache");
    sprache(serverSprache);
    stundenDezimal = jsonWert(a, "stundenformat") != "hhmm";
  } else if (code == 401) {
    Serial.println("Token ungültig oder Terminal gesperrt");
  }
}

// ---- Puffer im Flash (Preferences): Einträge "UID|YYYY-MM-DD HH:MM:SS", Ring über Kopf/Ende
// Preferences speichert Schlüssel/Wert-Paare im NVS-Bereich des Flash; sie überstehen Neustart und
// Stromausfall. Die Einträge heißen e0 … e299. "kopf" zählt die schon nachgereichten, "ende" die
// insgesamt gepufferten Buchungen; Anzahl = ende - kopf, Platz = Zähler modulo PUFFER_MAX.
// So wird beim Nachreichen nur der Kopf weitergezählt, nichts umkopiert. Ist der Puffer leer,
// werden beide Zähler auf 0 gesetzt.
int pufferAnzahl() { return puffer.getInt("ende", 0) - puffer.getInt("kopf", 0); }

// Buchung mit aktueller Uhrzeit ans Ende hängen. false, wenn die Uhrzeit fehlt oder der Puffer voll ist.
bool puffern(const String &uid) {
  if (!zeitOk() || pufferAnzahl() >= PUFFER_MAX) return false;
  int ende = puffer.getInt("ende", 0);
  puffer.putString(("e" + String(ende % PUFFER_MAX)).c_str(), uid + "|" + jetztText("%Y-%m-%d %H:%M:%S"));
  puffer.putInt("ende", ende + 1);
  return true;
}

// Gepufferte Buchungen der Reihe nach mit ihrer Zeit an den Server senden (Feld "ts").
// Abbruch bei Netzwerkfehler, Serverfehler (5xx) oder 401 – dann bleibt der Rest für später.
// Andere Antworten (200, 400 = zu alt/ungültig) gelten als erledigt; der Eintrag wird entfernt,
// damit eine einzelne abgelehnte Buchung den Puffer nicht dauerhaft blockiert.
void nachreichen() {
  while (pufferAnzahl() > 0) {
    int kopf = puffer.getInt("kopf", 0);
    String e = puffer.getString(("e" + String(kopf % PUFFER_MAX)).c_str(), "");
    int trenn = e.indexOf('|');
    if (trenn > 0) {
      String a, daten = "{\"uid\":\"" + e.substring(0, trenn) + "\",\"ts\":\"" + e.substring(trenn + 1) + "\"}";
      int code = anfrage("POST", "/api/v1/stempeln", daten, a);
      if (code <= 0 || code >= 500 || code == 401) { online = false; return; }   // später erneut
      Serial.printf("nachgereicht %s -> %d %s\n", e.c_str(), code, jsonWert(a, "status").c_str());
    }
    puffer.remove(("e" + String(kopf % PUFFER_MAX)).c_str());
    puffer.putInt("kopf", kopf + 1);
    if (pufferAnzahl() == 0) { puffer.putInt("kopf", 0); puffer.putInt("ende", 0); }
  }
}

// ------------------------------------------------------------------ Buchung
// Eine Karte wurde gelesen: beim Server buchen und das Ergebnis anzeigen.
// Für das LCD werden bis zu zwei Seiten aufgebaut (s[0] Buchung, s[1] Heute/Saldo), für das
// Farbdisplay ein Bildschirm aus Art, großer Zeile, Name und Info. Fehler, die ein Puffern nicht
// beheben würde (401 Token, 403 gesperrt, 400 ungültig), werden angezeigt statt gepuffert.
void karteGelesen(const String &uid) {
  Serial.printf("Karte %s\n", uid.c_str());
  String a;
  int code = online || WiFi.status() == WL_CONNECTED
             ? anfrage("POST", "/api/v1/stempeln", "{\"uid\":\"" + uid + "\"}", a) : -1;
  String s[3][2];
  if (code == 200) {
    online = true;
    String status = jsonWert(a, "status"), typ = jsonWert(a, "typ");
    String zeit = jsonWert(a, "ts").substring(11, 16), name = lcdText(jsonWert(a, "name"));
    int n = 1;
    String info;                                           // „Heute 7:53 h · Saldo +6:24 h“ fürs Farbdisplay
    if (jsonWert(a, "heute_min").length()) {
      info = String(T->heute).substring(0, String(T->heute).indexOf('%')) + " "
             + hmm(jsonWert(a, "heute_min").toInt(), false) + " h  -  "
             + String(T->saldo).substring(0, String(T->saldo).indexOf('%')) + " "
             + hmm(jsonWert(a, "saldo_min").toInt(), true) + " h";
      s[1][0] = fmt(T->heute, rechts(hmm(jsonWert(a, "heute_min").toInt(), false), 8));
      s[1][1] = fmt(T->saldo, rechts(hmm(jsonWert(a, "saldo_min").toInt(), true), 8));
      n = 2;
    }
    if (status == "ok") {
      s[0][0] = zeile(typ == "in" ? T->typ_in : T->typ_out, zeit);
      s[0][1] = name;
      melden(typ == "in" ? "kommen" : "gehen", String(typ == "in" ? T->typ_in : T->typ_out) + " " + zeit,
             jsonWert(a, "name"), info, n, s);
      typ == "in" ? sigKommen() : sigGehen();
    } else if (status == "gesperrt") {
      s[0][0] = T->schon_gebucht;
      s[0][1] = String(typ == "in" ? T->typ_in : typ == "out" ? T->typ_out : "") + " " + zeit;
      melden("info", T->schon_gebucht, s[0][1], jsonWert(a, "name") + (info.length() ? "  " + info : ""), n, s);
      sigHinweis();
    } else if (status == "unbekannt") {
      s[0][0] = T->karte_unbekannt; s[0][1] = uid;
      melden("fehler", "?", T->karte_unbekannt, uid, 1, s);
      sigFehler();
    } else if (status == "inaktiv") {
      s[0][0] = T->karte_gesperrt; s[0][1] = T->verwaltung;
      melden("fehler", "X", T->karte_gesperrt, T->verwaltung, 1, s);
      sigFehler();
    } else {
      s[0][0] = T->fehler; s[0][1] = lcdText(jsonWert(a, "text"));
      melden("fehler", "!", T->fehler, jsonWert(a, "text"), 1, s);
      sigFehler();
    }
    return;
  }
  if (code == 401 || code == 400 || code == 403) {        // Token falsch, Terminal gesperrt, ungültige Anfrage
    s[0][0] = T->fehler; s[0][1] = "HTTP " + String(code);
    melden("fehler", "!", T->fehler, "HTTP " + String(code) + (code == 401 ? " (Token)" : ""), 1, s);
    sigFehler();
    return;
  }
  online = false;                                          // Server nicht erreichbar: puffern
  if (puffern(uid)) {
    s[0][0] = fmt(T->gespeichert, jetztText("%H:%M"));
    s[0][1] = T->server_offline;
    melden("offline", jetztText("%H:%M"), T->server_offline, fmt(T->gespeichert, jetztText("%H:%M")), 1, s);
    sigHinweis();
  } else {
    s[0][0] = T->fehler; s[0][1] = zeitOk() ? T->server_offline : T->zeit_fehlt;
    melden("fehler", "!", T->fehler, s[0][1], 1, s);
    sigFehler();
  }
}

// ------------------------------------------------------------------ Ruhebildschirm
// Ruhebildschirm, wenn keine Meldung läuft. Zeile 1: Wochentag, Datum, Uhrzeit (oder „Zeit fehlt“);
// Zeile 2 nach Priorität: kein WLAN > Server offline (mit Zahl gepufferter Buchungen) > eigene
// Begrüßung (wenn sie in 16 Zeichen passt) > „Karte vorhalten“. Auf dem Farbdisplay erscheinen
// Probleme als roter Balken.
void ruhe() {
  String z1, z2;
  if (zeitOk()) {
    time_t t = time(nullptr);
    struct tm z;
    localtime_r(&t, &z);
    const char *wt[] = {T->wt7, T->wt1, T->wt2, T->wt3, T->wt4, T->wt5, T->wt6};   // tm_wday 0 = Sonntag
    z1 = zeile(String(wt[z.tm_wday]) + " " + jetztText(T->datum_kurz), jetztText("%H:%M"));
  } else {
    z1 = T->zeit_fehlt;
  }
  if (WiFi.status() != WL_CONNECTED) z2 = T->wlan_fehlt;
  else if (!online) z2 = pufferAnzahl() ? fmt(T->puffer, String(pufferAnzahl())) : String(T->server_offline_kurz);
  else {
    String b = lcdText(begruessung);
    z2 = (b.length() && b.length() <= 16) ? b : String(T->karte_vorhalten);
  }
#ifdef ANZEIGE_ST7789
  if (zeitOk()) {
    time_t t = time(nullptr);
    struct tm z;
    localtime_r(&t, &z);
    const char *wt[] = {T->wt7, T->wt1, T->wt2, T->wt3, T->wt4, T->wt5, T->wt6};
    String b = begruessung.length() ? begruessung : String(T->karte_vorhalten);
    bool problem = WiFi.status() != WL_CONNECTED || !online;
    farbRuhe(jetztText("%H:%M"), String(wt[z.tm_wday]) + " " + jetztText(T->datum_kurz), problem ? z2 : b, problem);
  } else {
    zeigen(T->zeit_fehlt, z2);
  }
#else
  zeigen(z1, z2);
#endif
}

// Karte lesen (MFRC522-Bibliothek). Gibt die UID als Hex-Text zurück, genau wie der Pi-Treiber
// zeit/rfid_mfrc522.py, damit eine Karte an allen Terminals gleich heißt; "" = keine neue Karte.
// PICC_HaltA legt die Karte schlafen, sie meldet sich erst nach dem Wegnehmen wieder.
String uidLesen() {
  if (!rfid.PICC_IsNewCardPresent() || !rfid.PICC_ReadCardSerial()) return "";
  String uid;
  char buf[3];
  for (byte i = 0; i < rfid.uid.size; i++) {
    snprintf(buf, sizeof(buf), "%02X", rfid.uid.uidByte[i]);   // wie zeit/rfid_mfrc522.py: z. B. 04A1B2C3
    uid += buf;
  }
  rfid.PICC_HaltA();
  return uid;
}

// Alle I²C-Adressen abfragen und gefundene Geräte im seriellen Monitor ausgeben (Hilfe bei falscher LCD-Adresse).
void i2cScan() {
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) Serial.printf("I2C-Gerät gefunden: 0x%02X\n", a);
  }
}

// ------------------------------------------------------------------ Arduino
// Einmal nach dem Einschalten: Pins, Anzeige, RC522, Flash-Puffer, WLAN (bis 10 s warten),
// Zeitzone und NTP (bis 5 s warten), erster Ping. Klappt WLAN oder NTP nicht sofort, geht es
// trotzdem weiter – das WLAN verbindet sich im Hintergrund neu, die Zeit kommt später.
void setup() {
  Serial.begin(115200);
  for (int p : {PIN_LED_GRUEN, PIN_LED_ROT, PIN_SUMMER}) { pinMode(p, OUTPUT); digitalWrite(p, LOW); }
#ifdef ANZEIGE_ST7789
  // Farbdisplay am SPI-Bus des RC522: Bus zuerst starten, dann beide Geräte mit eigenem CS
  SPI.begin(PIN_SPI_SCK, PIN_SPI_MISO, PIN_SPI_MOSI);
  if (PIN_TFT_BL >= 0) { pinMode(PIN_TFT_BL, OUTPUT); digitalWrite(PIN_TFT_BL, HIGH); }
  tft.init(TFT_BREITE, TFT_HOEHE);
  tft.setRotation(TFT_DREHUNG);
  tft.setTextWrap(false);
  sprache("");
  zeigen("tapGrid", T->startet);
#else
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  i2cScan();
  lcd.init();
  lcd.backlight();
  sprache("");
  zeigen("tapGrid", T->startet);
  SPI.begin(PIN_SPI_SCK, PIN_SPI_MISO, PIN_SPI_MOSI, PIN_RC522_SS);
#endif
  rfid.PCD_Init();
  Serial.printf("tapGrid ESP32 v%s, RC522 Version 0x%02X\n", VERSION, rfid.PCD_ReadRegister(MFRC522::VersionReg));
  puffer.begin("tapgrid", false);
  WiFi.mode(WIFI_STA);
  WiFi.setHostname("tapgrid-esp32");   // vor begin()
  WiFi.setAutoReconnect(true);
  WiFi.begin(WLAN_SSID, WLAN_PASSWORT);
#ifdef WLAN_SENDELEISTUNG
  WiFi.setTxPower(WLAN_SENDELEISTUNG);    // ESP32-C3 Super Mini: schwache Antenne, siehe config.h
#endif
  zeigen("tapGrid", T->wlan);
  for (int i = 0; i < 40 && WiFi.status() != WL_CONNECTED; i++) delay(250);
  configTzTime(ZEITZONE, NTP_SERVER, "pool.ntp.org");
  for (int i = 0; i < 20 && !zeitOk(); i++) delay(250);
  Serial.printf("WLAN %s, IP %s, Zeit %s\n", WiFi.status() == WL_CONNECTED ? "ok" : "fehlt",
                WiFi.localIP().toString().c_str(), zeitOk() ? jetztText("%F %T").c_str() : "fehlt");
  ping();
  letzterPing = millis();
}

// Hauptschleife, siehe Überblick oben. Darf nie lange blockieren (außer während einer HTTPS-Anfrage).
void loop() {
  gruen.tick(); rot.tick(); summer.tick();
  uint32_t jetzt = millis();

  String uid = uidLesen();
  // Dieselbe Karte erst wieder buchen, wenn sie 3 s nicht mehr gelesen wurde (liegt sie auf dem
  // Gehäuse, meldet der RC522 sie nach jedem Wecken erneut). Die Sperrzeit prüft zusätzlich der Server.
  if (uid.length() && !(uid == letzteUid && jetzt - letzteUidMs < GLEICHE_KARTE_MS)) {
    letzteUid = uid;
    karteGelesen(uid);
  }
  if (uid.length()) letzteUidMs = jetzt;

  if (seitenAnzahl) {                                    // Meldung läuft
    if (jetzt - seiteSeit >= SEITE_MS) {
      if (++seiteNr >= seitenAnzahl) seitenAnzahl = 0;
      else {
        seiteSeit = jetzt;
#ifndef ANZEIGE_ST7789
        zeigen(seiten[seiteNr][0], seiten[seiteNr][1]);   // Farbdisplay: Meldung bleibt einfach stehen
#endif
      }
    }
    return;
  }
  if (jetzt - letzterPing >= PING_MS || (!online && jetzt - letzterPing >= SYNC_MS)) {
    letzterPing = jetzt;
    ping();
  }
  if (online && pufferAnzahl() && jetzt - letzterSync >= SYNC_MS) {
    letzterSync = jetzt;
    nachreichen();
  }
  ruhe();
  delay(20);
}
