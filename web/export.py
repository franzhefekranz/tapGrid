# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Export der Auswertungen als CSV, Excel (XLSX) und PDF."""
import csv
import io
from pathlib import Path
from datetime import datetime

from zeit import calc

KOPF = ["Personalnr", "Name", "Datum", "Tag", "Buchungen", "Brutto", "Pausen", "Pausenabzug",
        "Netto", "Soll", "Gutschrift", "Differenz", "Abwesenheit", "Feiertag", "Hinweise"]


def _buchungen_text(t):
    return " ".join(("K " if b["typ"] == "in" else "G ") + b["ts"][11:16] + ("?" if not b["validiert"] else "")
                    for b in t["buchungen"])


def zeilen(aw):
    u = aw["user"]
    name = f"{u['nachname']}, {u['vorname']}"
    for t in aw["tage"]:
        yield {
            "Personalnr": u["personalnr"] or "", "Name": name,
            "Datum": t["datum"].strftime("%d.%m.%Y"), "Tag": t["wt"],
            "Buchungen": _buchungen_text(t),
            "Brutto": t["brutto"], "Pausen": t["pause"], "Pausenabzug": t["abzug"],
            "Netto": t["netto"], "Soll": t["soll"], "Gutschrift": t["gutschrift"],
            "Differenz": t["diff"], "Abwesenheit": t["abwesenheit"], "Feiertag": t["feiertag"],
            "Hinweise": "; ".join(t["fehler"] + (["läuft"] if t["laufend"] else [])
                                  + ([f"{t['unvalidiert']} Buchung(en) nicht validiert"] if t["unvalidiert"] else [])),
        }


ZEITSPALTEN = ("Brutto", "Pausen", "Pausenabzug", "Netto", "Soll", "Gutschrift", "Differenz")


