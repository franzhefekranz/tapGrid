# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Zeitberechnung: Tagesauswertung, Pausenabzug (ArbZG), Feiertage, Sollzeit, Saldo, Urlaub.

Alle Werte werden in **Minuten** (float) gerechnet und erst zur Anzeige formatiert
(:func:`fmt_min` → ``7:45``, :func:`fmt_dez` → ``7,75``). Grundbegriffe:

* **Arbeitsblock:** ein Paar Kommen → Gehen. Er zählt zum Tag des Kommens, damit eine
  Nachtschicht von 22:00 bis 06:00 nicht auf zwei Tage zerfällt.
* **brutto:** Summe der Blöcke eines Tages; **pause:** Lücken zwischen den Blöcken.
* **abzug:** was nach § 4 ArbZG an Pause fehlt (30 min ab 6 h, 45 min ab 9 h) und automatisch
  abgezogen wird, wenn die Einstellung ``pausenabzug`` an ist – außer an Tagen, die als
  Montageeinsatz markiert sind (Tabelle ``tage``). Tatsächlich gemachte Pausen
  (gestempelt) werden angerechnet.
* **netto** = brutto − abzug.
* **soll:** Wochensoll geteilt durch die Zahl der Arbeitstage; 0 an freien Tagen, Feiertagen
  und vor dem Eintritt, halb an halben Feiertagen (24./31.12., falls so eingetragen).
* **gutschrift:** Urlaub, krank, Sonderurlaub und Schule erfüllen das Soll des Tages.
* **diff** = netto + gutschrift − soll; Summe aller diff seit Eintritt plus Übertrag = **Saldo**.

