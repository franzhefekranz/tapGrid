---
title: "tapGrid – Bedienungsanleitung"
subtitle: "Für Mitarbeiter, Personalabteilung und Administratoren"
---

## 1. Überblick

tapGrid besteht aus zwei Teilen: dem **Terminal** am Eingang, an dem Sie mit Ihrer Karte stempeln, und der **Weboberfläche**, in der Sie Ihre Zeiten ansehen, exportieren und Anträge stellen. Beide greifen auf dieselben Daten zu; eine Buchung am Terminal ist sofort im Web sichtbar.

### Rollen

Jeder Benutzer hat genau eine Rolle. Höhere Rollen können alles, was die darunterliegenden können.

| Rolle | Wer | Darf zusätzlich |
| --- | --- | --- |
| Mitarbeiter | alle Beschäftigten | eigene Zeiten, Summen, Saldo und Urlaub ansehen und exportieren; Korrektur- und Urlaubsanträge stellen |
| Mitarbeiter mit Selbsterfassung | Außendienst, Homeoffice, Montage | eigene Kommen-/Gehen-Zeiten direkt eingeben, ohne Antrag; die Einträge zählen sofort, bis HR sie validiert hat, sind sie als „nicht validiert“ markiert |
| Personalabteilung (HR) | Personal, Teamleitung | alle Mitarbeiter (außer Administratoren) verwalten, Karten zuordnen, Buchungen korrigieren, selbst erfasste Zeiten validieren, Abwesenheiten und Feiertage pflegen, Anträge entscheiden, Anwesenheit sehen, Sammelexport |
| Administrator | IT / Geschäftsführung | Rollen HR und Admin vergeben, Administratoren bearbeiten, Mitarbeiter deaktivieren, Terminals verwalten, Einstellungen, Protokoll, Datensicherung |

### Anmelden

1. Im Browser die Adresse des Terminals öffnen, z. B. `https://tapgrid.local` oder `https://<IP-Adresse>` (bei der Verwaltung erfragen).
2. Benutzername und Passwort eingeben, **Anmelden** klicken.
3. Bei der ersten Anmeldung verlangt das System ein eigenes Passwort (mindestens 8 Zeichen).

Die Verbindung ist verschlüsselt (HTTPS). Meldet der Browser beim ersten Aufruf „Verbindung nicht privat“, hat die IT das Stammzertifikat von tapGrid auf diesem PC noch nicht eingerichtet. Bitte dann nicht einfach bestätigen, sondern die IT informieren.

Nach 30 Minuten ohne Aktivität werden Sie automatisch abgemeldet. Nach drei falschen Passwörtern wird die Anmeldung kurz gesperrt; die Wartezeit steigt mit jedem weiteren Fehlversuch (höchstens 5 Minuten).

![Bild 1: Anmeldeseite](../bilder/de/bild01.png)

### Sprache

Ganz unten auf jeder Seite stehen die verfügbaren Sprachen, z. B. „Deutsch · English“. Ein Klick schaltet die Weboberfläche um; angemeldete Benutzer behalten die Wahl dauerhaft. Ohne eigene Wahl richtet sich tapGrid nach der Spracheinstellung des Browsers und sonst nach der Standardsprache, die der Administrator festlegt. Exporte (PDF, Excel, CSV) erscheinen in der gewählten Sprache, auch Datumsformat und Dezimalzeichen passen sich an. Die Sprache der Terminals stellt der Administrator ein (Abschnitt 5.3).

## 2. Terminal: Stempeln

Zum Stempeln halten Sie Ihre Karte oder Ihren Schlüsselanhänger flach auf das Kartensymbol unter dem Bildschirm, bis der Ton kommt (unter 1 Sekunde). Das Terminal entscheidet selbst: Die erste Buchung ist **Kommen**, die nächste **Gehen**, dann wieder Kommen usw. Eine Taste zum Auswählen gibt es nicht.

Im Ruhezustand zeigt das Terminal Uhrzeit, Datum und den Hinweis „Bitte Karte vorhalten“. Die Pfeile zeigen nach unten zum Kartensymbol.

![Bild 2: Terminal im Ruhezustand](../bilder/de/bild02.png)

Nach dem Vorhalten erscheint für etwa 5 Sekunden eine farbige Meldung mit Ihrem Namen, der gebuchten Uhrzeit, Ihrer Arbeitszeit von heute und Ihrem Gleitzeitsaldo. Tippen auf den Bildschirm schließt die Meldung sofort.

![Bild 3: Meldungen am Terminal (Kommen, Gehen, Schon gebucht, Karte unbekannt)](../bilder/de/bild03.png)

| Farbe | Bild | Meldung | Ton | LED | Bedeutung |
| --- | --- | --- | --- | --- | --- |
| Grün | Pfeil hinein in die offene Tür | KOMMEN 07:42 | 1 kurzer Piep | grün leuchtet | Arbeitsbeginn gebucht |
| Blau | Pfeil weg von der geschlossenen Tür | GEHEN 16:31 | 2 kurze Pieps | grün blinkt 2× | Arbeitsende gebucht |
| Gelb | Uhr | Schon gebucht | 1 leiser Piep | grün flackert | Karte innerhalb von 60 Sekunden erneut vorgehalten; nichts wurde gebucht |
| Orange | WLAN durchgestrichen | Gespeichert | 1 leiser Piep | grün flackert | Server nicht erreichbar, Buchung wird nachgereicht (siehe unten) |
| Rot | Karte mit Fragezeichen | Karte unbekannt | langer Ton | rot leuchtet | Karte ist niemandem zugeordnet; bei HR melden und die angezeigte UID nennen |
| Rot | Karte mit X | Karte gesperrt | langer Ton | rot leuchtet | Karte wurde gesperrt; bei HR melden |
| Rot | Warndreieck | Fehler | langer Ton | rot leuchtet | anderer Fehler, der Text nennt den Grund |

Die Bilder erscheinen auf dem Touch-Bildschirm und dem Farbdisplay gleich, damit man die Meldung auch ohne Lesen auf einen Blick erkennt. Das zweizeilige LCD zeigt nur Text.

### Pausen

Für eine Pause stempeln Sie **Gehen** und danach wieder **Kommen**. Gestempelte Pausen werden angerechnet. Wer nicht stempelt, bekommt die gesetzliche Pause automatisch abgezogen: über 6 Stunden 30 Minuten, über 9 Stunden 45 Minuten (§ 4 Arbeitszeitgesetz). Bereits gestempelte Pausen zählen dabei mit. An Tagen, die als **Montageeinsatz** markiert sind, wird keine Pause automatisch abgezogen (3.8).

### Stempeln vergessen

