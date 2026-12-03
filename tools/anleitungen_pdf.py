#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Baut die Anleitungen aus docs/anleitung/*.md als PDF.

Ablauf je Anleitung: pandoc (Markdown → eigenständiges HTML mit Druck-CSS,
Inhaltsverzeichnis und eingebetteten Bildern) → Chrome/Chromium headless
(--print-to-pdf) → dist/anleitungen/<name>.pdf

Aufruf:
    python3 tools/anleitungen_pdf.py              # alle Anleitungen
    python3 tools/anleitungen_pdf.py --html       # zusätzlich die HTML-Dateien behalten
    python3 tools/anleitungen_pdf.py docs/anleitung/bedienungsanleitung.md

Voraussetzungen: pandoc ≥ 2.19 und Google Chrome oder Chromium.
Der Browser lässt sich mit der Umgebungsvariable CHROME festlegen.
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
QUELLE = WURZEL / "docs" / "anleitung"
ZIEL = WURZEL / "dist" / "anleitungen"
CSS = QUELLE / "druck.css"
VORLAGE = QUELLE / "vorlage.html"

DATEINAMEN = {
    "bedienungsanleitung": "tapGrid_Bedienungsanleitung",
    "einrichtungsanleitung": "tapGrid_Einrichtungsanleitung",
}


def finde_chrome() -> str:
    kandidaten = [os.environ.get("CHROME"), "google-chrome", "google-chrome-stable",
                  "chromium", "chromium-browser", "chrome"]
    for k in kandidaten:
        if k and shutil.which(k):
            return shutil.which(k)
    sys.exit("Kein Chrome/Chromium gefunden (Umgebungsvariable CHROME setzen).")


def version() -> str:
    """Versionsangabe für die Titelseite: Git-Tag bzw. Commit, sonst Datum."""
    ref = os.environ.get("GITHUB_REF_NAME", "")
    if os.environ.get("GITHUB_REF_TYPE") == "tag" and ref:
        return ref
    try:
        return subprocess.run(["git", "describe", "--tags", "--always", "--dirty"],
                              cwd=WURZEL, capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def baue(md: Path, chrome: str, html_behalten: bool, stand: str) -> Path:
    name = DATEINAMEN.get(md.stem, "tapGrid_" + md.stem)
    ZIEL.mkdir(parents=True, exist_ok=True)
    pdf = ZIEL / f"{name}.pdf"

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # Titel für die Fußzeile (Chrome kennt string-set nicht)
        titel = subprocess.run(
            ["pandoc", str(md), "--to", "plain", "--template", str(_vorlage(tmp))],
            capture_output=True, text=True, check=True).stdout.strip()
        titel = titel.replace("tapGrid – ", "").replace('"', "'")
        kopf = tmp / "kopf.html"
        kopf.write_text(
            "<style>@page { @bottom-left { content: \"tapGrid · %s\"; "
            "font: 8pt 'DejaVu Sans', Arial, sans-serif; color: #7a8694; } }"
            " @page :first { @bottom-left { content: none; } }</style>\n" % titel,
            encoding="utf-8")
        html = tmp / f"{name}.html"
        subprocess.run([
            "pandoc", str(md),
            "--from", "markdown+task_lists+link_attributes",
            "--to", "html5", "--standalone", "--embed-resources",
            "--resource-path", str(QUELLE),
            "--template", str(VORLAGE), "--css", str(CSS), "--include-in-header", str(kopf),
            "--toc", "--toc-depth", "3",
            "--metadata", "lang=de-DE",
            "--metadata", f"date={stand}",
            "--metadata", f"pagetitle={name}",
            "--output", str(html),
        ], check=True, cwd=QUELLE)

        subprocess.run([
            chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
            "--no-pdf-header-footer", "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=10000",
            f"--print-to-pdf={pdf}", html.as_uri(),
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        if html_behalten:
            shutil.copy(html, ZIEL / html.name)
    if not pdf.exists() or pdf.stat().st_size < 10_000:
        sys.exit(f"PDF {pdf} wurde nicht erzeugt.")
    return pdf


def _vorlage(tmp: Path) -> Path:
    v = tmp / "titel.tpl"
    v.write_text("$title$\n", encoding="utf-8")
    return v


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dateien", nargs="*", type=Path, help="Markdown-Dateien (Standard: alle)")
    ap.add_argument("--html", action="store_true", help="HTML-Zwischenstufe behalten")
    args = ap.parse_args()

    if not shutil.which("pandoc"):
        sys.exit("pandoc fehlt (sudo apt install pandoc).")
    chrome = finde_chrome()
    dateien = [d.resolve() for d in args.dateien] or sorted(QUELLE.glob("*.md"))
    v = version()
    stand = "Stand " + datetime.date.today().strftime("%d.%m.%Y") + (f" · {v}" if v else "")

    for md in dateien:
        pdf = baue(md, chrome, args.html, stand)
        print(f"{pdf.relative_to(WURZEL)}  ({pdf.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
