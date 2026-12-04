# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Export der Auswertungen als CSV, Excel (XLSX) und PDF."""
import csv
import io
import os
from pathlib import Path
from datetime import datetime

from zeit import calc, i18n
from zeit.i18n import t

# interne Spaltennamen -> Überschrift aus i18n/texte.csv
SPALTEN = ("persnr", "name", "datum", "tag", "buchungen", "brutto", "pause", "abzug",
           "netto", "soll", "gutschrift", "differenz", "abwesenheit", "feiertag", "hinweise")
ZEITSPALTEN = ("brutto", "pause", "abzug", "netto", "soll", "gutschrift", "differenz")


def kopf(spalten=SPALTEN):
    return [t("export.spalte." + k) for k in spalten]


def _buchungen_text(tag):
    return " ".join(t("export.kurz." + b["typ"]) + " " + b["ts"][11:16] + ("?" if not b["validiert"] else "")
                    for b in tag["buchungen"])


def _ortszeiten(tag):
    """Mobile Buchungen in anderer Zeitzone: „Ortszeit Shanghai (UTC+8)“."""
    from zeit import mobil
    orte = []
    for b in tag["buchungen"]:
        if "tz" in b.keys() and b["utc_offset"] is not None and b["utc_offset"] != _lokal_offset(b):
            o = mobil.ortszeit_text(b)
            if o and o not in orte:
                orte.append(o)
    return [t("export.ortszeit", ort=o) for o in orte]