Haben Sie morgens oder abends nicht gestempelt, beantragen Sie die fehlende Buchung in der Weboberfläche unter **Anträge** (Abschnitt 3.4). Ein „Kommen“ ohne „Gehen“, das älter als 16 Stunden ist, gilt als vergessen: Die nächste Karte bucht dann wieder „Kommen“, und der Vortag wird mit ⚠ „Gehen fehlt“ markiert.

### Hinweise für die Verwaltung

- Terminal neu starten: 5× schnell in die linke obere Ecke des Bildschirms tippen; es startet nach 3 Sekunden neu. Zum Anhalten für Wartung siehe Einrichtungsanleitung 7.3.
- Zeile unten im Ruhebildschirm: Zustand des Kartenlesers (z. B. „RFID-Leser bereit“ oder eine Fehlermeldung).

### Server nicht erreichbar

Weitere Terminals (z. B. in Werkstatt oder Lager) buchen über das Netzwerk beim zentralen Server. Ist die Verbindung kurz unterbrochen, zeigt das Terminal eine orange Meldung „GESPEICHERT“: Die Buchung wird zwischengespeichert und automatisch nachgereicht, sobald der Server wieder erreichbar ist. Ob es „Kommen“ oder „Gehen“ wird, entscheidet dann der Server. In der Monatsansicht erscheint die Buchung violett mit dem Hinweis „offline nachgereicht“.

![Bild 3a: Terminal ohne Serververbindung](../bilder/de/bild3a.png)

Solange die Verbindung fehlt, steht im Ruhebildschirm unten „Server NICHT erreichbar“. Bitte bei längeren Störungen die IT informieren: Zwischengespeicherte Buchungen gehen bei einem Stromausfall des Terminals verloren und müssen dann per Antrag nachgetragen werden.

### Terminal mit zweizeiligem Display (LCD 1602)

Manche Terminals haben statt des Touch-Bildschirms ein kleines zweizeiliges Display. Bedienung, Farben der LEDs und Töne sind gleich. Nach dem Vorhalten der Karte zeigt das Display zwei Seiten nacheinander (je 2,5 Sekunden): zuerst Art, Uhrzeit und Name, dann die Arbeitszeit von heute und den Saldo.

![Bild 3b: Anzeigen am LCD-Terminal](../bilder/de/bild3b.png)

## 3. Mitarbeiter

Als Mitarbeiter sehen Sie oben drei Menüpunkte: **Übersicht**, **Meine Zeiten** und **Anträge**. Rechts stehen Ihr Name, Ihre Rolle sowie **Passwort** und **Abmelden**.

### 3.1 Übersicht

Die Startseite zeigt auf einen Blick, wo Sie stehen.

![Bild 4: Übersicht eines Mitarbeiters](../bilder/de/bild04.png)

| Kachel | Inhalt |
| --- | --- |
| Status | Anwesend (grüner Punkt) oder Abwesend, mit der letzten Buchung |
| Heute (netto) | heutige Arbeitszeit nach Pausenabzug; „läuft“, solange Sie eingestempelt sind |
| Diese Woche | Arbeitszeit plus Gutschriften (Urlaub, Krank) der laufenden Woche, darunter das Wochensoll |
| Dieser Monat | Ist des Monats, Soll bis heute und die Differenz |
| Gleitzeitsaldo | Ihr Stundenkonto seit Eintritt inklusive Übertrag; rot = Minusstunden |
| Urlaub | Resttage im Jahr; Anspruch, genommen und bereits geplant |

Fehlen Buchungen im aktuellen Monat, erscheint ein gelber Hinweis mit Link zu den Anträgen.

### 3.2 Meine Zeiten

Diese Seite zeigt einen Monat Tag für Tag. Mit ◀ und ▶ blättern Sie, über das Monatsfeld springen Sie direkt.

![Bild 5: Monatsansicht „Meine Zeiten“](../bilder/de/bild05.png)

| Spalte | Bedeutung |
| --- | --- |
| Buchungen | ▶ = Kommen (grün), ■ = Gehen (orange), violett = von HR korrigiert oder per Antrag nachgetragen; Maus darüber zeigt die Begründung |
| Brutto | Zeit zwischen Kommen und Gehen |
| Pause | gestempelte Pausen (Lücken zwischen Gehen und Kommen) |
| Abzug | automatisch abgezogene Pause nach Arbeitszeitgesetz |
| Netto | Brutto minus Abzug = angerechnete Arbeitszeit |
| Soll | Tagessoll (Wochenstunden ÷ Arbeitstage); 0 an Feiertagen und freien Tagen |
| Diff. | Netto + Gutschrift − Soll; grün = Plus, rot = Minus |
| Bemerkung | Feiertag, Abwesenheit (Urlaub, Krank …), 🔧 Montage, Warnungen wie ⚠ „Gehen fehlt nach 07:52“ und – wenn Aufträge eingeschaltet sind – „Aufträge 8,00 von 8,50“ (rot, solange noch Zeit unverteilt ist) |
| Tag | öffnet die Tagesseite: Montageeinsatz markieren und Stunden auf Aufträge verteilen (3.8) |

Wochenenden sind grau, Feiertage hellblau, der heutige Tag hat links einen blauen Strich. Die Kacheln über der Tabelle fassen den Monat zusammen; „Saldo zum Monatsende“ ist Ihr Stundenkonto am letzten Tag des Monats.

### 3.3 Zeiten exportieren

Der Export steht direkt über der Monatstabelle.

![Bild 6: Export-Leiste](../bilder/de/bild06.png)

1. **Von** und **Bis** wählen (vorbelegt mit dem angezeigten Monat, höchstens 400 Tage).
2. **Format** wählen:
   - **PDF (Nachweis)**: Monatsnachweis im Querformat mit Summen, Saldo und Unterschriftsfeldern; zum Abheften oder Abzeichnen.
   - **Excel**: Stunden als Dezimalzahlen (8,50 = 8 h 30 min), zum Weiterrechnen.
   - **CSV**: Stunden im eingestellten Format (Standard dezimal, z. B. 7,75) plus eine Spalte Netto dezimal, Semikolon-getrennt; öffnet in Excel mit Umlauten.
3. **Exportieren** klicken, die Datei wird heruntergeladen.

**Drucken** druckt die Seite so, wie sie angezeigt wird, ohne Menü und Formulare.

### 3.4 Anträge stellen

Auf der Seite **Anträge** beantragen Sie fehlende Buchungen und Abwesenheiten. HR entscheidet darüber; erst nach der Genehmigung wird gebucht.

![Bild 7: Anträge stellen und Status verfolgen](../bilder/de/bild07.png)

**Buchung nachtragen** (links), z. B. wenn Sie das Gehen vergessen haben:

1. Datum und Uhrzeit eingeben, Art **Kommen** oder **Gehen** wählen.
2. Begründung eintragen (Pflicht), **Antrag stellen** klicken.

