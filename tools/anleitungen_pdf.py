#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Baut die Anleitungen aller Sprachen als PDF.

Ablauf: Übersetzungstabellen abgleichen und docs/anleitung/<sprache>/*.md erzeugen (tools/sprachen.py),
dann je Anleitung pandoc (Markdown -> eigenständiges HTML mit Druck-CSS, Inhaltsverzeichnis und
eingebetteten Bildern) und Chrome/Chromium headless (--print-to-pdf) -> dist/anleitungen/.

Aufruf:
    python3 tools/anleitungen_pdf.py              # alle Sprachen
    python3 tools/anleitungen_pdf.py en           # nur Englisch
    python3 tools/anleitungen_pdf.py --html       # zusätzlich die HTML-Dateien behalten

Voraussetzungen: pandoc ≥ 2.19 und Google Chrome oder Chromium (Umgebungsvariable CHROME).
"""
import argparse
import datetime
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
sys.path.insert(0, str(WURZEL / "tools"))

from zeit import i18n   # noqa: E402
import sprachen          # noqa: E402

QUELLE = WURZEL / "docs" / "anleitung"
ZIEL = WURZEL / "dist" / "anleitungen"
CSS = QUELLE / "druck.css"
VORLAGE = QUELLE / "vorlage.html"
TEILE = {"bedienungsanleitung": "bedienung", "einrichtungsanleitung": "einrichtung"}


def finde_chrome() -> str:
    """Pfad von Chrome/Chromium (Umgebungsvariable ``CHROME`` hat Vorrang); bricht ab, wenn keiner gefunden wird."""
    for k in (os.environ.get("CHROME"), "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
              "chrome"):
        if k and shutil.which(k):
            return shutil.which(k)
    sys.exit("Kein Chrome/Chromium gefunden (Umgebungsvariable CHROME setzen).")


def version() -> str:
    """Git-Tag bzw. Commit für die Titelseite."""
    ref = os.environ.get("GITHUB_REF_NAME", "")
    if os.environ.get("GITHUB_REF_TYPE") == "tag" and ref:
        return ref
    try:
        return subprocess.run(["git", "describe", "--tags", "--always", "--dirty"], cwd=WURZEL,
                              capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def _css_text(s):
    """Text für einen CSS-String (``content: "…"``) maskieren – für Kopf- und Fußzeilen der PDF-Seiten."""
    return s.replace("\\", "\\\\").replace('"', '\\"')


def baue(md: Path, sprache: str, chrome: str, html_behalten: bool, v: str) -> Path:
    """Eine Anleitung in einer Sprache bauen: pandoc → HTML mit Druck-CSS, Titelseite, Stand und Inhaltsverzeichnis →
    Chrome ``--print-to-pdf``.

    md: Markdown der Anleitung; v: Versionsangabe für die Fußzeile; html_behalten: HTML zusätzlich
    nach ``dist/anleitungen`` legen (zur Fehlersuche). Gibt den Pfad des PDFs zurück.
    """
    t = lambda k, **w: i18n.t(k, sprache, **w)   # noqa: E731
    name = f"tapGrid_{t('anleitung.datei.' + TEILE.get(md.stem, md.stem))}_{sprache}"
    ZIEL.mkdir(parents=True, exist_ok=True)
    pdf = ZIEL / f"{name}.pdf"
    stand = t("anleitung.stand", datum=i18n.datum(datetime.date.today(), sprache=sprache)) + (f" · {v}" if v else "")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        titel = subprocess.run(["pandoc", str(md), "--to", "plain", "--template", str(_vorlage(tmp))],
                               capture_output=True, text=True, check=True).stdout.strip()
        titel = titel.replace("tapGrid – ", "")
        seite = t("anleitung.seite", seite='" counter(page) "', von='" counter(pages) "')
        kopf = tmp / "kopf.html"
        kopf.write_text(
            "<style>@page { @bottom-left { content: \"tapGrid · %s\"; font: 8pt 'DejaVu Sans', Arial, sans-serif; "
            "color: #7a8694; } @bottom-right { content: \"%s\"; font: 8pt 'DejaVu Sans', Arial, sans-serif; "
            "color: #7a8694; } } @page :first { @bottom-left { content: none; } @bottom-right { content: none; } }"
            " nav#TOC::before { content: \"%s\"; }</style>\n"
            % (_css_text(titel), seite, _css_text(t("anleitung.inhalt"))), encoding="utf-8")
        html = tmp / f"{name}.html"
        subprocess.run([
            "pandoc", str(md), "--from", "markdown+task_lists+link_attributes",
            "--to", "html5", "--standalone", "--embed-resources",
            "--resource-path", f"{md.parent}:{QUELLE}",
            "--template", str(VORLAGE), "--css", str(CSS), "--include-in-header", str(kopf),
            "--toc", "--toc-depth", "3",
            "--metadata", f"lang={t('sprache.code_html')}", "--metadata", f"date={stand}",
            "--metadata", f"pagetitle={name}", "--metadata", f"projekt_von={t('anleitung.projekt_von')}",
            "--metadata", f"quelle={t('anleitung.quelle')}", "--metadata", f"lizenz={t('anleitung.lizenz')}",
            "--output", str(html),
        ], check=True, cwd=md.parent)
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
                        "--run-all-compositor-stages-before-draw", "--virtual-time-budget=10000",
                        f"--print-to-pdf={pdf}", html.as_uri()],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if html_behalten:
            shutil.copy(html, ZIEL / html.name)
    if not pdf.exists() or pdf.stat().st_size < 10_000:
        sys.exit(f"PDF {pdf} wurde nicht erzeugt.")
    return pdf


def _vorlage(tmp: Path) -> Path:
    """Minimale pandoc-Vorlage, die nur den Titel ausgibt (für den Dateinamen und die Kopfzeile)."""
    v = tmp / "titel.tpl"
    v.write_text("$title$\n", encoding="utf-8")
    return v


def main():
    """Kommandozeile: alle oder die angegebenen Sprachen bauen."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("sprachen", nargs="*", help="Sprachcodes (Standard: alle)")
    ap.add_argument("--html", action="store_true", help="HTML-Zwischenstufe behalten")
    args = ap.parse_args()
    if not shutil.which("pandoc"):
        sys.exit("pandoc fehlt (sudo apt install pandoc).")
    chrome = finde_chrome()
    for teil in sprachen.ANLEITUNGEN:                     # Tabellen und Übersetzungen aktualisieren
        sprachen.anleitung_abgleichen(teil)
        for code in i18n.sprachen():
            if code != i18n.QUELLE:
                sprachen.anleitung_erzeugen(teil, code)
    v = version()
    for code in args.sprachen or list(i18n.sprachen()):
        for md in sorted((QUELLE / code).glob("*.md")):
            pdf = baue(md, code, chrome, args.html, v)
            print(f"{pdf.relative_to(WURZEL)}  ({pdf.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
