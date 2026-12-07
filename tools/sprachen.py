#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Übersetzungen verwalten: Sprachen anlegen, für Online-Übersetzer exportieren, zurückholen, prüfen.

Alle Texte liegen als Tabellen in i18n/ (UTF-8, Semikolon, eine Spalte je Sprache):
    texte.csv                    Weboberfläche, Terminal, LCD, Exporte
    anleitung_bedienung.csv      Bedienungsanleitung, ein Absatz/Listenpunkt/Tabellenzeile je Zeile
    anleitung_einrichtung.csv    Einrichtungsanleitung
Die deutschen Anleitungen in docs/anleitung/de/ sind die Quelle; die Anleitungs-Tabellen und die
Anleitungen der anderen Sprachen (docs/anleitung/<sprache>/) erzeugt dieses Werkzeug.

Befehle:
    liste                          Sprachen und wie vollständig sie sind
    neu fr "Français"              neue Sprache = neue Spalte in allen Tabellen
    export fr                      uebersetzung/fr.xlsx: NUR die zu übersetzenden deutschen Texte in Spalte A
                                   -> Datei bei DeepL / Google Übersetzer hochladen, Ergebnis speichern
    import fr uebersetzung/fr_uebersetzt.xlsx
                                   übersetzte Datei zurück in die Tabellen schreiben (prüft Platzhalter)
    anleitungen                    Anleitungs-Tabellen mit docs/anleitung/de abgleichen und
                                   docs/anleitung/<sprache>/*.md erzeugen
    pruefen                        fehlende Übersetzungen, kaputte Platzhalter, zu lange LCD-Texte

Optionen für export: --von en (andere Ausgangssprache), --teil texte|bedienung|einrichtung|alle,
--alle-zeilen (auch schon übersetzte Zeilen), --format xlsx|csv|txt
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))

from zeit import i18n   # noqa: E402

ORDNER = i18n.ORDNER
TEXTE = i18n.TEXTE
ANLEITUNGEN = {   # Teil -> (Tabelle, Markdown-Dateiname)
    "bedienung": (ORDNER / "anleitung_bedienung.csv", "bedienungsanleitung.md"),
    "einrichtung": (ORDNER / "anleitung_einrichtung.csv", "einrichtungsanleitung.md"),
}
DOKU = WURZEL / "docs" / "anleitung"
AUSGABE = WURZEL / "uebersetzung"
QUELLE = i18n.QUELLE
SEG_SPALTEN_META = ["id", "typ"]

PLATZHALTER = re.compile(r"\{[a-z_]+\}|\\n|\]\([^)]*\)|%[a-zA-Z]")   # müssen unverändert bleiben


# --------------------------------------------------------------------------- Tabellen
def tabellen(teil="alle"):
    """[(name, pfad, schlüsselspalte)]"""
    t = []
    if teil in ("alle", "texte"):
        t.append(("texte", TEXTE, "schluessel"))
    for name, (pfad, _md) in ANLEITUNGEN.items():
        if teil in ("alle", name):
            t.append((name, pfad, "id"))
    return t


def _rel(p):
    """Pfad relativ zum Projektordner (für kurze Ausgaben); außerhalb unverändert."""
    try:
        return Path(p).relative_to(WURZEL)
    except ValueError:
        return p


def lesen(pfad):
    """Tabelle lesen wie ``i18n.csv_lesen``; fehlt die Datei, leere Tabelle."""
    if not Path(pfad).exists():
        return [], []
    return i18n.csv_lesen(pfad)


def platzhalter(text):
    """Platzhalter, Zeilenumbrüche, Link-Ziele und Datumsmuster – ohne Inhalt von `Code`-Abschnitten."""
    return sorted(PLATZHALTER.findall(re.sub(r"``.*?``|`[^`]*`", "", text or "")))


# --------------------------------------------------------------------------- Anleitungen <-> Segmente
def _seg_id(text):
    """Kennung eines Anleitungs-Bausteins: ``a`` + die ersten 10 Hex-Zeichen von SHA-1 des deutschen Textes.

    Ändert sich der deutsche Text, ändert sich die Kennung – der Baustein gilt dann als neu und
    seine alte Übersetzung wird nicht mehr verwendet (sie wäre ja veraltet).
    """
    return "a" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]


def segmentieren(md: str):
    """Zerlegt Markdown in Zeilen-Bausteine: (präfix, text, suffix, typ) oder (zeile, None, None, None).

    Übersetzt wird je Zeile nur der Textteil; Aufzählungszeichen, Überschriften-#, Tabellen-|,
    Bildpfade und Codeblöcke (als ein Baustein) bleiben erhalten.
    """
    teile = []
    zeilen = md.split("\n")
    i = 0
    im_kopf = zeilen and zeilen[0].strip() == "---"
    while i < len(zeilen):
        z = zeilen[i]
        if im_kopf:
            m = re.match(r'^(title|subtitle):\s*"(.*)"\s*$', z)
            if m:
                teile.append((f'{m.group(1)}: "', m.group(2), '"', "titel"))
            else:
                teile.append((z, None, None, None))
                if z.strip() == "---" and i > 0:
                    im_kopf = False
            i += 1
            continue
        if z.startswith("```"):
            j = i + 1
            while j < len(zeilen) and not zeilen[j].startswith("```"):
                j += 1
            inhalt = "\n".join(zeilen[i + 1:j])
            teile.append((z + "\n", inhalt, "\n" + (zeilen[j] if j < len(zeilen) else "```"), "code"))
            i = j + 1
            continue
        if not z.strip() or re.match(r"^\|?\s*:?-{3,}", z) or z.startswith("<!--"):
            teile.append((z, None, None, None))
        elif m := re.match(r"^(!\[)(.*?)(\]\(.*)$", z):
            teile.append((m.group(1), m.group(2), m.group(3), "bild"))
        elif m := re.match(r"^(#{1,6} )(.*)$", z):
            teile.append((m.group(1), m.group(2), "", "ueberschrift"))
        elif m := re.match(r"^(\s*(?:[-*] \[[ x]\] |[-*] |\d+\. ))(.*)$", z):
            teile.append((m.group(1), m.group(2), "", "liste"))
        elif z.lstrip().startswith("|"):
            teile.append(("", z, "", "tabelle"))
        else:
            teile.append(("", z, "", "absatz"))
        i += 1
    return teile


def anleitung_abgleichen(teil):
    """Liest docs/anleitung/de/<datei>, aktualisiert die Segment-Tabelle (vorhandene Übersetzungen bleiben)."""
    pfad, md_name = ANLEITUNGEN[teil]
    md = (DOKU / QUELLE / md_name).read_text(encoding="utf-8")
    spalten, alt = lesen(pfad)
    sprachen = i18n.sprachspalten(spalten) or [QUELLE] + [s for s in i18n.sprachen() if s != QUELLE]
    if QUELLE not in sprachen:
        sprachen.insert(0, QUELLE)
    alt_nach_text = {z[QUELLE]: z for z in alt}
    neu, gesehen, fehlend = [], set(), 0
    for _p, text, _s, typ in segmentieren(md):
        if text is None or not text.strip():
            continue
        sid = _seg_id(text)
        if sid in gesehen:
            continue
        gesehen.add(sid)
        z = {"id": sid, "typ": typ}
        vorher = alt_nach_text.get(text, {})
        for s in sprachen:
            z[s] = text if s == QUELLE else vorher.get(s, "")
            if s != QUELLE and not z[s].strip():
                fehlend += 1
        neu.append(z)
    i18n.csv_schreiben(pfad, SEG_SPALTEN_META + sprachen, neu)
    weg = len([z for z in alt if _seg_id(z[QUELLE]) not in gesehen])
    return len(neu), fehlend, weg


def anleitung_erzeugen(teil, sprache):
    """Schreibt docs/anleitung/<sprache>/<datei>.md aus der deutschen Vorlage und der Tabelle.

    Fehlt eine Übersetzung, bleibt der deutsche Text stehen (Codeblöcke: zuerst Englisch, dann Deutsch).
    Bilder: liegt bilder/<sprache>/<name> vor, wird es statt bilder/de/<name> verwendet.
    """
    pfad, md_name = ANLEITUNGEN[teil]
    md = (DOKU / QUELLE / md_name).read_text(encoding="utf-8")
    _sp, zeilen = lesen(pfad)
    tab = {z["id"]: z for z in zeilen}
    out, fehlend = [], 0
    for prefix, text, suffix, typ in segmentieren(md):
        if text is None:
            out.append(prefix)
            continue
        z = tab.get(_seg_id(text), {})
        ueb = (z.get(sprache) or "").strip("\n") if text.strip() else text
        if not ueb.strip():
            if text.strip():
                fehlend += 1
            ueb = (z.get("en") if typ == "code" else "") or text
        if typ == "bild":
            suffix = _bild_sprache(suffix, sprache)
        out.append(prefix + ueb + suffix)
    ziel = DOKU / sprache / md_name
    ziel.parent.mkdir(parents=True, exist_ok=True)
    kopf = (f"<!-- Automatisch erzeugt aus docs/anleitung/{QUELLE}/{md_name} und "
            f"i18n/{pfad.name} – nicht hier bearbeiten (tools/sprachen.py anleitungen) -->\n")
    text = "\n".join(out)
    if text.startswith("---"):
        ende = text.index("\n---", 3) + 4
        text = text[:ende] + "\n\n" + kopf + text[ende:]
    ziel.write_text(text, encoding="utf-8")
    return ziel, fehlend


def _bild_sprache(suffix, sprache):
    """Bildverweis ``](../bilder/de/x.png)`` auf die Sprache umbiegen, wenn es das Bild in dieser Sprache gibt."""
    m = re.match(r"^(\]\()(\.\./bilder/)" + QUELLE + r"/([^)]+)(\).*)$", suffix)
    if m and (DOKU / "bilder" / sprache / m.group(3)).exists():
        return f"{m.group(1)}{m.group(2)}{sprache}/{m.group(3)}{m.group(4)}"
    return suffix


# --------------------------------------------------------------------------- Befehle
def cmd_liste(_a):
    """Befehl ``liste``: je Sprache und Tabelle „übersetzt/gesamt“."""
    print(f"{'Sprache':<10}" + "".join(f"{n:>14}" for n, _p, _k in tabellen()))
    for code, name in i18n.sprachen().items():
        werte = []
        for _n, pfad, _k in tabellen():
            _s, z = lesen(pfad)
            n = sum(1 for r in z if r.get(QUELLE, "").strip())
            ok = sum(1 for r in z if r.get(QUELLE, "").strip() and (r.get(code) or "").strip())
            werte.append(f"{ok}/{n}")
        print(f"{code + ' ' + name:<10}"[:24].ljust(10) + "".join(f"{w:>14}" for w in werte))


def cmd_neu(a):
    """Befehl ``neu``: neue Sprachspalte in allen Tabellen anlegen; der Sprachname kommt in ``sprache.name``."""
    code = a.code.strip()
    if not re.fullmatch(r"[a-z]{2,3}(-[A-Z]{2})?", code):
        sys.exit("Sprachcode wie 'fr', 'es', 'pt-BR' angeben.")
    for _n, pfad, schl in tabellen():
        spalten, zeilen = lesen(pfad)
        if not spalten:
            continue
        if code in spalten:
            print(f"{pfad.name}: Spalte {code} gibt es schon")
            continue
        spalten.append(code)
        for z in zeilen:
            z[code] = ""
            if schl == "schluessel":
                if z["schluessel"] == "sprache.name":
                    z[code] = a.name
                elif z["schluessel"] == "sprache.code_html":
                    z[code] = code if "-" in code else f"{code}-{code.upper()}"
                elif z["schluessel"].startswith("format."):
                    z[code] = z.get(QUELLE, "")     # Datumsformat erst einmal wie Deutsch
        i18n.csv_schreiben(pfad, spalten, zeilen)
        print(f"{_rel(pfad)}: Spalte {code} angelegt")
    print(f"\nWeiter: python3 tools/sprachen.py export {code}  -> Datei übersetzen lassen -> import")


def _zu_uebersetzen(a):
    """[(tabelle, schlüssel, quelltext)] für den Export."""
    eintraege = []
    for name, pfad, schl in tabellen(a.teil):
        spalten, zeilen = lesen(pfad)
        if a.code not in spalten:
            sys.exit(f"{pfad.name}: Sprache {a.code} fehlt – zuerst: tools/sprachen.py neu {a.code} \"Name\"")
        for z in zeilen:
            quelle = z.get(a.von, "") or z.get(QUELLE, "")
            if not quelle.strip():
                continue
            if z.get("typ") == "code" or z.get("bereich") == "format" or z.get("schluessel", "").startswith("sprache."):
                continue                      # nicht maschinell übersetzen
            if (z.get(a.code) or "").strip() and not a.alle_zeilen:
                continue
            eintraege.append((name, z[schl], quelle))
    return eintraege


def cmd_export(a):
    """Befehl ``export``: zu übersetzende Texte als xlsx, csv oder txt schreiben (eine Zeile je Text) und dazu eine
    ``.zuordnung.json``, die festhält, welche Zeile zu welchem Schlüssel gehört.

    Zeilenumbrüche werden als ``⏎`` geschrieben, damit Online-Übersetzer jeden Text als eine Zeile behandeln.
    """
    eintraege = _zu_uebersetzen(a)
    if not eintraege:
        print("Nichts zu übersetzen – alles vorhanden (mit --alle-zeilen trotzdem exportieren).")
        return
    AUSGABE.mkdir(exist_ok=True)
    basis = AUSGABE / f"{a.code}{'' if a.teil == 'alle' else '_' + a.teil}"
    texte = [q.replace("\n", " ⏎ ") for _n, _k, q in eintraege]
    if a.format == "xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Alignment
        wb = Workbook()
        ws = wb.active
        ws.title = "Texte"
        for t in texte:
            ws.append([t])
        ws.column_dimensions["A"].width = 100
        for c in ws["A"]:
            c.alignment = Alignment(wrap_text=True, vertical="top")
        datei = basis.with_suffix(".xlsx")
        wb.save(datei)
    elif a.format == "csv":
        datei = basis.with_suffix(".csv")
        i18n.csv_schreiben(datei, ["text"], [{"text": t} for t in texte])
    else:
        datei = basis.with_suffix(".txt")
        datei.write_text("\n".join(texte) + "\n", encoding="utf-8")
    zuordnung = basis.with_suffix(".zuordnung.json")
    zuordnung.write_text(json.dumps({"sprache": a.code, "von": a.von, "zeilen": [[n, k] for n, k, _q in eintraege]},
                                    ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(eintraege)} Texte -> {_rel(datei)}")
    print(f"Zuordnung    -> {_rel(zuordnung)}  (nicht löschen, braucht der Import)")
    print("\nDatei bei DeepL (deepl.com/translator -> Dateien) oder Google Übersetzer (Dokumente) hochladen,"
          f"\nZielsprache wählen, Ergebnis speichern, dann:\n  python3 tools/sprachen.py import {a.code} <übersetzte Datei>")


def _datei_lesen(pfad: Path):
    """Übersetzte Datei lesen (xlsx: Spalte A, csv: erste Spalte, sonst Textzeilen)."""
    if pfad.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook
        ws = load_workbook(pfad, read_only=True).worksheets[0]
        return [("" if r[0] is None else str(r[0])) for r in ws.iter_rows(values_only=True)]
    if pfad.suffix.lower() == ".csv":
        _s, z = i18n.csv_lesen(pfad)
        return [next(iter(r.values()), "") for r in z]
    return pfad.read_text(encoding="utf-8-sig").rstrip("\n").split("\n")


def cmd_import(a):
    """Befehl ``import``: übersetzte Datei mit Hilfe der Zuordnung zurück in die Tabellen schreiben.

    Die Zeilenzahl muss genau stimmen. Je Text wird geprüft, ob alle Platzhalter ``{name}`` erhalten
    blieben; fehlerhafte Zeilen werden gemeldet und nicht übernommen.
    """
    datei = Path(a.datei)
    zuordnung = Path(a.zuordnung) if a.zuordnung else None
    if zuordnung is None:
        kandidaten = sorted(AUSGABE.glob(f"{a.code}*.zuordnung.json"), key=lambda p: p.stat().st_mtime)
        if not kandidaten:
            sys.exit("Keine Zuordnung gefunden – zuerst exportieren oder --zuordnung angeben.")
        zuordnung = kandidaten[-1]
    z = json.loads(zuordnung.read_text(encoding="utf-8"))
    texte = _datei_lesen(datei)
    while texte and not texte[-1].strip():
        texte.pop()
    if len(texte) != len(z["zeilen"]):
        sys.exit(f"{datei.name}: {len(texte)} Zeilen, erwartet {len(z['zeilen'])} – wurden Zeilen gelöscht oder "
                 "verschoben? Die Reihenfolge muss genau der exportierten Datei entsprechen.")
    pro_tabelle = {}
    for (tabelle, schl), text in zip(z["zeilen"], texte):
        pro_tabelle.setdefault(tabelle, {})[schl] = text.replace(" ⏎ ", "\n").replace("⏎", "\n").strip()
    warnungen = 0
    for name, pfad, schl_spalte in tabellen():
        if name not in pro_tabelle:
            continue
        spalten, zeilen = lesen(pfad)
        if a.code not in spalten:
            spalten.append(a.code)
        n = 0
        for r in zeilen:
            neu = pro_tabelle[name].get(r[schl_spalte])
            if neu is None:
                continue
            quelle = r.get(z.get("von") or QUELLE) or r.get(QUELLE, "")
            if platzhalter(neu) != platzhalter(quelle):
                warnungen += 1
                print(f"WARNUNG {name}/{r[schl_spalte]}: Platzhalter verändert\n   {quelle}\n   {neu}")
            r[a.code] = neu
            n += 1
        i18n.csv_schreiben(pfad, spalten, zeilen)
        print(f"{_rel(pfad)}: {n} Texte übernommen")
    print(f"\n{warnungen} Warnung(en). Danach: python3 tools/sprachen.py pruefen  und  anleitungen")


def cmd_anleitungen(_a):
    """Befehl ``anleitungen``: Bausteintabellen mit den deutschen Anleitungen abgleichen und die Anleitungen aller
    anderen Sprachen erzeugen.

    """
    for teil in ANLEITUNGEN:
        n, fehlend, weg = anleitung_abgleichen(teil)
        print(f"{_rel(ANLEITUNGEN[teil][0])}: {n} Bausteine"
              + (f", {weg} veraltete entfernt" if weg else ""))
        for code in i18n.sprachen():
            if code == QUELLE:
                continue
            ziel, f = anleitung_erzeugen(teil, code)
            print(f"  {_rel(ziel)}" + (f"  ({f} Bausteine noch auf Deutsch)" if f else ""))


def cmd_pruefen(a):
    """Befehl ``pruefen``: fehlende Übersetzungen, kaputte Platzhalter, zu lange LCD-Texte (Spalte ``max``) und
    verbotene Zeichen (``;`` und ``"`` in ``texte.csv``) melden.

    Exit-Code 1 bei Fehlern – so bricht die CI ab, bevor eine kaputte Übersetzung ausgeliefert wird.
    """
    fehler = warn = 0
    sprachen = list(i18n.sprachen())
    for name, pfad, schl in tabellen():
        spalten, zeilen = lesen(pfad)
        if name == "texte":                      # ohne Anführungszeichen: GitHub-Vorschau, einfache Editoren
            for r in zeilen:
                for k, v in r.items():
                    if v and (";" in v or '"' in v):
                        fehler += 1
                        print(f"Zeichen ; oder \" in texte.csv/{r[schl]} ({k}) – bitte · oder ″ verwenden")
        for r in zeilen:
            quelle = r.get(QUELLE, "")
            for code in sprachen:
                if code == QUELLE or code not in spalten:
                    continue
                v = r.get(code, "")
                if not v.strip():
                    if quelle.strip():
                        warn += 1
                        if a.ausfuehrlich:
                            print(f"fehlt   {code} {name}/{r[schl]}: {quelle[:60]}")
                    continue
                if r.get("typ") != "code" and platzhalter(v) != platzhalter(quelle):
                    fehler += 1
                    print(f"FEHLER  {code} {name}/{r[schl]}: Platzhalter {platzhalter(quelle)} -> {platzhalter(v)}")
                mx = r.get("max", "")
                if mx.strip().isdigit():
                    laenge = len(re.sub(r"\{zeit\}", "00:00", re.sub(r"\{wert\}", "x" * 8, v)))
                    if laenge > int(mx):
                        fehler += 1
                        print(f"FEHLER  {code} {name}/{r[schl]}: {laenge} Zeichen, erlaubt {mx}: {v!r}")
    print(f"{fehler} Fehler, {warn} fehlende Übersetzungen" + ("" if a.ausfuehrlich or not warn else
                                                            " (Einzelheiten mit --ausfuehrlich)"))
    sys.exit(1 if fehler else 0)


def main():
    """Kommandozeile mit Unterbefehlen (siehe Moduldokumentation)."""
    ap = argparse.ArgumentParser(description="Übersetzungen von tapGrid verwalten",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = ap.add_subparsers(dest="befehl", required=True)
    sub.add_parser("liste").set_defaults(f=cmd_liste)
    p = sub.add_parser("neu")
    p.add_argument("code")
    p.add_argument("name")
    p.set_defaults(f=cmd_neu)
    p = sub.add_parser("export")
    p.add_argument("code")
    p.add_argument("--von", default=QUELLE)
    p.add_argument("--teil", default="alle", choices=["alle", "texte", *ANLEITUNGEN])
    p.add_argument("--alle-zeilen", action="store_true")
    p.add_argument("--format", default="xlsx", choices=["xlsx", "csv", "txt"])
    p.set_defaults(f=cmd_export)
    p = sub.add_parser("import")
    p.add_argument("code")
    p.add_argument("datei")
    p.add_argument("--zuordnung")
    p.set_defaults(f=cmd_import)
    sub.add_parser("anleitungen").set_defaults(f=cmd_anleitungen)
    p = sub.add_parser("pruefen")
    p.add_argument("--ausfuehrlich", action="store_true")
    p.set_defaults(f=cmd_pruefen)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