def als_csv(auswertungen) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(KOPF + ["Netto (dezimal)"])
    for aw in auswertungen:
        for z in zeilen(aw):
            w.writerow([calc.fmt_min(z[k]) if k in ZEITSPALTEN and z[k] is not None else z[k] for k in KOPF]
                       + [calc.fmt_dez(z["Netto"])])
        s = aw["summe"]
        u = aw["user"]
        w.writerow([u["personalnr"] or "", f"{u['nachname']}, {u['vorname']}", "Summe", "", "",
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
        ws.append([f"Arbeitszeitnachweis {u['vorname']} {u['nachname']} (Pers.-Nr. {u['personalnr'] or '-'})"])
        ws.append([f"Zeitraum {aw['von']:%d.%m.%Y} – {aw['bis']:%d.%m.%Y}   (Zeiten in Stunden, dezimal)"])
        ws["A1"].font = ws["A2"].font = Font(bold=True, size=12)
        ws.append([])
        spalten = KOPF[2:]
        ws.append(spalten)
        for c in ws[5]:
            c.font, c.fill = fett, kopf_fill
        for z in zeilen(aw):
            ws.append([round(z[k] / 60, 2) if k in ZEITSPALTEN and z[k] is not None else z[k] for k in spalten])
        s = aw["summe"]
        ws.append(["Summe", "", ""] + [round(s[k] / 60, 2) for k in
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


def als_pdf(auswertungen, firma="", saldi=None) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Image as RLImage
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=12 * mm, bottomMargin=12 * mm, title="Arbeitszeitnachweis")
    st = getSampleStyleSheet()
    teile = []
    for i, aw in enumerate(auswertungen):
        u = aw["user"]
        if i:
            teile.append(PageBreak())
        kopf = Paragraph(f"<b>{firma}</b> – Arbeitszeitnachweis", st["Title"])
        logo = Path(__file__).resolve().parent / "static" / "taxis_logo.png"
        if logo.exists():
            # Herstellerlogo rechts oben, Seitentitel links
            kopf = Table([[kopf, RLImage(str(logo), width=30 * mm, height=10 * mm)]], colWidths=[220 * mm, 33 * mm],
                         style=[("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (1, 0), (1, 0), "RIGHT")])
        teile.append(kopf)
        teile.append(Paragraph(
            f"{u['vorname']} {u['nachname']} &nbsp; (Pers.-Nr. {u['personalnr'] or '-'}) &nbsp;·&nbsp; "
            f"{aw['von']:%d.%m.%Y} – {aw['bis']:%d.%m.%Y}", st["Normal"]))
        teile.append(Spacer(1, 4 * mm))
        daten = [["Datum", "Tag", "Buchungen", "Brutto", "Pause", "Abzug", "Netto", "Soll", "Diff.", "Bemerkung"]]
        for t in aw["tage"]:
            bem = ", ".join(x for x in [t["feiertag"], t["abwesenheit"]] + t["fehler"]
                            + (["nicht validiert"] if t["unvalidiert"] else []) if x)
            daten.append([t["datum"].strftime("%d.%m."), t["wt"], _buchungen_text(t)[:60],
                          calc.fmt_min(t["brutto"]) if t["brutto"] else "", calc.fmt_min(t["pause"]) if t["pause"] else "",
                          calc.fmt_min(t["abzug"]) if t["abzug"] else "", calc.fmt_min(t["netto"]) if t["netto"] else "",
                          calc.fmt_min(t["soll"]) if t["soll"] else "",
                          calc.fmt_min(t["diff"], True) if t["diff"] else "", bem[:45]])
        s = aw["summe"]
        daten.append(["Summe", "", "", calc.fmt_min(s["brutto"]), calc.fmt_min(s["pause"]), calc.fmt_min(s["abzug"]),
                      calc.fmt_min(s["netto"]), calc.fmt_min(s["soll"]), calc.fmt_min(s["diff"], True), ""])
        tab = Table(daten, repeatRows=1, colWidths=[16*mm, 9*mm, 78*mm, 17*mm, 15*mm, 15*mm, 17*mm, 17*mm, 17*mm, 70*mm])
        stil = [("FONT", (0, 0), (-1, -1), "Helvetica", 7.5),
                ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8),
                ("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 8),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE6F0")),
                ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.black),
                ("LINEABOVE", (0, -1), (-1, -1), 0.6, colors.black),
                ("ALIGN", (3, 0), (8, -1), "RIGHT"),
                ("TOPPADDING", (0, 0), (-1, -1), 0.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 0.6)]
        for r, t in enumerate(aw["tage"], start=1):
            if t["datum"].weekday() >= 5 or t["feiertag"]:
                stil.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#F2F2F2")))
            if t["fehler"]:
                stil.append(("TEXTCOLOR", (9, r), (9, r), colors.HexColor("#B42318")))
        tab.setStyle(TableStyle(stil))
        teile.append(tab)
        teile.append(Spacer(1, 4 * mm))
        zus = f"Urlaubstage: {s['urlaub']:g} &nbsp;·&nbsp; Krankheitstage: {s['krank']:g}"
        if saldi and u["id"] in saldi:
            zus += f" &nbsp;·&nbsp; Gleitzeitsaldo zum {aw['bis']:%d.%m.%Y}: <b>{calc.fmt_min(saldi[u['id']], True)} h</b>"
        teile.append(Paragraph(zus, st["Normal"]))
        teile.append(Spacer(1, 8 * mm))
        teile.append(Table([["_" * 40, "", "_" * 40], ["Datum, Unterschrift Mitarbeiter/in", "",
                                                      "Datum, Unterschrift Vorgesetzte/r"]],
                           colWidths=[90 * mm, 40 * mm, 90 * mm],
                           style=[("FONT", (0, 0), (-1, -1), "Helvetica", 8)]))
        teile.append(Paragraph(f"<font size=6 color='#888888'>Erstellt {datetime.now():%d.%m.%Y %H:%M} mit tapGrid</font>",
                               st["Normal"]))
    doc.build(teile)
    return out.getvalue()
