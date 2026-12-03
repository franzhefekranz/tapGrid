# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Zeitberechnung: Tagesauswertung, Pausenabzug (ArbZG), Feiertage, Sollzeit, Saldo, Urlaub."""
from datetime import date, datetime, timedelta

from . import db

WOCHENTAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
          "September", "Oktober", "November", "Dezember"]

BUNDESLAENDER = {
    "BW": "Baden-Württemberg", "BY": "Bayern", "BE": "Berlin", "BB": "Brandenburg",
    "HB": "Bremen", "HH": "Hamburg", "HE": "Hessen", "MV": "Mecklenburg-Vorpommern",
    "NI": "Niedersachsen", "NW": "Nordrhein-Westfalen", "RP": "Rheinland-Pfalz",
    "SL": "Saarland", "SN": "Sachsen", "ST": "Sachsen-Anhalt", "SH": "Schleswig-Holstein",
    "TH": "Thüringen",
}


# --------------------------------------------------------------------------- Formatierung
def fmt_min(minuten, vorzeichen=False) -> str:
    if minuten is None:
        return ""
    m = int(round(minuten))
    s = "-" if m < 0 else ("+" if vorzeichen and m > 0 else "")
    m = abs(m)
    return f"{s}{m // 60}:{m % 60:02d}"


def fmt_dez(minuten) -> str:
    return f"{(minuten or 0) / 60:.2f}".replace(".", ",")