**Urlaub / Abwesenheit** (rechts):

1. Von- und Bis-Datum wählen; Wochenenden und Feiertage werden automatisch ausgelassen.
2. Art wählen: Urlaub, Sonderurlaub, Berufsschule/Fortbildung oder Gleitzeit (Freizeitausgleich, geht vom Saldo ab).
3. Optional eine Bemerkung, dann **Antrag stellen**.

Krankmeldungen trägt HR ein. Unten in **Meine Anträge** sehen Sie den Status (offen, genehmigt, abgelehnt) mit Bearbeiter und Antwort. Offene Anträge können Sie mit **Zurückziehen** löschen.

### 3.5 Passwort und Sprache ändern

Oben rechts auf **Passwort** klicken, das aktuelle und zweimal das neue Passwort (mindestens 8 Zeichen) eingeben, **Speichern**. Passwort vergessen: HR oder Administrator setzt ein neues Startpasswort; beim nächsten Anmelden wählen Sie wieder ein eigenes.

Darunter legen Sie Ihre **Sprache** fest. „Wie Browser / Systemstandard“ entfernt die eigene Wahl wieder.

![Bild 8: Passwort und Sprache ändern](../bilder/de/bild08.png)

### 3.6 Zeiten selbst erfassen (Rolle „Selbsterfassung“)

Mitarbeiter mit der Rolle **Mitarbeiter mit Selbsterfassung** haben zusätzlich den Menüpunkt **Erfassen**. Dort tragen sie ihre Zeiten selbst ein, ohne Antrag, z. B. im Außendienst, auf Montage oder im Homeoffice. Am Terminal stempeln können sie weiterhin ganz normal.

![Bild 8a: Zeiten erfassen](../bilder/de/bild8a.png)

- **Jetzt stempeln** (nur für heute): optional eine Notiz eingeben und **Kommen** bzw. **Gehen** klicken. Die Uhrzeit kommt vom Server.
- **Nachtragen**: Tag mit ◀ ▶ oder dem Datumsfeld wählen, Uhrzeit, Art und Notiz eingeben, **Hinzufügen**. Tage in der Zukunft sind gesperrt.
- **Ändern oder löschen**: geht nur bei eigenen Einträgen, die noch nicht validiert sind.

Alle selbst erfassten Einträge zählen sofort in Tages-, Monatssumme und Saldo. Bis die Personalabteilung sie geprüft hat, sind sie gestrichelt als **nicht validiert** markiert, im Export mit „?“ hinter der Uhrzeit bzw. „nicht validiert“ in den Hinweisen. Lehnt HR einen Eintrag ab, verschwindet er aus der Berechnung; der Grund steht in der Tagesansicht der Personalabteilung und im Protokoll. Unten auf der Seite listet **Alle noch nicht validierten Einträge** alles auf, was noch offen ist.

### 3.7 Mit dem Handy stempeln (Außendienst, Homeoffice, Montage)

Wenn die Personalabteilung es für Sie eingerichtet hat, stempeln Sie unterwegs mit dem Handy. Das Handy braucht dafür **kein Internet**: Jede Buchung wird auf dem Handy gespeichert und übertragen, sobald es wieder im **Firmen-WLAN** ist. Von außen besteht keine Verbindung zum Server.

**Einmal einrichten (im Firmen-WLAN):**

1. Die IT installiert das Firmenzertifikat auf dem Handy (siehe Einrichtungsanleitung, Kapitel 14). Ohne Zertifikat meldet die Seite „braucht eine sichere Verbindung“.
2. Von der Personalabteilung bekommen Sie einen **Kopplungscode** (8 Zeichen, 24 Stunden gültig) und die Adresse, z. B. `https://192.168.178.50/mobil/`.
3. Die Adresse öffnen – Android: in **Chrome**, iPhone: in **Safari** – den Code eingeben und **Koppeln** tippen. Oben erscheint „Gekoppelt für …“ mit Ihrem Namen.
4. Die Seite zum Startbildschirm hinzufügen (Chrome: ⋮ → **Zum Startbildschirm hinzufügen**; Safari: Teilen □↑ → **Zum Home-Bildschirm**). Dann öffnet sie sich wie eine App, auch ohne Netz.

![Bild 8b: Handy koppeln](../bilder/de/bild22.png){width=40%}

![Bild 8c: Gestempelt und übertragen](../bilder/de/bild23.png){width=30%}

**Stempeln:** App öffnen und **Kommen** bzw. **Gehen** tippen. „Nächste Buchung“ zeigt, was als Nächstes dran ist. Es gibt drei Wege:

- **Knopf** in der App, wie oben.
- **NFC-Tag (Android):** **NFC-Tag lesen** tippen, dann den Tag (z. B. Ihre Firmenkarte) ans Handy halten. Kommen und Gehen wechseln sich ab.
- **Tag, der die App öffnet (Android und iPhone):** Mit **Tag beschreiben** (Android) wird ein NFC-Aufkleber so beschrieben, dass Antippen die App öffnet und sofort bucht. Auf dem iPhone richtet die IT dafür einen Kurzbefehl ein (Kapitel 14).

**Auftrag wählen** (wenn Ihr Betrieb Aufträge eingeschaltet hat): Vor **Kommen** einen Auftrag aus der Liste wählen. Die Zeit bis zum nächsten **Gehen** wird diesem Auftrag gutgeschrieben; unter dem Knopf steht, welcher Auftrag gerade läuft. Wechseln Sie beim selben Kunden zu einem anderen Auftrag, neuen Auftrag wählen und **Auftrag wechseln** tippen – das bucht Gehen und sofort wieder Kommen. Sie können beliebig oft am Tag kommen und gehen. Die Auswahl ist freiwillig: Zeit ohne Auftrag verteilen Sie später auf der Tagesseite (3.8). Die Liste kommt bei jeder Übertragung neu vom Server und steht daher auch ohne Netz bereit.

Jede Buchung wird mit der **Ortszeit** gespeichert. Auf einer Montage in Shanghai steht im Zeitnachweis also 07:30 Ortszeit, nicht 00:30 deutscher Zeit; die Dauer wird trotzdem richtig berechnet, auch wenn Sie unterwegs die Zeitzone wechseln. In **Meine Zeiten** sind solche Buchungen mit 🌐 markiert.

**Ohne Netz:** Die Buchung erscheint unter **noch nicht übertragen**. Zurück im Firmen-WLAN die App einmal öffnen (oder **Jetzt übertragen** tippen); danach steht die Zahl wieder auf 0 und **heute** und **Saldo** sind aktuell. Während die App offen ist, versucht sie es jede Minute selbst. Antwortet die gewohnte Adresse nicht, probiert die App alle Adressen, die der Server zuletzt genannt hat, und die von Hand eingetragenen (**Weitere Adresse des Servers**, z. B. die IP-Adresse eines Notebooks im Handy-Hotspot – sie steht in tapGrid unter **Mobil stempeln**).

