#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Erzeugt das GitHub-Wiki (alle Sprachen) aus den Anleitungen nach dist/wiki/.

    python3 tools/wiki.py

Jedes Kapitel (## Überschrift) einer Anleitung wird eine Wiki-Seite, dazu Startseiten je Sprache,
_Sidebar.md und _Footer.md. Bilder verweisen auf die Dateien im Repository (raw.githubusercontent.com).
Veröffentlicht wird über den Workflow .github/workflows/wiki.yml.
"""
import re
import shutil
import sys
import unicodedata
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
sys.path.insert(0, str(WURZEL / "tools"))

from zeit import i18n   # noqa: E402
import sprachen          # noqa: E402

DOKU = WURZEL / "docs" / "anleitung"
ZIEL = WURZEL / "dist" / "wiki"
REPO = "https://github.com/franzhefekranz/tapGrid"
ROH = "https://raw.githubusercontent.com/franzhefekranz/tapGrid/main/docs/anleitung/"
SEITE = "https://franzhefekranz.github.io/tapGrid/"
TEILE = (("bedienungsanleitung", "bedienung"), ("einrichtungsanleitung", "einrichtung"))


def slug(text):
    """Seitenname für das Wiki: Umlaute/Akzente entfernen, alles außer Buchstaben und Ziffern zu ``-``."""
    text = unicodedata.normalize("NFKD", text.replace("ß", "ss")).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")


def start(code):
    """Name der Startseite einer Sprache (``Home`` für Deutsch, sonst ``Home-<code>``)."""
    return "Home" if code == i18n.QUELLE else f"Home-{code}"


def kapitel(md: str):
    """[(überschrift, inhalt)] je ## Kapitel; Kopfdaten (YAML) entfallen."""
    md = re.sub(r"\A---\n.*?\n---\n", "", md, flags=re.S)
    md = re.sub(r"<!--.*?-->\n?", "", md, flags=re.S)
    teile = re.split(r"^## ", md, flags=re.M)
    return [(t.split("\n", 1)[0].strip(), "## " + t.strip() + "\n") for t in teile[1:]]


def titel(md: str):
    """Titel aus dem YAML-Kopf einer Anleitung."""
    m = re.search(r'^title:\s*"(.*)"', md, flags=re.M)
    return m.group(1) if m else ""


def bilder(text):
    """Bildverweise für GitHub umschreiben: pandoc-Breitenangaben als ``<img width>``, relative Pfade auf
    raw.githubusercontent.com.

    """
    text = re.sub(r"(!\[[^\]]*\]\([^)]*\))\{width=(\d+%)\}",          # pandoc-Breite -> HTML für GitHub
                  lambda m: re.sub(r"!\[([^\]]*)\]\(([^)]*)\)", r'<img src="\2" alt="\1" width="' + m.group(2) + '">',
                                   m.group(1)), text)
    return re.sub(r"(\]\(|src=\")\.\./bilder/", r"\1" + ROH + "bilder/", text)


def main():
    """Übersetzungen aktualisieren und alle Wiki-Seiten nach ``dist/wiki`` schreiben."""
    for teil in sprachen.ANLEITUNGEN:                     # Übersetzungen aktualisieren
        sprachen.anleitung_abgleichen(teil)
        for code in i18n.sprachen():
            if code != i18n.QUELLE:
                sprachen.anleitung_erzeugen(teil, code)
    if ZIEL.exists():
        shutil.rmtree(ZIEL)
    ZIEL.mkdir(parents=True)
    sp = i18n.sprachen()
    seitenleiste = []
    for code, name in sp.items():
        t = lambda k, **w: i18n.t(k, code, **w)   # noqa: E731
        startseite = [f"# tapGrid – {t('site.hero_titel')}", "",
                      f"![tapGrid]({ROH}bilder/tapgrid_logo.png)", "", t("site.hero_text"), "",
                      f"**{t('site.btn_github')}:** {REPO} · **Website:** {SEITE}"
                      + ("" if code == i18n.QUELLE else f"{code}/"), ""]
        seitenleiste.append(f"### [{name}]({start(code)})")
        for datei, teil in TEILE:
            pfad = DOKU / code / f"{datei}.md"
            if not pfad.exists():
                continue
            md = pfad.read_text(encoding="utf-8")
            haupt = slug(t("anleitung.datei." + teil))
            startseite += [f"## {titel(md)}", ""]
            seitenleiste.append(f"**{t('site.doku_' + teil)}**")
            for ueberschrift, inhalt in kapitel(md):
                seite = f"{haupt}-{slug(ueberschrift)}"
                (ZIEL / f"{seite}.md").write_text(bilder(inhalt), encoding="utf-8")
                startseite.append(f"- [{ueberschrift}]({seite})")
                seitenleiste.append(f"- [{ueberschrift}]({seite})")
            pdf = f"tapGrid_{t('anleitung.datei.' + teil)}_{code}.pdf"
            online = f"{SEITE}{code}/{datei}.html"
            startseite += ["", f"[{t('site.online')}]({online}) · [{t('site.pdf')}]({SEITE}pdf/{pdf})", ""]
            seitenleiste.append("")
        andere = " · ".join(f"[{n}]({start(c)})" for c, n in sp.items() if c != code)
        startseite += ["---", andere, ""]
        (ZIEL / f"{start(code)}.md").write_text("\n".join(startseite), encoding="utf-8")
    (ZIEL / "_Sidebar.md").write_text("\n".join(seitenleiste) + "\n", encoding="utf-8")
    (ZIEL / "_Footer.md").write_text(
        " · ".join(f"[{n}]({start(c)})" for c, n in sp.items())
        + f" · [GitHub]({REPO}) · [Website]({SEITE}) · GPL-3.0 · © Taxis Instruments\n", encoding="utf-8")
    print(f"{len(list(ZIEL.glob('*.md')))} Wiki-Seiten in {ZIEL.relative_to(WURZEL)}")


if __name__ == "__main__":
    main()