Fehler wie „Gehen fehlt“ werden je Tag gesammelt und in der Weboberfläche angezeigt, aber
nicht automatisch korrigiert – das entscheidet HR.
"""
from datetime import date, datetime, timedelta

from . import db, i18n

# Kürzel der Bundesländer; Namen stehen in i18n/texte.csv (land.<kürzel>)
LAENDER = ("BW", "BY", "BE", "BB", "HB", "HH", "HE", "MV", "NI", "NW", "RP", "SL", "SN", "ST", "SH", "TH")


def land_name(kuerzel: str) -> str:
    """Name eines Bundeslandes in der aktuellen Sprache; unbekannte Kürzel werden unverändert zurückgegeben."""
    return i18n.t("land." + kuerzel) if kuerzel in LAENDER else (kuerzel or "")


def bundeslaender() -> dict:
    """Alle Bundesländer ``{Kürzel: Name}`` für die Auswahl in den Einstellungen."""
    return {k: land_name(k) for k in LAENDER}


# --------------------------------------------------------------------------- Formatierung
# Anzeige von Stunden (Dauern, Salden): "dezimal" (7,75) oder "hhmm" (7:45). Uhrzeiten sind immer hh:mm.
# Gilt für den ganzen Prozess; Weboberfläche und Terminals setzen es aus der Einstellung „stundenformat“.
STUNDEN = {"format": "dezimal"}


def stundenformat_setzen(wert) -> str:
    """Format für :func:`fmt_min` festlegen (``dezimal`` oder ``hhmm``); Unbekanntes gilt als ``dezimal``."""
    STUNDEN["format"] = "hhmm" if wert == "hhmm" else "dezimal"
    return STUNDEN["format"]


def fmt_hhmm(minuten, vorzeichen=False) -> str:
    """Minuten als ``h:mm``, z. B. ``465`` → ``7:45``, ``-30`` → ``-0:30``; ``None`` → ``""``."""
    if minuten is None:
        return ""
    m = int(round(minuten))
    s = "-" if m < 0 else ("+" if vorzeichen and m > 0 else "")
    m = abs(m)
    return f"{s}{m // 60}:{m % 60:02d}"


def fmt_min(minuten, vorzeichen=False) -> str:
    """Dauer zur Anzeige: je nach Einstellung dezimal (``465`` → ``7,75``) oder als ``h:mm`` (``7:45``).

    vorzeichen: auch positive Werte mit ``+`` (für Salden). ``None`` ergibt einen leeren Text.
    Dezimal wird auf zwei Stellen gerundet, im Zahlenformat der Sprache (``7,75`` bzw. ``7.75``).
    """
    if minuten is None:
        return ""
    if STUNDEN["format"] == "hhmm":
        return fmt_hhmm(minuten, vorzeichen)
    m = int(round(minuten))
    s = "-" if m < 0 else ("+" if vorzeichen and m > 0 else "")
    return s + i18n.dezimal(abs(m) / 60)


def fmt_dez(minuten) -> str:
    """Minuten als Dezimalstunden im Zahlenformat der Sprache, z. B. ``465`` → ``7,75`` (de) bzw. ``7.75`` (en)."""
    return i18n.dezimal((minuten or 0) / 60)


# --------------------------------------------------------------------------- Feiertage
def ostersonntag(jahr: int) -> date:
    """Datum des Ostersonntags (gregorianischer Kalender, Gaußsche Osterformel in der Fassung von Meeus/Jones/Butcher).

    Alle beweglichen Feiertage (Karfreitag, Himmelfahrt, Pfingsten, Fronleichnam) werden davon abgeleitet.
    """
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
    """Bundesweite und landesweite gesetzliche Feiertage eines Jahres: ``{datum: name}``.

    land: Kürzel des Bundeslandes (``BY``, ``NW`` …); leer = nur bundesweite Feiertage.
    Berücksichtigt die Änderungen der letzten Jahre (Frauentag MV ab 2023, Weltkindertag TH ab 2019,
    Reformationstag im Norden ab 2018). Regionale Feiertage (z. B. Mariä Himmelfahrt in katholischen
    Gemeinden Bayerns, Augsburger Friedensfest) bitte in der Weboberfläche manuell ergänzen.
    Buß- und Bettag (nur Sachsen) ist der Mittwoch vor dem 23. November.
    """
    o = ostersonntag(jahr)
    n = lambda k: i18n.t("feiertag." + k)    # noqa: E731  Namen in der aktuellen Sprache
    f = {
        date(jahr, 1, 1): n("neujahr"),
        o - timedelta(days=2): n("karfreitag"),
        o + timedelta(days=1): n("ostermontag"),
        date(jahr, 5, 1): n("tag_der_arbeit"),
        o + timedelta(days=39): n("himmelfahrt"),
        o + timedelta(days=50): n("pfingstmontag"),
        date(jahr, 10, 3): n("einheit"),
        date(jahr, 12, 25): n("weihnachten1"),
        date(jahr, 12, 26): n("weihnachten2"),
    }
    land = (land or "").upper()
    if land in ("BW", "BY", "ST"):
        f[date(jahr, 1, 6)] = n("drei_koenige")
    if land == "BE" or (land == "MV" and jahr >= 2023):
        f[date(jahr, 3, 8)] = n("frauentag")
    if land in ("BW", "BY", "HE", "NW", "RP", "SL"):
        f[o + timedelta(days=60)] = n("fronleichnam")
    if land == "SL":
        f[date(jahr, 8, 15)] = n("mariae_himmelfahrt")
    if land == "TH" and jahr >= 2019:
        f[date(jahr, 9, 20)] = n("weltkindertag")
    if land in ("BB", "MV", "SN", "ST", "TH") or (land in ("HB", "HH", "NI", "SH") and jahr >= 2018):
        f[date(jahr, 10, 31)] = n("reformationstag")
    if land in ("BW", "BY", "NW", "RP", "SL"):
        f[date(jahr, 11, 1)] = n("allerheiligen")
    if land == "SN":
        d = date(jahr, 11, 22)
        while d.weekday() != 2:
            d -= timedelta(days=1)
        f[d] = n("buss_und_bettag")
    return f


def feiertage(con, von: date, bis: date) -> dict:
    """Feiertage im Zeitraum: ``{datum: (name, halbtag)}``.

    Gesetzliche Feiertage des eingestellten Bundeslandes plus die manuell in der Tabelle
    ``holidays`` eingetragenen. Manuelle Einträge überschreiben gesetzliche am selben Tag –
    so lässt sich z. B. ein halber Tag am 24.12. eintragen.
    """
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
    """Mindestpause nach § 4 ArbZG für eine Arbeitszeit in Minuten: mehr als 6 h → 30 min, mehr als 9 h → 45 min."""
    if brutto_min > 9 * 60:
        return 45
    if brutto_min > 6 * 60:
        return 30
    return 0


def tages_soll(user, d: date) -> float:
    """Sollarbeitszeit eines Tages in Minuten.

    ``arbeitstage`` ist eine Liste ISO-Wochentage (1 = Montag) wie ``"1,2,3,4,5"``; das Wochensoll
    wird gleichmäßig darauf verteilt (40 h an 5 Tagen = 480 min). Vor dem Eintrittsdatum ist das Soll 0,
    damit ein Eintritt mitten im Monat keinen Minussaldo erzeugt. Feiertage berücksichtigt erst
    :func:`auswertung`.
    """
    tage = [int(x) for x in str(user["arbeitstage"]).split(",") if x.strip()]
    if not tage or d.isoweekday() not in tage:
        return 0.0
    if d < date.fromisoformat(user["eintritt"]):
        return 0.0
    return user["soll_woche_min"] / len(tage)


# --------------------------------------------------------------------------- Auswertung
def auswertung(con, user, von: date, bis: date, jetzt: datetime | None = None) -> dict:
    """Tagesweise Auswertung eines Mitarbeiters für einen Zeitraum – Grundlage für Monatsansicht, Export und Saldo.

    Ein Arbeitsblock (Kommen → Gehen) zählt zum Tag des Kommens (Nachtschicht-fähig). Deshalb werden
    Buchungen ab einem Tag vor ``von`` bis zwei Tage nach ``bis`` gelesen.
    Mobile Buchungen (Handy) stehen in Ortszeit am Einsatzort in ``ts``; der Tag richtet sich danach,
    Dauern und Pausen werden aber über den echten Zeitpunkt (``ts_utc``) gerechnet – so stimmt auch
    ein Block über eine Zeitzonengrenze hinweg.

    Ein noch offenes Kommen von heute zählt bis ``jetzt`` als laufender Block (``laufend = True``),
    ist es älter als ``offen_max_stunden``, wird es als „Gehen fehlt“ gemeldet.

    Rückgabe: ``{"tage": [...], "summe": {...}, "von", "bis", "user"}``. Jeder Tag enthält u. a.
    ``bloecke`` (Liste ``(kommen, gehen, laufend)``), ``buchungen``, ``fehler``, ``brutto``, ``pause``,
    ``abzug``, ``netto``, ``soll``, ``gutschrift``, ``diff`` (``None`` für Tage in der Zukunft),
    ``feiertag``, ``abwesenheit``, ``unvalidiert`` (Anzahl noch nicht bestätigter Buchungen), ``montage``
    (Montageeinsatz, kein Pausenabzug) und ``auftrag_min`` (schon Aufträgen zugeordnete Minuten).
    Die Summe enthält dieselben Größen plus ``soll_bis_heute``, ``arbeitstage``, ``urlaub`` und ``krank``
    (in Tagen).
    """
    jetzt = jetzt or datetime.now()
    heute = jetzt.date()
    max_offen = timedelta(hours=db.get_int(con, "offen_max_stunden", 16))
    pausenabzug = db.get_setting(con, "pausenabzug", "1") == "1"

    rows = con.execute(
        "SELECT * FROM bookings WHERE user_id=? AND geloescht=0 AND ts>=? AND ts<? ORDER BY ts, id",
        (user["id"], (von - timedelta(days=1)).isoformat(), (bis + timedelta(days=2)).isoformat())).fetchall()

    # leeres Ergebnis für jeden Tag des Zeitraums vorbereiten
    tage = {}
    d = von
    while d <= bis:
        tage[d] = {"datum": d, "wt": i18n.wochentag(d.weekday()), "bloecke": [], "buchungen": [],
                   "fehler": [], "brutto": 0.0, "pause": 0.0, "abzug": 0, "netto": 0.0,
                   "soll": 0.0, "gutschrift": 0.0, "diff": None, "feiertag": "", "abwesenheit": "",
                   "abw_art": "", "laufend": False, "zukunft": d > heute, "unvalidiert": 0,
                   "montage": False, "auftrag_min": 0}
        d += timedelta(days=1)

    def echt(r, ts):
        """Zeitpunkt in Serverzeit (naiv) – für Dauern; bei mobilen Buchungen aus ts_utc."""
        if r["ts_utc"]:
            return datetime.fromisoformat(r["ts_utc"]).astimezone().replace(tzinfo=None)
        return ts

    # Buchungen der Reihe nach zu Blöcken paaren: Kommen merkt sich den Beginn, Gehen schließt
    # den Block. Zwei Kommen hintereinander -> beim ersten fehlt das Gehen; Gehen ohne Kommen -> Fehler.
    offen = offen_echt = None
    for r in rows:
        ts = datetime.fromisoformat(r["ts"])
        if ts.date() in tage:
            tage[ts.date()]["buchungen"].append(r)
            if not r["validiert"]:
                tage[ts.date()]["unvalidiert"] += 1
        if r["typ"] == "in":
            if offen is not None and offen.date() in tage:
                tage[offen.date()]["fehler"].append(i18n.t("fehler.gehen_fehlt", zeit=f"{offen:%H:%M}"))
            offen, offen_echt = ts, echt(r, ts)
        else:
            if offen is None:
                if ts.date() in tage:
                    tage[ts.date()]["fehler"].append(i18n.t("fehler.kommen_fehlt", zeit=f"{ts:%H:%M}"))
            else:
                if offen.date() in tage:
                    tage[offen.date()]["bloecke"].append((offen, ts, False))
                    tage[offen.date()].setdefault("echt", []).append((offen_echt, echt(r, ts)))
                offen = None
    # am Ende noch offenes Kommen: heute laufend oder vergessenes Gehen
    if offen is not None and offen.date() in tage:
        if jetzt - offen_echt < max_offen:
            tage[offen.date()]["bloecke"].append((offen, jetzt, True))
            tage[offen.date()].setdefault("echt", []).append((offen_echt, jetzt))
            tage[offen.date()]["laufend"] = True
        else:
            tage[offen.date()]["fehler"].append(i18n.t("fehler.gehen_fehlt", zeit=f"{offen:%H:%M}"))

    ft = feiertage(con, von, bis)
    abw = {date.fromisoformat(a["datum"]): a for a in con.execute(
        "SELECT * FROM absences WHERE user_id=? AND datum BETWEEN ? AND ?",
        (user["id"], von.isoformat(), bis.isoformat()))}

    # Montageeinsätze (ohne Pausenabzug) und schon Aufträgen zugeordnete Minuten je Tag
    montage = {date.fromisoformat(r["datum"]) for r in con.execute(
        "SELECT datum FROM tage WHERE user_id=? AND montage=1 AND datum BETWEEN ? AND ?",
        (user["id"], von.isoformat(), bis.isoformat()))}
    auftrag_min = {date.fromisoformat(r["datum"]): r["m"] for r in con.execute(
        "SELECT datum, SUM(minuten) AS m FROM auftrag_zeiten WHERE user_id=? AND datum BETWEEN ? AND ? "
        "GROUP BY datum", (user["id"], von.isoformat(), bis.isoformat()))}

    summe = {"brutto": 0.0, "pause": 0.0, "abzug": 0, "netto": 0.0, "soll": 0.0, "soll_bis_heute": 0.0,
             "gutschrift": 0.0, "diff": 0.0, "fehler": 0, "arbeitstage": 0, "urlaub": 0.0, "krank": 0.0,
             "unvalidiert": 0, "montage": 0, "auftrag_min": 0}
    # je Tag: Dauern, Pausen, gesetzlicher Abzug, Soll, Abwesenheit und Differenz
    for d, t in tage.items():
        echt_bloecke = t.pop("echt", [])
        for a, b in echt_bloecke:
            t["brutto"] += max(0.0, (b - a).total_seconds() / 60)
        for (a1, b1), (a2, b2) in zip(echt_bloecke, echt_bloecke[1:]):
            t["pause"] += max(0.0, (a2 - b1).total_seconds() / 60)
        t["montage"] = d in montage
        t["auftrag_min"] = auftrag_min.get(d, 0)
        if pausenabzug and not t["montage"]:
            # nur die fehlende Pause abziehen, nie mehr als gearbeitet wurde.
            # Montageeinsatz: kein automatischer Abzug (Pausen dort nach Absprache selbst stempeln)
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
            t["abwesenheit"] = db.abw_name(a["art"]) + (" (½)" if a["halbtag"] else "")
            if a["art"] in db.GUTSCHRIFT:
                t["gutschrift"] = soll / 2 if a["halbtag"] else soll
            if soll > 0 and a["art"] in ("urlaub", "krank"):
                summe[a["art"]] += 0.5 if a["halbtag"] else 1
        if not t["zukunft"]:      # Tage in der Zukunft zählen nicht zum Saldo
            t["diff"] = t["netto"] + t["gutschrift"] - t["soll"]
            summe["diff"] += t["diff"]
            summe["soll_bis_heute"] += t["soll"]
        for k in ("brutto", "pause", "abzug", "netto", "soll", "gutschrift"):
            summe[k] += t[k]
        summe["fehler"] += len(t["fehler"])
        summe["unvalidiert"] += t["unvalidiert"]
        summe["montage"] += 1 if t["montage"] else 0
        summe["auftrag_min"] += t["auftrag_min"]
        if t["bloecke"]:
            summe["arbeitstage"] += 1

    return {"tage": list(tage.values()), "summe": summe, "von": von, "bis": bis, "user": user}


def monat_bereich(jahr: int, monat: int):
    """Erster und letzter Tag eines Monats als ``(von, bis)``."""
    von = date(jahr, monat, 1)
    bis = (date(jahr + (monat == 12), monat % 12 + 1, 1) - timedelta(days=1))
    return von, bis


def saldo(con, user, bis: date | None = None, jetzt=None) -> float:
    """Gleitzeitsaldo in Minuten: Übertrag + Summe aller Tagesdifferenzen vom Eintritt bis ``bis`` (höchstens heute).

    Der Übertrag (``uebertrag_min``) nimmt den Stand aus einem früheren System auf. Die Rechnung
    läuft jedes Mal über den ganzen Zeitraum – bei einigen Jahren und wenigen hundert Mitarbeitern
    dauert das Millisekunden, und Korrekturen in der Vergangenheit wirken sofort.
    """
    jetzt = jetzt or datetime.now()
    bis = min(bis or jetzt.date(), jetzt.date())
    von = date.fromisoformat(user["eintritt"])
    if bis < von:
        return float(user["uebertrag_min"])
    a = auswertung(con, user, von, bis, jetzt)
    return user["uebertrag_min"] + a["summe"]["diff"]


def urlaub(con, user, jahr: int) -> dict:
    """Urlaubsübersicht eines Jahres: ``anspruch``, ``genommen`` (bis heute), ``geplant`` (in der Zukunft) und
    ``rest`` in Tagen.

    Urlaubseinträge auf Feiertagen oder freien Tagen zählen nicht; halbe Tage zählen 0,5.
    """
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
    """Liste der Soll-Arbeitstage ohne Feiertage im Zeitraum.

    Wird benutzt, wenn HR oder ein Antrag Urlaub „vom … bis …“ einträgt: Nur diese Tage erhalten
    einen Abwesenheitseintrag.
    """
    ft = feiertage(con, von, bis)
    d, res = von, []
    while d <= bis:
        if tages_soll(user, d) > 0 and d not in ft:
            res.append(d)
        d += timedelta(days=1)
    return res