**Als Datei übertragen:** Gibt es kein gemeinsames Netz mit dem Server, tippen Sie **Als Datei übertragen**. Die App erzeugt eine signierte Datei mit allen noch nicht übertragenen Buchungen und bietet sie zum Teilen an (Mail, Messenger, Cloud) oder speichert sie als Download. HR oder Sie selbst lesen sie unter **Mobil stempeln → Datei vom Handy importieren** ein (4.11). Die Buchungen bleiben auf dem Handy, bis sie per WLAN bestätigt sind oder Sie nach dem Einlesen **Exportierte löschen** tippen; doppelt eingelesene oder zusätzlich per WLAN übertragene Buchungen erkennt der Server und übernimmt sie nur einmal.

![Bild 8d: Gebucht ohne Netz – die Buchung wartet auf dem Handy](../bilder/de/bild24.png){width=30%}

**Bitte beachten:**

- **Browserdaten der Seite nicht löschen** und die App nicht deinstallieren, solange noch etwas „nicht übertragen“ ist – sonst sind diese Buchungen verloren und müssen per Antrag nachgetragen werden.
- **Uhrzeit des Handys nicht von Hand verstellen.** Automatische Uhrzeit und Zeitzone eingeschaltet lassen; der Server erkennt verstellte Uhren, und die Buchungen gehen dann zur Prüfung an HR.
- **iPhone:** die App mindestens einmal pro Woche öffnen bzw. vom Home-Bildschirm aus benutzen, sonst darf Safari ihre Daten löschen.
- **Handy verloren oder neu:** sofort HR Bescheid geben. HR sperrt das alte Handy und gibt Ihnen einen neuen Kopplungscode. Buchungen, die noch auf dem alten Handy lagen, tragen Sie per Antrag nach.
- Mobil gebuchte Zeiten zählen sofort. Die Personalabteilung sieht sie sich stichprobenartig an; Auffälliges (z. B. verstellte Uhr) steht als **nicht validiert** zur Prüfung.

### 3.8 Montageeinsatz und Stunden auf Aufträge verteilen

In der Monatsansicht (3.2) führt der Link **Tag** am Ende jeder Zeile zur Tagesseite. Dort tragen Sie zwei Dinge nach, die das Terminal nicht wissen kann:

![Bild 25: Tagesseite mit Montageeinsatz und Stunden je Auftrag](../bilder/de/bild25.png)

**Montageeinsatz:** Haken setzen und **Speichern**, wenn Sie an diesem Tag auf Montage oder im Außendienst waren. Dann wird keine Pause automatisch abgezogen; es zählt die Zeit zwischen Kommen und Gehen abzüglich der gestempelten Pausen. Die Pausenpflicht nach dem Arbeitszeitgesetz gilt auch auf Montage – machen Sie Ihre Pausen und stempeln Sie sie, oder halten Sie sich an die Absprache mit Ihrem Betrieb. Ob Sie den Haken selbst setzen dürfen, legt der Administrator fest (5.3); sonst markiert HR den Tag. Jede Änderung steht im Protokoll, HR kann die Markierung jederzeit zurücknehmen.

**Stunden je Auftrag** (nur wenn Ihr Betrieb das eingeschaltet hat): Auftrag aus der Liste wählen, Dauer eintragen und **Hinzufügen**. Die Dauer geht als `2:30` oder `2,5` (Stunden). Einen Tag können Sie auf beliebig viele Aufträge verteilen; die Kachel oben zeigt, wie viel noch offen ist. Ist noch nichts verteilt, steht die ganze Nettozeit schon im Feld. Eine falsche Zeile löschen Sie mit **Löschen** und tragen sie neu ein.

- Die Zuordnung ändert weder Ihre Buchungen noch Ihren Saldo; sie zeigt nur, wofür die Zeit verwendet wurde.
- Stunden lassen sich für heute und vergangene Tage eintragen, nicht im Voraus.
- In der Liste stehen nur offene Aufträge. Fehlt ein Auftrag, wenden Sie sich an die Personalabteilung.
- Zeilen mit **⏱ gestempelt** stammen aus Blöcken, die Sie mit dem Handy bei einem Auftrag gestempelt haben (3.7). Sie werden aus den Buchungen berechnet und ändern sich mit ihnen; zum Ändern korrigieren Sie die Buchung, nicht die Zeile.
- Wer mehr verteilt, als er gearbeitet hat, sieht einen roten Hinweis; gespeichert wird trotzdem, damit nichts verloren geht. Bitte prüfen, ob eine Buchung fehlt.

## 4. Personalabteilung (HR)

HR hat alle Funktionen der Mitarbeiter (für die eigenen Zeiten) und zusätzlich die Menüpunkte **Anwesenheit**, **Mitarbeiter**, **Anträge prüfen**, **Validierung**, **Mobil stempeln**, **Karten** und **Feiertage**. Administratoren kann HR nicht bearbeiten, und eigene Anträge kann HR nicht selbst genehmigen.

### 4.1 Übersicht

Unter den eigenen Kacheln steht der Bereich **Verwaltung** mit Zählern: wie viele Mitarbeiter gerade anwesend sind, wie viele Anträge offen sind, wie viele Einträge auf Validierung warten und wie viele unbekannte Karten am Terminal gelesen wurden. Ein Klick führt jeweils zur passenden Seite.

![Bild 9: Übersicht für HR mit Verwaltungszählern](../bilder/de/bild09.png)

### 4.2 Anwesenheit

Die Liste zeigt alle aktiven Mitarbeiter mit Status (grüner Punkt = anwesend), letzter Buchung und einer heutigen Abwesenheit. Mit **aktualisieren** laden Sie den aktuellen Stand, etwa für eine Evakuierungsliste. Ein Klick auf den Namen öffnet dessen Zeiten.

![Bild 10: Anwesenheitsliste](../bilder/de/bild10.png)

### 4.3 Mitarbeiter verwalten

**Mitarbeiter** listet alle Benutzer mit Personalnummer, Rolle, Karte, Wochensoll und aktuellem Saldo. Inaktive erscheinen grau.

![Bild 11: Mitarbeiterliste](../bilder/de/bild11.png)

Neuen Mitarbeiter anlegen:

1. **+ Neuer Mitarbeiter** klicken.
2. Vorname, Nachname, Benutzername (Login) und ein Startpasswort (mindestens 8 Zeichen) eingeben. Der Mitarbeiter muss es bei der ersten Anmeldung ändern.
3. Rolle wählen: HR kann **Mitarbeiter**, **Mitarbeiter mit Selbsterfassung** oder **Personalabteilung** vergeben.
4. **Eintritt / Saldo-Start**: ab diesem Tag zählt das Soll.
5. **Sollstunden pro Woche**, **Urlaubstage pro Jahr** und **Arbeitstage** setzen. Das Tagessoll ist Wochenstunden ÷ Arbeitstage (z. B. 20 h an Mo–Mi = 6:40 pro Tag).
6. **Übertrag Gleitzeit**: Stunden aus einem alten System, z. B. `12,5` oder `-3`.
7. Optional eine **Sprache** wählen (sonst gilt der Systemstandard), Karte zuordnen (Abschnitt 4.4) und **Speichern**.

![Bild 12: Neuen Mitarbeiter anlegen, unten die zuletzt gelesenen unbekannten Karten](../bilder/de/bild12.png)

Zum Bearbeiten in der Liste auf **bearbeiten** klicken. Ein neues Passwort setzen Sie, indem Sie es eintragen; leer lassen = unverändert. Wer **aktiv** abwählt, sperrt den Zugang und die Karte, die Zeiten bleiben erhalten.

### 4.4 Karten zuordnen

Neue Karten werden ohne Eintippen der Nummer eingelernt:

1. Die neue Karte einmal ans Terminal halten. Es zeigt rot „Karte unbekannt“ mit der UID.
2. In der Weboberfläche **Karten** öffnen. Die Karte steht unter **Unbekannte Karten** mit Uhrzeit und Terminal.
3. Mitarbeiter in der Auswahl wählen und **Zuordnen** klicken. Die nächste Buchung mit dieser Karte zählt sofort.

![Bild 13: Unbekannte und vergebene Karten](../bilder/de/bild13.png)

Alternativ beim Anlegen oder Bearbeiten eines Mitarbeiters unten auf eine der zuletzt gelesenen Karten klicken; die UID wird ins Feld übernommen. **Verwerfen** entfernt versehentlich gelesene Fremdkarten aus der Liste. Verlorene Karte: beim Mitarbeiter das UID-Feld leeren und speichern, dann neue Karte zuordnen.

**USB-Leser am Schreibtisch:** Mit einem 13,56-MHz-USB-Leser, der wie eine Tastatur tippt, ins UID-Feld klicken und die Karte auflegen. Auch eine dezimale Nummer (z. B. `3569595041`) wird richtig umgerechnet; die Karte funktioniert danach an allen Terminals (Einrichtungsanleitung 15.5).

### 4.5 Zeiten anderer Mitarbeiter ansehen

In **Meine Zeiten** erscheint für HR rechts oben eine Auswahl aller Mitarbeiter. In jeder Zeile steht rechts **bearbeiten** für die Tageskorrektur. Zusätzlich gibt es den Knopf **Alle Mitarbeiter exportieren** (ein PDF mit einer Seite je Mitarbeiter, eine Excel-Datei mit einem Blatt je Mitarbeiter oder eine gemeinsame CSV) und eine Zeile zum Eintragen von Abwesenheiten.

![Bild 14: Monatsansicht eines Mitarbeiters aus Sicht von HR](../bilder/de/bild14.png)

### 4.6 Buchungen korrigieren

Über **bearbeiten** in der Monatsansicht öffnen Sie einen einzelnen Tag. Oben stehen Netto, Soll und Differenz, darunter alle Buchungen.

![Bild 15: Tag bearbeiten – die ersetzte Buchung bleibt durchgestrichen sichtbar](../bilder/de/bild15.png)

- **Ändern**: Uhrzeit oder Art anpassen, Grund eingeben, **Ändern** klicken.
- **Löschen**: Grund eingeben, **Löschen** klicken (z. B. bei einer Doppelbuchung).
- **Neue Buchung**: Uhrzeit, Art und Grund eingeben, **Hinzufügen**.

Der Grund ist immer Pflicht. Nichts wird überschrieben: Die ursprüngliche Buchung bleibt durchgestrichen mit „(ersetzt/gelöscht)“ stehen, die neue zeigt Quelle „korrektur“, den Grund und Ihren Namen. Jede Änderung steht außerdem im Protokoll. Mit ◀ und ▶ wechseln Sie zum Vor- oder Folgetag.

### 4.7 Abwesenheiten eintragen

- **Einzelner Tag**: in der Tagesansicht unten unter **Abwesenheit an diesem Tag** die Art wählen, ggf. **halber Tag** ankreuzen, **Speichern**. „– keine –“ entfernt die Abwesenheit.
- **Zeitraum**: in der Monatsansicht des Mitarbeiters in der Zeile **Abwesenheit von / bis** Daten und Art wählen, **Eintragen**. Wochenenden, freie Tage und Feiertage werden übersprungen; die Meldung nennt die Zahl der eingetragenen Arbeitstage.

| Art | Wirkung auf den Saldo |
| --- | --- |
| Urlaub | Tagessoll wird gutgeschrieben, zählt gegen den Urlaubsanspruch |
| Krank | Tagessoll wird gutgeschrieben |
| Sonderurlaub | Tagessoll wird gutgeschrieben |
| Berufsschule / Fortbildung | Tagessoll wird gutgeschrieben |
| Gleitzeit (Freizeitausgleich) | keine Gutschrift, der Tag geht vom Saldo ab |

### 4.8 Anträge prüfen

**Anträge prüfen** listet alle offenen Anträge mit Mitarbeiter, Inhalt und Begründung. Der Name führt zum betroffenen Monat, damit Sie den Antrag vorher prüfen können.

![Bild 16: Offene und zuletzt bearbeitete Anträge](../bilder/de/bild16.png)

1. Optional eine Antwort eintragen (sieht der Mitarbeiter).
2. **Genehmigen**: Eine Buchung wird mit Quelle „antrag“ eingetragen, ein Urlaub für alle Arbeitstage des Zeitraums.
3. **Ablehnen**: Es wird nichts gebucht, der Mitarbeiter sieht Status und Antwort.

### 4.9 Feiertage

Gesetzliche Feiertage werden für das eingestellte Bundesland automatisch berechnet. Ergänzen Sie hier regionale Feiertage (z. B. Mariä Himmelfahrt in katholischen Gemeinden Bayerns), Betriebsurlaub oder halbe Tage wie Heiligabend und Silvester. An einem halben Feiertag gilt das halbe Tagessoll. Manuelle Einträge lassen sich mit **entfernen** löschen.

![Bild 17: Feiertage mit manuellen Einträgen für Heiligabend und Silvester](../bilder/de/bild17.png)

### 4.10 Selbst erfasste Zeiten validieren

Unter **Validierung** stehen alle Einträge von Mitarbeitern mit Selbsterfassung, die noch niemand geprüft hat, je Mitarbeiter und Tag in einem Kasten. Darin sehen Sie alle Buchungen des Tages (offene gestrichelt), Notizen, Netto, Soll und Differenz. Die Zahl der offenen Einträge steht auch in der Übersicht unter **Zu validieren**.

