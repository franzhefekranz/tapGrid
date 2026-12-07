# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Mehrsprachigkeit: alle Texte von Weboberfläche, Terminal, LCD und Export.

Die Texte stehen in i18n/texte.csv – eine Zeile je Text, eine Spalte je Sprache:

    schluessel;bereich;max;hinweis;de;en;fr ...
    nav.uebersicht;web;;Menüpunkt;Übersicht;Overview;Aperçu

Die Datei lässt sich direkt mit Excel/LibreOffice bearbeiten (UTF-8, Trennzeichen ; oder ,).
Eine neue Sprache ist eine neue Spalte – sie steht danach automatisch zur Auswahl.
Leere Zellen fallen auf Deutsch zurück. Platzhalter in geschweiften Klammern ({name})
werden beim Anzeigen ersetzt und dürfen nicht übersetzt werden.
"""
import contextvars
import csv
import io
import os
from datetime import date, datetime
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
ORDNER = Path(os.environ.get("TAPGRID_I18N", WURZEL / "i18n"))
TEXTE = ORDNER / "texte.csv"
QUELLE = "de"                         # Ausgangssprache, Rückfall für leere Zellen
META = ("schluessel", "bereich", "max", "hinweis", "id", "typ")

_aktuell = contextvars.ContextVar("tapgrid_sprache", default=None)
_standard = {"code": QUELLE}       # gilt für alle Threads, wenn nichts gesetzt ist (Terminal)
_cache = {"mtime": None, "texte": {}, "sprachen": [QUELLE], "meta": {}}


# --------------------------------------------------------------------------- CSV lesen/schreiben
def csv_lesen(pfad: Path):
    """Übersetzungstabelle lesen; erkennt Trennzeichen (``;`` ``,`` Tab) und Kodierung (UTF-8 mit/ohne BOM,
    Windows-1252).

    So funktioniert die Datei auch, nachdem jemand sie in Excel als „CSV (Trennzeichen-getrennt)“
    gespeichert hat. Leere Zeilen werden übersprungen, zu kurze Zeilen mit leeren Zellen aufgefüllt.

    Rückgabe: ``(spalten, zeilen)`` – zeilen als Liste von dicts ``{spalte: wert}``.
    """
    roh = Path(pfad).read_bytes()
    try:
        text = roh.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = roh.decode("cp1252")    # Excel „CSV (Trennzeichen-getrennt)“ unter Windows
    kopf = text.split("\n", 1)[0]
    trenner = max(";,\t", key=kopf.count)
    leser = csv.reader(io.StringIO(text, newline=""), delimiter=trenner)
    zeilen = [z for z in leser if any(x.strip() for x in z)]
    if not zeilen:
        return [], []
    spalten = [s.strip() for s in zeilen[0]]
    daten = []
    for z in zeilen[1:]:
        z = list(z) + [""] * (len(spalten) - len(z))
        daten.append({s: z[i] for i, s in enumerate(spalten) if s})
    return spalten, daten


def csv_schreiben(pfad: Path, spalten, zeilen):
    """Tabelle als UTF-8 mit BOM, Semikolon und CRLF schreiben – öffnet sich in Excel ohne Import-Assistent richtig.

    Anführungszeichen setzt der csv-Modul nur, wo nötig. In ``texte.csv`` kommen ``;`` und ``"``
    gar nicht vor (``tools/sprachen.py pruefen`` achtet darauf), damit auch die Vorschau auf GitHub
    die Datei fehlerfrei anzeigt.
    """
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    w.writerow(spalten)
    for z in zeilen:
        w.writerow([z.get(s, "") for s in spalten])
    Path(pfad).write_bytes(buf.getvalue().encode("utf-8-sig"))


def sprachspalten(spalten):
    """Spalten einer Tabelle, die Sprachen sind (alles außer den Meta-Spalten und Spalten, die mit ``_`` beginnen)."""
    return [s for s in spalten if s and s not in META and not s.startswith("_")]


def _laden():
    """``texte.csv`` in den Zwischenspeicher laden, aber nur, wenn sich die Datei seit dem letzten Laden geändert hat.

    Jeder Aufruf von :func:`t` prüft nur das Änderungsdatum; eine bearbeitete Übersetzung wirkt so
    ohne Neustart. ``\n`` in einer Zelle wird zum Zeilenumbruch.
    """
    try:
        mtime = TEXTE.stat().st_mtime
    except FileNotFoundError:
        return
    if mtime == _cache["mtime"]:
        return
    spalten, zeilen = csv_lesen(TEXTE)
    sprachen = sprachspalten(spalten)
    texte = {s: {} for s in sprachen}
    meta = {}
    for z in zeilen:
        k = z.get("schluessel", "").strip()
        if not k:
            continue
        meta[k] = z
        for s in sprachen:
            v = z.get(s, "")
            if v.strip():
                texte[s][k] = v.replace("\\n", "\n")
    _cache.update(mtime=mtime, texte=texte, sprachen=sprachen or [QUELLE], meta=meta)


# --------------------------------------------------------------------------- Sprache wählen
def sprachen() -> dict:
    """{'de': 'Deutsch', 'en': 'English', ...} in Spaltenreihenfolge der CSV."""
    _laden()
    return {s: _cache["texte"].get(s, {}).get("sprache.name", s) for s in _cache["sprachen"]}


def gueltig(code) -> str | None:
    """Normalisiert 'en-GB' -> 'en', gibt None für unbekannte Sprachen."""
    if not code:
        return None
    code = str(code).strip().replace("_", "-")
    verf = sprachen()
    for c in (code, code.split("-")[0].lower()):
        if c in verf:
            return c
    return None


def setze(code) -> str:
    """Sprache für den aktuellen Kontext setzen (eine Web-Anfrage), gibt den gültigen Code zurück.

    Über ``contextvars`` sieht jede gleichzeitige Anfrage nur ihre eigene Sprache, auch wenn der
    Webserver mehrere Threads benutzt. Unbekannte Sprachen fallen auf die Programm-Sprache zurück.
    """
    code = gueltig(code) or _standard["code"]
    _aktuell.set(code)
    return code


def setze_standard(code) -> str:
    """Sprache für das ganze Programm (Terminal, Kommandozeile)."""
    _standard["code"] = gueltig(code) or QUELLE
    return _standard["code"]


def zuruecksetzen():
    """Kontext-Sprache aufheben – danach gilt wieder die Programm-Sprache (setze_standard)."""
    _aktuell.set(None)


def aktuell() -> str:
    """Code der Sprache, die gerade gilt: Kontext-Sprache, sonst Programm-Sprache."""
    return _aktuell.get() or _standard["code"]


def aus_accept_language(kopf: str) -> str | None:
    """Beste verfügbare Sprache aus dem Browser-Header ``Accept-Language`` (z. B. ``de-DE,de;q=0.9,en;q=0.8``).

    Die Einträge werden nach ihrem Gewicht ``q`` sortiert; der erste, den tapGrid kennt, gewinnt.
    """
    kandidaten = []
    for teil in (kopf or "").split(","):
        code, _, q = teil.strip().partition(";q=")
        try:
            kandidaten.append((float(q or 1), code.strip()))
        except ValueError:
            pass
    for _, code in sorted(kandidaten, reverse=True):
        if gueltig(code):
            return gueltig(code)
    return None


# --------------------------------------------------------------------------- Übersetzen
def t(schluessel: str, sprache: str | None = None, **werte) -> str:
    """Text zum Schlüssel in der aktuellen (oder angegebenen) Sprache.

    Fehlt die Übersetzung, gilt Deutsch; fehlt auch das, wird der Schlüssel selbst angezeigt – so
    fällt ein vergessener Text sofort auf, statt dass eine Seite leer bleibt.
    werte: Platzhalter, z. B. ``t("dash.offen", n=3)`` für ``{n} offene Anträge``. Ist ein Platzhalter
    in einer Übersetzung kaputt, wird der Text ohne Ersetzung gezeigt statt eines Fehlers.
    """
    _laden()
    s = sprache or aktuell()
    tx = _cache["texte"]
    text = tx.get(s, {}).get(schluessel) or tx.get(QUELLE, {}).get(schluessel) or schluessel
    if werte:
        try:
            text = text.format(**werte)
        except (KeyError, IndexError, ValueError):
            pass                      # kaputter Platzhalter in der Übersetzung: lieber roh anzeigen
    return text


def hat(schluessel: str) -> bool:
    """Gibt es diesen Schlüssel in ``texte.csv``?"""
    _laden()
    return schluessel in _cache["meta"]


def schluessel(praefix: str = "") -> list:
    """Alle Schlüssel, die mit praefix beginnen (z. B. für Texte, die an JavaScript gehen)."""
    _laden()
    return sorted(k for k in _cache["meta"] if k.startswith(praefix))


def wochentag(i: int, lang: bool = False, sprache=None) -> str:
    """i = 0 (Montag) … 6 (Sonntag)."""
    return t(f"wt.{'lang' if lang else 'kurz'}.{i + 1}", sprache)


def monat(m: int, sprache=None) -> str:
    """m = 1 … 12."""
    return t(f"monat.{m}", sprache)


def datum(d, art: str = "datum", sprache=None) -> str:
    """Formatiert date/datetime/ISO-Text nach format.<art> (strftime-Muster aus der Tabelle)."""
    if not d:
        return ""
    if isinstance(d, str):
        d = datetime.fromisoformat(d) if len(d) > 10 else date.fromisoformat(d)
    return d.strftime(t("format." + art, sprache))


def dezimal(wert: float, stellen: int = 2, sprache=None) -> str:
    """Zahl mit ``stellen`` Nachkommastellen und dem Dezimalzeichen der Sprache (``7,75`` bzw. ``7.75``)."""
    return f"{wert:.{stellen}f}".replace(".", t("format.dezimalzeichen", sprache))