# --------------------------------------------------------------------------- Feiertage
def ostersonntag(jahr: int) -> date:
    a = jahr % 19
    b, c = divmod(jahr, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    monat = (h + l - 7 * m + 114) // 31
    tag = ((h + l - 7 * m + 114) % 31) + 1
    return date(jahr, monat, tag)


def gesetzliche_feiertage(jahr: int, land: str = "") -> dict:
    """Bundesweite und landesweite Feiertage. Regionale Feiertage (z. B. Mariä Himmelfahrt
    in katholischen Gemeinden Bayerns) bitte in der Weboberfläche manuell ergänzen."""
    o = ostersonntag(jahr)
    f = {
        date(jahr, 1, 1): "Neujahr",
        o - timedelta(days=2): "Karfreitag",
        o + timedelta(days=1): "Ostermontag",
        date(jahr, 5, 1): "Tag der Arbeit",
        o + timedelta(days=39): "Christi Himmelfahrt",
        o + timedelta(days=50): "Pfingstmontag",
        date(jahr, 10, 3): "Tag der Deutschen Einheit",
        date(jahr, 12, 25): "1. Weihnachtstag",
        date(jahr, 12, 26): "2. Weihnachtstag",
    }
    land = (land or "").upper()
    if land in ("BW", "BY", "ST"):
        f[date(jahr, 1, 6)] = "Heilige Drei Könige"
    if land == "BE" or (land == "MV" and jahr >= 2023):
        f[date(jahr, 3, 8)] = "Internationaler Frauentag"
    if land in ("BW", "BY", "HE", "NW", "RP", "SL"):
        f[o + timedelta(days=60)] = "Fronleichnam"
    if land == "SL":
        f[date(jahr, 8, 15)] = "Mariä Himmelfahrt"
    if land == "TH" and jahr >= 2019:
        f[date(jahr, 9, 20)] = "Weltkindertag"
    if land in ("BB", "MV", "SN", "ST", "TH") or (land in ("HB", "HH", "NI", "SH") and jahr >= 2018):
        f[date(jahr, 10, 31)] = "Reformationstag"
    if land in ("BW", "BY", "NW", "RP", "SL"):
        f[date(jahr, 11, 1)] = "Allerheiligen"
    if land == "SN":
        d = date(jahr, 11, 22)
        while d.weekday() != 2:
            d -= timedelta(days=1)
        f[d] = "Buß- und Bettag"
    return f


def feiertage(con, von: date, bis: date) -> dict:
    """{datum: (name, halbtag)} inkl. manueller Einträge aus der Datenbank."""
    land = db.get_setting(con, "bundesland", "")
    res = {}
    for j in range(von.year, bis.year + 1):
        for d, n in gesetzliche_feiertage(j, land).items():
            if von <= d <= bis:
                res[d] = (n, 0)
    for r in con.execute("SELECT * FROM holidays WHERE datum BETWEEN ? AND ?", (von.isoformat(), bis.isoformat())):
        res[date.fromisoformat(r["datum"])] = (r["name"], r["halbtag"])
    return res


# --------------------------------------------------------------------------- Pausen
def gesetzliche_pause(brutto_min: float) -> int:
    """§ 4 ArbZG: > 6 h -> 30 min, > 9 h -> 45 min."""
    if brutto_min > 9 * 60:
        return 45
    if brutto_min > 6 * 60:
        return 30
    return 0


def tages_soll(user, d: date) -> float:
    tage = [int(x) for x in str(user["arbeitstage"]).split(",") if x.strip()]
    if not tage or d.isoweekday() not in tage:
        return 0.0
    if d < date.fromisoformat(user["eintritt"]):
        return 0.0
    return user["soll_woche_min"] / len(tage)


# --------------------------------------------------------------------------- Auswertung
def auswertung(con, user, von: date, bis: date, jetzt: datetime | None = None) -> dict:
    """Tagesweise Auswertung für einen Zeitraum.

    Ein Arbeitsblock (Kommen -> Gehen) zählt zum Tag des 'Kommen' (Nachtschicht-fähig).
    """
    jetzt = jetzt or datetime.now()
    heute = jetzt.date()
    max_offen = timedelta(hours=db.get_int(con, "offen_max_stunden", 16))
    pausenabzug = db.get_setting(con, "pausenabzug", "1") == "1"

    rows = con.execute(
        "SELECT * FROM bookings WHERE user_id=? AND geloescht=0 AND ts>=? AND ts<? ORDER BY ts, id",
        (user["id"], (von - timedelta(days=1)).isoformat(), (bis + timedelta(days=2)).isoformat())).fetchall()

    tage = {}
    d = von
    while d <= bis:
        tage[d] = {"datum": d, "wt": WOCHENTAGE[d.weekday()], "bloecke": [], "buchungen": [],
                   "fehler": [], "brutto": 0.0, "pause": 0.0, "abzug": 0, "netto": 0.0,
                   "soll": 0.0, "gutschrift": 0.0, "diff": None, "feiertag": "", "abwesenheit": "",
                   "abw_art": "", "laufend": False, "zukunft": d > heute, "unvalidiert": 0}
        d += timedelta(days=1)

    offen = None
    for r in rows:
        ts = datetime.fromisoformat(r["ts"])
        if ts.date() in tage:
            tage[ts.date()]["buchungen"].append(r)
            if not r["validiert"]:
                tage[ts.date()]["unvalidiert"] += 1
        if r["typ"] == "in":
            if offen is not None and offen.date() in tage:
                tage[offen.date()]["fehler"].append(f"Gehen fehlt nach {offen:%H:%M}")
            offen = ts
        else:
            if offen is None:
                if ts.date() in tage:
                    tage[ts.date()]["fehler"].append(f"Kommen fehlt vor {ts:%H:%M}")
            else:
                if offen.date() in tage:
                    tage[offen.date()]["bloecke"].append((offen, ts, False))
                offen = None
    if offen is not None and offen.date() in tage:
        if jetzt - offen < max_offen:
            tage[offen.date()]["bloecke"].append((offen, jetzt, True))
            tage[offen.date()]["laufend"] = True
        else:
            tage[offen.date()]["fehler"].append(f"Gehen fehlt nach {offen:%H:%M}")

    ft = feiertage(con, von, bis)
    abw = {date.fromisoformat(a["datum"]): a for a in con.execute(
        "SELECT * FROM absences WHERE user_id=? AND datum BETWEEN ? AND ?",
        (user["id"], von.isoformat(), bis.isoformat()))}

    summe = {"brutto": 0.0, "pause": 0.0, "abzug": 0, "netto": 0.0, "soll": 0.0, "soll_bis_heute": 0.0,
             "gutschrift": 0.0, "diff": 0.0, "fehler": 0, "arbeitstage": 0, "urlaub": 0.0, "krank": 0.0,
             "unvalidiert": 0}
    for d, t in tage.items():
        for a, b, _ in t["bloecke"]:
            t["brutto"] += (b - a).total_seconds() / 60
        for (a1, b1, _), (a2, b2, _) in zip(t["bloecke"], t["bloecke"][1:]):
            t["pause"] += max(0.0, (a2 - b1).total_seconds() / 60)
        if pausenabzug:
            t["abzug"] = max(0, gesetzliche_pause(t["brutto"]) - int(t["pause"]))
            t["abzug"] = min(t["abzug"], int(t["brutto"]))
        t["netto"] = t["brutto"] - t["abzug"]

        soll = tages_soll(user, d)
        if d in ft:
            t["feiertag"] = ft[d][0]
            soll = soll / 2 if ft[d][1] else 0.0
        t["soll"] = soll
        if d in abw:
            a = abw[d]
            t["abw_art"] = a["art"]
            t["abwesenheit"] = db.ABWESENHEITEN.get(a["art"], a["art"]) + (" (½)" if a["halbtag"] else "")
            if a["art"] in db.GUTSCHRIFT:
                t["gutschrift"] = soll / 2 if a["halbtag"] else soll
            if soll > 0 and a["art"] in ("urlaub", "krank"):
                summe[a["art"]] += 0.5 if a["halbtag"] else 1
        if not t["zukunft"]:
            t["diff"] = t["netto"] + t["gutschrift"] - t["soll"]
            summe["diff"] += t["diff"]
            summe["soll_bis_heute"] += t["soll"]
        for k in ("brutto", "pause", "abzug", "netto", "soll", "gutschrift"):
            summe[k] += t[k]
        summe["fehler"] += len(t["fehler"])
        summe["unvalidiert"] += t["unvalidiert"]
        if t["bloecke"]:
            summe["arbeitstage"] += 1

    return {"tage": list(tage.values()), "summe": summe, "von": von, "bis": bis, "user": user}


def monat_bereich(jahr: int, monat: int):
    von = date(jahr, monat, 1)
    bis = (date(jahr + (monat == 12), monat % 12 + 1, 1) - timedelta(days=1))
    return von, bis


def saldo(con, user, bis: date | None = None, jetzt=None) -> float:
    """Gleitzeitsaldo in Minuten: Übertrag + Summe aller Differenzen seit Eintritt bis 'bis'."""
    jetzt = jetzt or datetime.now()
    bis = min(bis or jetzt.date(), jetzt.date())
    von = date.fromisoformat(user["eintritt"])
    if bis < von:
        return float(user["uebertrag_min"])
    a = auswertung(con, user, von, bis, jetzt)
    return user["uebertrag_min"] + a["summe"]["diff"]


def urlaub(con, user, jahr: int) -> dict:
    von, bis = date(jahr, 1, 1), date(jahr, 12, 31)
    ft = feiertage(con, von, bis)
    genommen = geplant = 0.0
    heute = date.today()
    for a in con.execute("SELECT * FROM absences WHERE user_id=? AND art='urlaub' AND datum BETWEEN ? AND ?",
                         (user["id"], von.isoformat(), bis.isoformat())):
        d = date.fromisoformat(a["datum"])
        if d in ft or tages_soll(user, d) == 0:
            continue
        w = 0.5 if a["halbtag"] else 1.0
        if d <= heute:
            genommen += w
        else:
            geplant += w
    anspruch = float(user["urlaub_tage"])
    return {"anspruch": anspruch, "genommen": genommen, "geplant": geplant,
            "rest": anspruch - genommen - geplant}


def arbeitstage_zwischen(con, user, von: date, bis: date):
    """Liste der Soll-Arbeitstage (ohne Feiertage) – für Urlaubseinträge über Zeiträume."""
    ft = feiertage(con, von, bis)
    d, res = von, []
    while d <= bis:
        if tages_soll(user, d) > 0 and d not in ft:
            res.append(d)
        d += timedelta(days=1)
    return res