![Bild 17a: Selbst erfasste Zeiten validieren](../bilder/de/bild17a.png)

1. Mit **Monat** bei Bedarf die Umgebung prüfen (z. B. ob ein Gehen fehlt).
2. Häkchen bei den Einträgen setzen, die geprüft werden sollen (vorausgewählt: alle offenen des Tages).
3. **Markierte validieren**: Die Einträge werden normal, Ihr Name und die Uhrzeit werden gespeichert.
4. **Markierte ablehnen**: Grund eintragen (Pflicht), dann klicken. Die Einträge zählen nicht mehr, bleiben aber mit dem Grund nachvollziehbar.

Vier-Augen-Prinzip: Eigene Einträge und Einträge von Administratoren validiert immer eine andere Person; im Kasten steht dann ein Hinweis statt der Knöpfe. Aus demselben Grund kann HR die eigenen Buchungen unter **bearbeiten** nicht selbst korrigieren. Das übernimmt eine Kollegin, ein Kollege oder der Administrator.

Die Rolle **Mitarbeiter mit Selbsterfassung** vergeben Sie im Mitarbeiterformular unter **Rolle**.

### 4.11 Mobil stempeln: Handys koppeln und Stichprobe

Unter **Mobil stempeln** (nur sichtbar, wenn der Administrator es in den Einstellungen eingeschaltet hat) verwalten Sie die Handys der Mitarbeiter, die unterwegs stempeln.

![Bild 17b: Mobil stempeln – Kopplungscode, gekoppelte Handys und Stichprobe](../bilder/de/bild17b.png)

**Handy koppeln:**

1. Unten Mitarbeiter wählen, eine Bezeichnung für das Handy eingeben (z. B. „Galaxy S24“) und **Kopplungscode erzeugen** klicken.
2. Der grüne Kasten zeigt den Code und die Adresse. Beides dem Mitarbeiter geben. Der Code gilt 24 Stunden und nur einmal; ein Mitarbeiter kann mehrere Handys haben.
3. Der Mitarbeiter koppelt im Firmen-WLAN (3.7). In der Liste steht dann **gekoppelt** mit Datum statt **wartet auf Kopplung**.

**Datei vom Handy importieren:** Hat ein Handy keine Verbindung zum Server, bringt der Mitarbeiter die Datei aus der App (3.7) z. B. per Mail mit. Datei wählen und **Importieren**. Der Server prüft die Signatur des Handys und jeder Buchung genauso wie bei der WLAN-Übertragung; die Meldung nennt, wie viele Buchungen neu übernommen wurden. Bereits übertragene Buchungen werden übersprungen, eine veränderte Datei wird abgewiesen. Jedes Einlesen steht im Protokoll.

**Adressen des Servers:** Darunter stehen alle Adressen, unter denen Handys den Server erreichen. Wechselt der Server das Netz (Notebook im Handy-Hotspot), kommt die neue Adresse automatisch dazu, und das Zertifikat wird binnen 30 Sekunden erneuert.

**Sperren:** Ein verlorenes, verkauftes oder ausgetauschtes Handy sofort **sperren**. Es kann dann nichts mehr übertragen, auch keine noch gespeicherten Buchungen. **Freigeben** hebt das auf (z. B. Handy wiedergefunden). Für ein neues Handy einen neuen Code erzeugen.

**Wie der Server prüft:** Jede Buchung ist auf dem Handy signiert und mit der vorigen verkettet. Beim Übertragen prüft der Server Signatur, Lückenlosigkeit, ob die Handyuhr verstellt wurde, ob die Zeit vor der letzten Übertragung oder in der Zukunft liegt oder zu alt ist, ob Kommen und Gehen sich abwechseln und ob ein Arbeitsblock ungewöhnlich lang ist (Grenzen in den Einstellungen, 5.3).

- **Unauffällige Buchungen** zählen sofort und stehen hier unter **Mobile Buchungen – Stichprobe** mit dem Status **neu**.
- **Auffällige Buchungen** zählen ebenfalls, stehen aber zusätzlich als **nicht validiert** unter **Validierung** (4.10). Der Grund steht in der Notiz, z. B. „mobil gebucht: Uhr des Handys wurde verstellt“. Mit der Maus über **zur Prüfung** sehen Sie ihn auch hier.

**Stichprobe:** Die Liste zeigt je Buchung **Ortszeit** mit Ort und UTC-Abstand (z. B. „Shanghai (UTC+8)“) und daneben die **Zeit am Firmensitz**. Ein Klick auf den Namen öffnet den Tag zum Korrigieren. Geprüfte Buchungen anhaken und **Markierte als angesehen** klicken; mit **alle anzeigen** sehen Sie auch die bereits angesehenen. Wie viele Sie ansehen, legt Ihr Betrieb fest – z. B. jede Woche ein paar Tage je Mitarbeiter, dazu alle Tage mit Auffälligkeiten.

**Zeitzonen:** Arbeitstag und Uhrzeit richten sich nach der Ortszeit am Einsatzort; Dauer, Pausen und Saldo werden in UTC gerechnet und stimmen daher auch über Zeitzonenwechsel hinweg. In der Tagesansicht (4.6) steht bei mobilen Buchungen der Ort dabei, im Export (CSV, Excel, PDF) unter Hinweise bzw. Bemerkung „Ortszeit Shanghai (UTC+8)“.

### 4.12 Aufträge verwalten und auswerten

Der Menüpunkt **Aufträge** erscheint, sobald der Administrator „Stunden Aufträgen zuordnen“ eingeschaltet hat (5.3).

![Bild 26: Aufträge anlegen, importieren und abschließen](../bilder/de/bild26.png)

**Anlegen:** Auftragsnummer, Bezeichnung und Kunde eintragen und **Hinzufügen**. Die Nummer muss eindeutig sein; Bezeichnung und Kunde können Sie in der Liste jederzeit ändern und mit **Speichern** übernehmen.

**Import aus dem ERP oder einer Tabelle:** Eine CSV-Datei wählen und **Importieren**. tapGrid erkennt Semikolon, Komma oder Tab, Umlaute in UTF-8 oder Windows-Kodierung (Excel „CSV (Trennzeichen-getrennt)“) und übliche Spaltennamen in der Kopfzeile:

| Feld | erkannte Spaltennamen (Beispiele) |
| --- | --- |
| Auftragsnummer (Pflicht) | Auftragsnummer, Auftragsnr, Nummer, Projekt, Order, Number |
| Bezeichnung | Bezeichnung, Beschreibung, Titel, Name, Description |
| Kunde | Kunde, Kundenname, Customer |
| Status | Status, Aktiv, Offen – „abgeschlossen“, „erledigt“, „closed“ oder „0“ schließt den Auftrag |

