// Automatisch erzeugt von tools/esp32_texte.py aus i18n/texte.csv – nicht von Hand bearbeiten.
#pragma once

struct Texte {
  const char *karte_vorhalten;
  const char *server_offline;
  const char *server_offline_kurz;
  const char *karte_unbekannt;
  const char *karte_gesperrt;
  const char *verwaltung;
  const char *schon_gebucht;
  const char *gespeichert;
  const char *typ_in;
  const char *typ_out;
  const char *heute;
  const char *saldo;
  const char *fehler;
  const char *startet;
  const char *wlan;
  const char *wlan_fehlt;
  const char *zeit_fehlt;
  const char *puffer;
  const char *datum_kurz;
  const char *wt1;
  const char *wt2;
  const char *wt3;
  const char *wt4;
  const char *wt5;
  const char *wt6;
  const char *wt7;
};

static const Texte TEXTE_DE = {
  "Karte vorhalten",   // lcd.karte_vorhalten
  "Server offline",   // lcd.server_offline
  "! Server offline",   // lcd.server_offline_kurz
  "Karte unbekannt",   // lcd.karte_unbekannt
  "Karte gesperrt",   // lcd.karte_gesperrt
  "Verwaltung",   // lcd.verwaltung
  "Schon gebucht",   // lcd.schon_gebucht
  "Gespeich.  %s",   // lcd.gespeichert
  "KOMMEN",   // lcd.typ.in
  "GEHEN",   // lcd.typ.out
  "Heute%s h",   // lcd.heute
  "Saldo%s h",   // lcd.saldo
  "Fehler",   // lcd.fehler
  "startet ...",   // lcd.startet
  "WLAN verbinden",   // lcd.wlan
  "! WLAN fehlt",   // lcd.wlan_fehlt
  "Uhrzeit fehlt",   // lcd.zeit_fehlt
  "Puffer: %s",   // lcd.puffer
  "%d.%m.",   // format.datum_kurz
  "Mo",   // wt.kurz.1
  "Di",   // wt.kurz.2
  "Mi",   // wt.kurz.3
  "Do",   // wt.kurz.4
  "Fr",   // wt.kurz.5
  "Sa",   // wt.kurz.6
  "So",   // wt.kurz.7
};

static const Texte TEXTE_EN = {
  "Hold card here",   // lcd.karte_vorhalten
  "Server offline",   // lcd.server_offline
  "! Server offline",   // lcd.server_offline_kurz
  "Unknown card",   // lcd.karte_unbekannt
  "Card blocked",   // lcd.karte_gesperrt
  "See admin",   // lcd.verwaltung
  "Already booked",   // lcd.schon_gebucht
  "Saved      %s",   // lcd.gespeichert
  "IN",   // lcd.typ.in
  "OUT",   // lcd.typ.out
  "Today%s h",   // lcd.heute
  "Bal. %s h",   // lcd.saldo
  "Error",   // lcd.fehler
  "starting ...",   // lcd.startet
  "Connecting WiFi",   // lcd.wlan
  "! No WiFi",   // lcd.wlan_fehlt
  "No time yet",   // lcd.zeit_fehlt
  "Buffered: %s",   // lcd.puffer
  "%d/%m",   // format.datum_kurz
  "Mon",   // wt.kurz.1
  "Tue",   // wt.kurz.2
  "Wed",   // wt.kurz.3
  "Thu",   // wt.kurz.4
  "Fri",   // wt.kurz.5
  "Sat",   // wt.kurz.6
  "Sun",   // wt.kurz.7
};

static const Texte *texte_fuer(const char *code) {
  if (strncmp(code, "de", 2) == 0) return &TEXTE_DE;
  if (strncmp(code, "en", 2) == 0) return &TEXTE_EN;
  return &TEXTE_DE;
}