def _lokal_offset(b):
    try:
        ts = datetime.fromisoformat(b["ts_utc"]).astimezone()
        return int(ts.utcoffset().total_seconds() // 60)
    except (TypeError, ValueError):
        return b["utc_offset"]


def zeilen(aw):
    u = aw["user"]
    name = f"{u['nachname']}, {u['vorname']}"
    for tg in aw["tage"]:
        yield {
            "persnr": u["personalnr"] or "", "name": name,
            "datum": i18n.datum(tg["datum"]), "tag": tg["wt"],
            "buchungen": _buchungen_text(tg),
            "brutto": tg["brutto"], "pause": tg["pause"], "abzug": tg["abzug"],
            "netto": tg["netto"], "soll": tg["soll"], "gutschrift": tg["gutschrift"],
            "differenz": tg["diff"], "abwesenheit": tg["abwesenheit"], "feiertag": tg["feiertag"],
            "hinweise": "; ".join(tg["fehler"] + ([t("dash.laeuft")] if tg["laufend"] else [])
                                  + ([t("export.n_nicht_validiert", n=tg["unvalidiert"])] if tg["unvalidiert"] else [])
                                  + _ortszeiten(tg)),
        }


def als_csv(auswertungen) -> bytes:
    buf = io.StringIO()
    # In texte.csv als Wort, damit die Datei ohne Anführungszeichen auskommt (GitHub-Vorschau, Excel)
    trenner = {"semikolon": ";", "komma": ",", "tab": "\t"}.get(t("format.csv_trenner").strip().lower(),
                                                                 t("format.csv_trenner") or ";")
    w = csv.writer(buf, delimiter=trenner, lineterminator="\r\n")
    w.writerow(kopf() + [t("export.spalte.netto_dez")])
    for aw in auswertungen:
        for z in zeilen(aw):
            w.writerow([calc.fmt_min(z[k]) if k in ZEITSPALTEN and z[k] is not None else z[k] for k in SPALTEN]
                       + [calc.fmt_dez(z["netto"])])
        s = aw["summe"]
        u = aw["user"]
        w.writerow([u["personalnr"] or "", f"{u['nachname']}, {u['vorname']}", t("spalte.summe"), "", "",
                    calc.fmt_min(s["brutto"]), calc.fmt_min(s["pause"]), calc.fmt_min(s["abzug"]),
                    calc.fmt_min(s["netto"]), calc.fmt_min(s["soll"]), calc.fmt_min(s["gutschrift"]),
                    calc.fmt_min(s["diff"], True), "", "", "", calc.fmt_dez(s["netto"])])
    return buf.getvalue().encode("utf-8-sig")   # BOM -> Excel erkennt Umlaute


def als_xlsx(auswertungen, firma="") -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    wb.remove(wb.active)
    fett = Font(bold=True)
    kopf_fill = PatternFill("solid", fgColor="DDE6F0")
    for aw in auswertungen:
        u = aw["user"]
        titel = f"{u['nachname']} {u['vorname']}"[:31].replace("/", "-")
        ws = wb.create_sheet(titel)
        ws.append([firma])
        ws.append([t("export.nachweis_name", name=f"{u['vorname']} {u['nachname']}", nr=u['personalnr'] or '-')])
        ws.append([t("export.zeitraum_dezimal", von=i18n.datum(aw['von']), bis=i18n.datum(aw['bis']))])
        ws["A1"].font = ws["A2"].font = Font(bold=True, size=12)
        ws.append([])
        spalten = SPALTEN[2:]
        ws.append(kopf(spalten))
        for c in ws[5]:
            c.font, c.fill = fett, kopf_fill
        for z in zeilen(aw):
            ws.append([round(z[k] / 60, 2) if k in ZEITSPALTEN and z[k] is not None else z[k] for k in spalten])
        s = aw["summe"]
        ws.append([t("spalte.summe"), "", ""] + [round(s[k] / 60, 2) for k in
                                         ("brutto", "pause", "abzug", "netto", "soll", "gutschrift", "diff")])
        for c in ws[ws.max_row]:
            c.font = fett
        for row in ws.iter_rows(min_row=6, min_col=4, max_col=10):
            for c in row:
                c.number_format = "0.00"
        for i, breite in enumerate([11, 5, 34, 8, 8, 8, 8, 8, 9, 9, 16, 20, 30], start=1):
            ws.column_dimensions[get_column_letter(i)].width = breite
        ws.freeze_panes = "A6"
        for row in ws.iter_rows(min_row=6, max_col=3):
            for c in row:
                c.alignment = Alignment(vertical="top")
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _schriften():
    """DejaVu Sans (auch Griechisch/Kyrillisch), falls installiert, sonst Helvetica (nur westeuropäisch)."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    win = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    paare = [(Path(o) / "DejaVuSans.ttf", Path(o) / "DejaVuSans-Bold.ttf")
             for o in ("/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/usr/share/fonts/TTF")]
    paare.append((win / "arial.ttf", win / "arialbd.ttf"))              # Windows
    for normal, fett in paare:
        if normal.exists() and fett.exists():
            try:
                pdfmetrics.registerFont(TTFont("DejaVuSans", str(normal)))
                pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", str(fett)))
                return "DejaVuSans", "DejaVuSans-Bold"
            except Exception:
                break
    return "Helvetica", "Helvetica-Bold"


def als_pdf(auswertungen, firma="", saldi=None) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Image as RLImage
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=12 * mm, bottomMargin=12 * mm, title=t("export.nachweis"))
    st = getSampleStyleSheet()
    normal, fett = _schriften()
    for stil in st.byName.values():
        if not hasattr(stil, "fontName"):
            continue
        stil.fontName = fett if "Bold" in stil.fontName or stil.name.startswith(("Title", "Heading")) else normal
    teile = []
    for i, aw in enumerate(auswertungen):
        u = aw["user"]
        if i:
            teile.append(PageBreak())
        kopf = Paragraph(f"<b>{firma}</b> – {t('export.nachweis')}", st["Title"])
        logo = Path(__file__).resolve().parent / "static" / "taxis_logo.png"
        if logo.exists():
            # Herstellerlogo rechts oben, Seitentitel links
            kopf = Table([[kopf, RLImage(str(logo), width=30 * mm, height=10 * mm)]], colWidths=[220 * mm, 33 * mm],
                         style=[("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (1, 0), (1, 0), "RIGHT")])
        teile.append(kopf)
        teile.append(Paragraph(
            f"{u['vorname']} {u['nachname']} &nbsp; ({t('ma.persnr_kurz')} {u['personalnr'] or '-'}) &nbsp;·&nbsp; "
            f"{i18n.datum(aw['von'])} – {i18n.datum(aw['bis'])}", st["Normal"]))
        teile.append(Spacer(1, 4 * mm))
        daten = [[t("spalte." + k) for k in ("datum", "tag", "buchungen", "brutto", "pause", "abzug", "netto", "soll",
                                              "diff", "bemerkung")]]
        for tg in aw["tage"]:
            bem = ", ".join(x for x in [tg["feiertag"], tg["abwesenheit"]] + tg["fehler"]
                            + ([t("erf.nicht_validiert")] if tg["unvalidiert"] else []) + _ortszeiten(tg) if x)
            daten.append([i18n.datum(tg["datum"], "datum_kurz"), tg["wt"], _buchungen_text(tg)[:60],
                          calc.fmt_min(tg["brutto"]) if tg["brutto"] else "", calc.fmt_min(tg["pause"]) if tg["pause"] else "",
                          calc.fmt_min(tg["abzug"]) if tg["abzug"] else "", calc.fmt_min(tg["netto"]) if tg["netto"] else "",
                          calc.fmt_min(tg["soll"]) if tg["soll"] else "",
                          calc.fmt_min(tg["diff"], True) if tg["diff"] else "", bem[:45]])
        s = aw["summe"]
        daten.append([t("spalte.summe"), "", "", calc.fmt_min(s["brutto"]), calc.fmt_min(s["pause"]), calc.fmt_min(s["abzug"]),
                      calc.fmt_min(s["netto"]), calc.fmt_min(s["soll"]), calc.fmt_min(s["diff"], True), ""])
        tab = Table(daten, repeatRows=1, colWidths=[16*mm, 9*mm, 78*mm, 17*mm, 15*mm, 15*mm, 17*mm, 17*mm, 17*mm, 70*mm])
        stil = [("FONT", (0, 0), (-1, -1), normal, 7.5),
                ("FONT", (0, 0), (-1, 0), fett, 8),
                ("FONT", (0, -1), (-1, -1), fett, 8),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE6F0")),
                ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.black),
                ("LINEABOVE", (0, -1), (-1, -1), 0.6, colors.black),
                ("ALIGN", (3, 0), (8, -1), "RIGHT"),
                ("TOPPADDING", (0, 0), (-1, -1), 0.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 0.6)]
        for r, tg in enumerate(aw["tage"], start=1):
            if tg["datum"].weekday() >= 5 or tg["feiertag"]:
                stil.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#F2F2F2")))
            if tg["fehler"]:
                stil.append(("TEXTCOLOR", (9, r), (9, r), colors.HexColor("#B42318")))
        tab.setStyle(TableStyle(stil))
        teile.append(tab)
        teile.append(Spacer(1, 4 * mm))
        zus = t("export.urlaub_krank", urlaub=f"{s['urlaub']:g}", krank=f"{s['krank']:g}")
        if saldi and u["id"] in saldi:
            zus += " &nbsp;·&nbsp; " + t("export.saldo_zum", datum=i18n.datum(aw['bis'])) + \
                f": <b>{calc.fmt_min(saldi[u['id']], True)} h</b>"
        teile.append(Paragraph(zus, st["Normal"]))
        teile.append(Spacer(1, 8 * mm))
        teile.append(Table([["_" * 40, "", "_" * 40], [t("export.unterschrift_ma"), "", t("export.unterschrift_vg")]],
                           colWidths=[90 * mm, 40 * mm, 90 * mm],
                           style=[("FONT", (0, 0), (-1, -1), normal, 8)]))
        teile.append(Paragraph(f"<font size=6 color='#888888'>{t('export.erstellt', zeit=i18n.datum(datetime.now(), 'datum_zeit'))}</font>",
                               st["Normal"]))
    doc.build(teile)
    return out.getvalue()