Ohne erkennbare Kopfzeile gilt die Reihenfolge Nummer, Bezeichnung, Kunde. Neue Nummern werden angelegt, vorhandene aktualisiert; gelöscht wird nichts. Die Meldung nach dem Import nennt, wie viele Aufträge neu, geändert oder unverändert sind, und welche Zeilen keine Nummer hatten. Den Import können Sie beliebig oft wiederholen, z. B. jede Woche mit dem aktuellen Export aus der Warenwirtschaft.

**Abschließen:** Fertige Aufträge mit **Abschließen** aus der Auswahlliste der Mitarbeiter nehmen. Die bereits zugeordneten Stunden bleiben erhalten; **Wieder öffnen** macht das rückgängig.

**Mit dem Handy gestempelte Aufträge:** Wählt ein Mitarbeiter beim Kommen einen Auftrag (3.7), erscheint der Block bis zum Gehen automatisch als Zeile **⏱ gestempelt** auf der Tagesseite und in der Auswertung. Wird die Buchung korrigiert oder abgelehnt, rechnet tapGrid die Zeile neu. Ist die Auftragsnummer am Server unbekannt (z. B. inzwischen gelöscht), wird die Buchung ohne Auftrag übernommen und trägt einen Hinweis.

**Stunden anderer Mitarbeiter verteilen:** In der Monatsansicht eines Mitarbeiters (4.5) auf **Tag** klicken – dieselbe Seite wie in 3.8, hier auch zum Markieren eines Montageeinsatzes, wenn Mitarbeiter das nicht selbst dürfen.

![Bild 27: Auswertung je Auftrag und Mitarbeiter](../bilder/de/bild27.png)

**Auswertung:** **Auswertung** oben rechts oder ein Klick auf eine Auftragsnummer. Zeitraum, Auftrag und Mitarbeiter wählen, dann **Anzeigen**. Links stehen die Stunden je Auftrag mit der Zahl der beteiligten Personen, rechts je Mitarbeiter, darunter jede einzelne Zuordnung mit Notiz; ein Klick auf das Datum öffnet den Tag. **Excel** liefert ein Blatt mit allen Zuordnungen (Stunden dezimal, zum Weiterrechnen) und ein Blatt mit den Summen je Auftrag, **CSV** dieselben Zeilen für die Nachkalkulation oder Rechnungsstellung im ERP.

## 5. Administrator

Der Administrator darf alles, was HR darf, und hat zusätzlich die Menüpunkte **Einstellungen**, **Terminals** und **Protokoll**. Legen Sie mindestens zwei Administratoren an, damit der Zugang nicht an einer Person hängt.

### 5.1 Rollen vergeben und Administratoren verwalten

Im Mitarbeiterformular stehen dem Administrator alle Rollen zur Auswahl, also auch **Administrator**. Er kann außerdem andere Administratoren bearbeiten und ihr Passwort zurücksetzen. Die eigene Rolle lässt sich nicht ändern, damit sich niemand versehentlich aussperrt.

![Bild 18: Mitarbeiter bearbeiten als Administrator, die Rollenauswahl enthält zusätzlich „Administrator“](../bilder/de/bild18.png)

### 5.2 Mitarbeiter deaktivieren

In der Mitarbeiterliste steht für Administratoren hinter jedem aktiven Mitarbeiter **deaktivieren**. Nach einer Bestätigung wird der Zugang gesperrt und die Karte freigegeben, sodass sie neu vergeben werden kann. Die Zeitdaten werden nicht gelöscht, weil Arbeitszeitnachweise aufbewahrt werden müssen (mindestens 2 Jahre).

![Bild 19: Mitarbeiterliste mit „deaktivieren“](../bilder/de/bild19.png)

### 5.3 Einstellungen

![Bild 20: Einstellungen und Datensicherung](../bilder/de/bild20.png)

| Einstellung | Wirkung |
| --- | --- |
| Firmenname | erscheint im Kopf der Weboberfläche, im PDF-Nachweis und am Terminal |
| Bundesland | bestimmt die automatisch berechneten Feiertage |
| Standardsprache | Sprache der Terminals, der Exporte und der Weboberfläche für Benutzer ohne eigene Wahl |
| Begrüßung am Terminal | Text im blauen Hinweis des Ruhebildschirms; leer lassen, dann zeigt jedes Terminal „Bitte Karte vorhalten“ in seiner Sprache |
| Stunden anzeigen als | Dezimalzahl (Standard, 7,75 h = 7 Stunden 45 Minuten) oder Stunden:Minuten (7:45 h); gilt für Weboberfläche, Exporte, Terminals und Handys. Uhrzeiten werden immer als 07:42 angezeigt |
| „Kommen“ ohne „Gehen“ gilt nach … Stunden als vergessen | Standard 16; bei Nachtschichten länger als 16 h entsprechend erhöhen |
| Gesetzliche Pausen automatisch abziehen | an: Abzug nach § 4 ArbZG; aus: es zählen nur gestempelte Pausen |
| Mitarbeiter dürfen eigene Tage als Montageeinsatz markieren | an (Standard): jeder markiert seine Tage selbst (3.8); aus: nur HR |
| Stunden Aufträgen zuordnen | schaltet den Menüpunkt **Aufträge** (4.12) und die Stundenverteilung auf der Tagesseite (3.8) frei |
| Mobil stempeln mit dem Handy erlauben | schaltet Menüpunkt **Mobil stempeln** und die Handy-Seite `/mobil/` frei (4.11); aus: Handys können weder koppeln noch übertragen |
| Einzelplatz | für Selbstständige mit einem einzigen Benutzer (Einrichtungsanleitung 0.6): blendet Anträge, Anwesenheit, Karten und Terminals aus und erlaubt, eigene Buchungen selbst zu validieren. In Firmen ausgeschaltet lassen – dort gilt das Vier-Augen-Prinzip |
| Mobile Buchungen älter als … Tage zur Prüfung | Standard 30; ältere Buchungen werden übernommen, aber als nicht validiert markiert |
| Arbeitsblöcke länger als … Stunden zur Prüfung | Standard 14; längere Blöcke zwischen Kommen und Gehen gehen zur Prüfung |

Firmenname, Begrüßung und Sprache übernehmen die Terminals spätestens nach einer Minute. Ein einzelnes Terminal kann eine eigene Sprache haben (Eintrag `sprache` in seiner `config.ini`, siehe Einrichtungsanleitung). Wie weitere Sprachen hinzukommen, beschreibt die Einrichtungsanleitung im Kapitel „Sprachen“.

### 5.4 Datensicherung

