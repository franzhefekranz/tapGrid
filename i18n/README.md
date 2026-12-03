# Übersetzungen / Translations

| Datei / File | Inhalt / Content |
| --- | --- |
| `texte.csv` | Weboberfläche, Terminal, LCD, Exporte / web interface, terminal, LCD, exports |
| `anleitung_bedienung.csv` | Bedienungsanleitung / user guide (aus/from `docs/anleitung/de/`) |
| `anleitung_einrichtung.csv` | Einrichtungsanleitung / setup guide |

**Deutsch:** CSV, UTF-8, Semikolon – direkt mit Excel öffnen. Eine Spalte je Sprache; eine neue Sprache ist eine neue Spalte. `{name}` und `\n` nicht übersetzen, Spalte `max` = höchstens so viele Zeichen (LCD). Werkzeug: `python3 tools/sprachen.py` (neu, export, import, pruefen, anleitungen). Anleitung: Einrichtungsanleitung, Kapitel 11.

**English:** CSV, UTF-8, semicolon – open directly in Excel. One column per language; a new language is a new column. Do not translate `{name}` and `\n`; column `max` = maximum number of characters (LCD). Tool: `python3 tools/sprachen.py` (neu, export, import, pruefen, anleitungen). Guide: setup guide, chapter 11.
