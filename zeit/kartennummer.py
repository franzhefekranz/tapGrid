# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Kartennummern (UID) aus verschiedenen Lesern auf eine Schreibweise bringen.

tapGrid speichert die UID als Hex in Lesereihenfolge, so wie der RC522 sie liefert (z. B. A1B2C3D4).
USB-Leser mit Tastatur-Emulation tippen dieselbe Karte oft anders:

    hex             A1B2C3D4      wie RC522 und PC/SC-Leser (ACR122U)
    hex_umgekehrt   D4C3B2A1      Bytes rückwärts
    dez             2712847316    dezimal, Bytes in Lesereihenfolge
    dez_umgekehrt   3569595041    dezimal, Bytes rückwärts (häufigste Einstellung billiger Leser)

Mit format = auto probiert der Server die möglichen Schreibweisen der Reihe nach gegen die
hinterlegten Karten. So passt eine am Pi-Terminal angelernte Karte auch am PC-Leser.
"""

FORMATE = ("auto", "hex", "hex_umgekehrt", "dez", "dez_umgekehrt")


def _hex(roh: str) -> str:
    return "".join(ch for ch in str(roh).upper() if ch in "0123456789ABCDEF")


def _umdrehen(h: str) -> str:
    if len(h) % 2:
        return h
    return "".join(h[i:i + 2] for i in range(len(h) - 2, -1, -2))


def _dez_bytes(roh: str):
    n = int(roh)
    for laenge in (4, 7, 10):
        if n < 1 << (8 * laenge):
            return n.to_bytes(laenge, "big")
    raise ValueError(roh)


def ist_dezimal(roh: str) -> bool:
    """Reine Ziffernfolge, die als Hex keine gültige UID-Länge hätte (4/7/10 Byte = 8/14/20 Zeichen)."""
    s = str(roh).strip()
    return s.isdigit() and len(s) not in (8, 14, 20) and len(s) <= 25


def umrechnen(roh: str, fmt: str = "auto") -> str:
    """Eine Schreibweise -> Hex in Lesereihenfolge. auto: wahrscheinlichste Deutung."""
    s = str(roh).strip()
    if not s:
        return ""
    if fmt == "auto":
        fmt = "dez_umgekehrt" if ist_dezimal(s) else "hex"
    if fmt in ("dez", "dez_umgekehrt"):
        try:
            b = _dez_bytes(s)
        except ValueError:
            return _hex(s)
        return (b[::-1] if fmt == "dez_umgekehrt" else b).hex().upper()
    h = _hex(s)
    return _umdrehen(h) if fmt == "hex_umgekehrt" else h


def kandidaten(roh: str, fmt: str = "auto") -> list:
    """Alle sinnvollen Deutungen, die wahrscheinlichste zuerst (ohne Doppelte)."""
    s = str(roh).strip()
    if fmt != "auto":
        erste = umrechnen(s, fmt)
        return [erste] + [k for k in kandidaten(s) if k != erste]
    if ist_dezimal(s):
        liste = [umrechnen(s, "dez_umgekehrt"), umrechnen(s, "dez")]
    else:
        h = _hex(s)
        liste = [h, _umdrehen(h)]
    erg = []
    for k in liste:
        if k and k not in erg:
            erg.append(k)
    return erg