Unter **Einstellungen → Backup herunterladen** erhalten Sie eine vollständige Kopie der Datenbank als `.db`-Datei, auch während am Terminal gestempelt wird. Empfehlung: einmal pro Woche sichern und außerhalb des Pi aufbewahren. Zum Wiederherstellen ersetzt die IT die Datenbankdatei auf dem Pi bei gestopptem Dienst.

### 5.5 Protokoll

**Protokoll** zeigt die letzten 500 Aktionen mit Zeit, Benutzer und Details: Anmeldungen, Exporte, angelegte und geänderte Mitarbeiter (mit Liste der geänderten Felder), Buchungskorrekturen mit altem und neuem Wert und Grund, Abwesenheiten, Kartenzuordnungen, Antragsentscheidungen, Einstellungen und Backups.

![Bild 21: Protokoll](../bilder/de/bild21.png)

### 5.6 Terminals verwalten

Neben dem Terminal am Server können beliebig viele weitere Terminals buchen. Jedes meldet sich mit einem eigenen Zugangsschlüssel (Token) beim Server an. Unter **Terminals** sehen Sie alle Terminals mit Status: **online** heißt, das Terminal hat sich in den letzten 3 Minuten gemeldet. Außerdem stehen dort Zeitpunkt der letzten Meldung, IP-Adresse und Softwareversion.

![Bild 21a: Terminals, direkt nach dem Anlegen eines neuen Terminals](../bilder/de/bild21a.png)

Neues Terminal anlegen:

1. Unten einen Namen eingeben (z. B. „Werkstatt“), **Anlegen** klicken.
2. Der gelbe Kasten zeigt die fertigen Zeilen für die `config.ini` des Terminals mit Serveradresse und Token. **Jetzt kopieren**: Das Token wird nur dieses eine Mal angezeigt.
3. Die IT trägt die Zeilen am Terminal ein (siehe Einrichtungsanleitung). Nach dem Start erscheint es hier als online.

- **Sperren**: Das Terminal kann sofort nicht mehr buchen, z. B. bei Diebstahl oder Außerbetriebnahme. **Freigeben** hebt das auf.
- **Neues Token**: erzeugt einen neuen Schlüssel, der alte wird sofort ungültig. Danach muss die `config.ini` am Terminal angepasst werden.

In den **Einstellungen** gilt die neue **Sperrzeit gleiche Karte** für alle Terminals (Standard 60 Sekunden).

## 6. Häufige Fragen und Fehlerbehebung

### Terminal und Karten

| Problem | Ursache | Lösung |
| --- | --- | --- |
| Terminal zeigt rot „Karte unbekannt“ | Karte ist niemandem zugeordnet | HR ordnet die Karte unter **Karten** zu (4.4) |
| Terminal zeigt rot „Karte gesperrt“ | Mitarbeiter ist inaktiv | HR oder Admin setzt den Mitarbeiter wieder auf aktiv |
| Terminal zeigt gelb „Schon gebucht“ | Karte innerhalb von 60 s erneut vorgehalten | nichts tun; nach 60 s ist wieder eine Buchung möglich |
| Karte piept nicht | Karte zu weit weg, schräg oder kein 13,56-MHz-Chip (MIFARE) | Karte flach und mittig auf das Symbol legen; Statuszeile am Terminal prüfen |
| Statuszeile „RFID-Leser Fehler“ | Leser nicht erreichbar | IT: Verkabelung und SPI prüfen (siehe README) |
| Terminal zeigt orange „GESPEICHERT“ | Server kurz nicht erreichbar | nichts tun, die Buchung wird nachgereicht; bei längerer Störung IT informieren |
| Terminal meldet „Terminal am Server nicht freigegeben“ | Terminal gesperrt oder Token falsch | Admin prüft unter **Terminals** |

### Zeiten und Weboberfläche

| Problem | Ursache | Lösung |
| --- | --- | --- |
| Falsch gestempelt (Gehen statt Kommen) | Umschaltlogik nach einer vergessenen Buchung | Korrekturantrag stellen; HR korrigiert den Tag |
| Tag zeigt ⚠ „Gehen fehlt“ | abends nicht ausgestempelt | Antrag „Buchung nachtragen“ mit Art **Gehen** |
| Minus am Tag trotz voller Anwesenheit | Pausenabzug nach Arbeitszeitgesetz | Spalte **Abzug** prüfen; gestempelte Pausen werden angerechnet |
| Urlaub fehlt im Saldo | Antrag noch offen | Status unter **Anträge** prüfen |
| Menüpunkt **Erfassen** fehlt | Rolle ist nicht „Mitarbeiter mit Selbsterfassung“ | bei HR nachfragen |
| Eigener Eintrag lässt sich nicht ändern | bereits validiert oder kein selbst erfasster Eintrag | Korrekturantrag stellen |
| „Keine Berechtigung“ | Funktion gehört zu einer höheren Rolle | bei HR oder Administrator nachfragen |
| „Ungültiges Formular-Token“ | Seite lag zu lange offen, Sitzung abgelaufen | Seite neu laden, ggf. neu anmelden |
| Anmeldung gesperrt | mehrere falsche Passwörter | kurz warten; bei vergessenem Passwort HR fragen |
| Handy: „braucht eine sichere Verbindung“ | Firmenzertifikat fehlt auf dem Handy oder die Seite wurde mit `http://` geöffnet | IT installiert das Zertifikat; Adresse mit `https://` öffnen |
| Handy: „Kein Firmen-WLAN – Buchungen bleiben gespeichert“ | nicht im Firmen-WLAN oder Server aus | im Firmen-WLAN die App öffnen; die Buchungen gehen nicht verloren |
| Handy: „Dieses Handy ist gesperrt“ / „nicht mehr gekoppelt“ | HR hat das Handy gesperrt oder die Kopplung gelöscht | bei HR melden; offene Buchungen per Antrag nachtragen |
| Handy: „Kopplungscode ungültig oder abgelaufen“ | Tippfehler, älter als 24 h oder schon benutzt | neuen Code bei HR holen |
| Mobile Buchung steht als „nicht validiert“ | Server hat etwas Auffälliges erkannt (Grund in der Notiz) | HR prüft unter **Validierung** |
| Browser meldet „Verbindung nicht privat“ | Stammzertifikat auf dem PC fehlt | IT richtet das Zertifikat ein; nicht einfach bestätigen |
| Weboberfläche in der falschen Sprache | Browsersprache oder gespeicherte Auswahl | unten auf der Seite die Sprache wählen oder unter **Passwort** festlegen |

*Die Screenshots stammen aus einer Testinstallation mit erfundenen Mitarbeitern. Die Bilder des Touch-Terminals und des LCD-Displays sind im Design des Terminal-Programms nachgestellt; auf dem echten Display können Schrift und Abstände leicht abweichen.*
