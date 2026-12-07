#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Baut die Projekt-Website (GitHub Pages) in allen Sprachen nach dist/website/.

    python3 tools/website.py            # danach dist/website/index.html im Browser öffnen

Startseite: website/index.html (Jinja2) mit Texten aus i18n/texte.csv (Bereich „website“).
Online-Anleitungen: docs/anleitung/<sprache>/*.md über pandoc. PDFs aus dist/anleitungen/
(tools/anleitungen_pdf.py) werden mitkopiert, wenn vorhanden.
Deutsch liegt im Wurzelverzeichnis, jede weitere Sprache in /<code>/.
"""
import shutil
import subprocess
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
sys.path.insert(0, str(WURZEL / "tools"))

from jinja2 import Environment, FileSystemLoader   # noqa: E402
from zeit import i18n                              # noqa: E402
import sprachen                                    # noqa: E402

QUELLE = WURZEL / "website"
DOKU = WURZEL / "docs" / "anleitung"
ZIEL = WURZEL / "dist" / "website"
PDFS = WURZEL / "dist" / "anleitungen"
REPO = "https://github.com/franzhefekranz/tapGrid"
BASIS_URL = "https://franzhefekranz.github.io/tapGrid/"
STANDARD = i18n.QUELLE
TEILE = {"bedienungsanleitung": "bedienung", "einrichtungsanleitung": "einrichtung"}


def _pdf(teil, sprache):
    """Dateiname des PDFs einer Anleitung in einer Sprache, wenn es gebaut wurde, sonst ``""``."""
    name = f"tapGrid_{i18n.t('anleitung.datei.' + teil, sprache)}_{sprache}.pdf"
    return name if (PDFS / name).exists() else ""


def startseiten(env, sp):
    """Startseite je Sprache aus der Jinja2-Vorlage rendern (Standardsprache im Wurzelordner, andere in Unterordnern).

    """
    vorlage = env.get_template("index.html")
    for code in sp:
        ordner = ZIEL if code == STANDARD else ZIEL / code
        ordner.mkdir(parents=True, exist_ok=True)
        bilder = code if (DOKU / "bilder" / code / "bild02.png").exists() else STANDARD
        html = vorlage.render(
            t=lambda k, **w: i18n.t(k, code, **w), sprache=code, sprachen=sp, standard=STANDARD,
            wurzel="" if code == STANDARD else "../", repo=REPO, basis_url=BASIS_URL, bilder=bilder,
            pdf_bedienung=_pdf("bedienung", code), pdf_einrichtung=_pdf("einrichtung", code),
            wiki_start="Home-en" if code == "en" else "Home")
        (ordner / "index.html").write_text(html, encoding="utf-8")


def anleitungen(sp):
    """Online-Anleitungen je Sprache mit pandoc als HTML erzeugen, mit Sprachumschalter und Verweis auf das PDF."""
    for code in sp:
        start = "../" if code == STANDARD else "./"
        for md in sorted((DOKU / code).glob("*.md")):
            teil = TEILE.get(md.stem, md.stem)
            wahl = " ".join(
                f"<b>{name}</b>" if c == code else f'<a href="../{c}/{md.stem}.html" hreflang="{c}">{name}</a>'
                for c, name in sp.items() if (DOKU / c / md.name).exists())
            ziel = ZIEL / code / f"{md.stem}.html"
            ziel.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run([
                "pandoc", str(md), "--from", "markdown+task_lists+link_attributes", "--to", "html5",
                "--standalone", "--template", str(QUELLE / "anleitung.html"), "--toc", "--toc-depth", "2",
                "--metadata", f"lang={i18n.t('sprache.code_html', code)}",
                "--metadata", f"startseite={start}", "--metadata", f"zurueck={i18n.t('site.zurueck', code)}",
                "--metadata", f"fuss={i18n.t('site.fuss', code)}", "--metadata", f"pdf={_pdf(teil, code)}",
                "--variable", f"sprachwahl={wahl}", "--output", str(ziel)], check=True, cwd=md.parent)
            print(" ", ziel.relative_to(WURZEL))


def main():
    """Übersetzungen aktualisieren, ``dist/website`` neu aufbauen (Startseiten, Anleitungen, Bilder, PDFs)."""
    sp = i18n.sprachen()
    for teil in sprachen.ANLEITUNGEN:                     # Übersetzungen der Anleitungen aktualisieren
        sprachen.anleitung_abgleichen(teil)
        for code in sp:
            if code != STANDARD:
                sprachen.anleitung_erzeugen(teil, code)
    if ZIEL.exists():
        shutil.rmtree(ZIEL)
    ZIEL.mkdir(parents=True)
    for datei in ("style.css", "tapgrid_mark.svg", "taxis_logo.svg"):
        shutil.copy(QUELLE / datei, ZIEL / datei)
    # Bilder: Ordner bilder/ liegt neben den Sprachordnern, die Anleitungen verweisen mit ../bilder/
    shutil.copytree(DOKU / "bilder", ZIEL / "bilder")
    if PDFS.exists():
        shutil.copytree(PDFS, ZIEL / "pdf", ignore=shutil.ignore_patterns("*.html"))
    env = Environment(loader=FileSystemLoader(QUELLE), autoescape=True)
    startseiten(env, sp)
    anleitungen(sp)
    (ZIEL / ".nojekyll").write_text("")
    print(f"Website: {(ZIEL / 'index.html').relative_to(WURZEL)}")


if __name__ == "__main__":
    main()
