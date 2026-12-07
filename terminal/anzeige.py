# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Touch-Terminal ohne Desktop: Qt direkt auf das Display (eglfs bzw. linuxfb), wie das Netzwerk-Panel
des PLC_Logger.

Ohne DISPLAY/WAYLAND_DISPLAY (Start als Dienst, an der Textkonsole oder per SSH) zeichnet Qt selbst
bildschirmfüllend auf das Display: ``eglfs`` über KMS/DRM, wenn ein Grafiktreiber mit angeschlossenem
Bildschirm da ist und die Bibliotheken dafür, sonst ``linuxfb``. In einer Desktop-Sitzung oder mit
gesetztem QT_QPA_PLATFORM ändert sich nichts.
"""
import glob
import json
import os
import sys

DREHUNG_EGLFS = {"90": "90", "180": "180", "270": "-90"}


def kms_bibliotheken_ok():
    """Sind ``libgbm``, ``libdrm`` und ``libEGL`` ladbar und ist das Qt-Plugin ``eglfs-kms`` vorhanden?

    Fehlt eines davon, bricht Qt mit „Could not open display“ ab – dann lieber ``linuxfb`` nehmen.
    Lässt sich der Plugin-Ordner nicht ermitteln, wird optimistisch ``True`` angenommen.
    """
    import ctypes
    for lib in ("libgbm.so.1", "libdrm.so.2", "libEGL.so.1"):
        try:
            ctypes.CDLL(lib)
        except OSError:
            return False
    try:
        from PyQt6.QtCore import QLibraryInfo
        plugins = QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath)
    except Exception:
        return True
    if not plugins or not os.path.isdir(plugins):
        return True
    return bool(glob.glob(os.path.join(plugins, "egldeviceintegrations", "libqeglfs-kms-integration*")))


def drm_karte(sysfs="/sys/class/drm"):
    """``/dev/dri/cardN`` mit angeschlossenem Bildschirm (DSI, HDMI) oder ``""``.

    Am Pi 4/5 ist eine der DRM-Karten die 3D-Einheit ohne Ausgang (v3d); die darf Qt nicht nehmen
    („drmModeGetResources failed“). Gesucht wird zuerst ein Anschluss mit Status „connected“, dann
    „unknown“ (manche DSI-Panels melden keinen Status).
    """
    for gesucht in ("connected", "unknown"):
        for status in sorted(glob.glob(os.path.join(sysfs, "card*-*", "status"))):
            try:
                with open(status) as f:
                    if f.read().strip() == gesucht:
                        karte = os.path.basename(os.path.dirname(status)).split("-")[0]
                        return f"/dev/dri/{karte}"
            except OSError:
                pass
    return ""


def bildschirm_da():
    """Gibt es eine Ausgabe für Qt (DRM-Karte mit Bildschirm oder Framebuffer ``/dev/fb0``)? Sonst meldet das Terminal
    „kein Bildschirm angeschlossen“.

    """
    return bool(drm_karte()) or os.path.exists("/dev/fb0")


def einrichten(tc, env=None, plattform=None, karte=None, kms=None):
    """Umgebungsvariablen für Qt setzen, bevor ``QApplication`` entsteht; gibt die gewählte Plattform zurück (``""`` =
    Desktop, nichts geändert).

    * ``eglfs`` mit KMS (schnell, GPU): Gerät, kein Hardware-Mauszeiger und Drehung über eine kleine
      JSON-Datei bzw. ``QT_QPA_EGLFS_ROTATION``.
    * ``linuxfb`` (Rückfall ohne KMS-Bibliotheken): Drehung als Plattform-Parameter.

    Bei gedrehtem Bild wird der Touch über evdev mitgedreht, weil libinput den Parameter ``rotate``
    nicht kennt.

    tc: Abschnitt ``[terminal]`` (``drehung``, ``mauszeiger``); env/plattform/karte/kms nur für Tests.
    """
    env = os.environ if env is None else env
    if not (plattform or sys.platform).startswith("linux") or env.get("QT_QPA_PLATFORM"):
        return ""
    if env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"):
        return ""
    karte = drm_karte() if karte is None else karte
    if karte and kms is None:
        kms = kms_bibliotheken_ok()
    drehung = str(tc.get("drehung", "0")).strip() or "0"
    ja = str(tc.get("mauszeiger", "nein")).strip().lower() in ("ja", "yes", "1", "true", "an")
    if karte and kms:
        ziel = "eglfs"
        env["QT_QPA_PLATFORM"] = "eglfs"
        env["QT_QPA_EGLFS_INTEGRATION"] = "eglfs_kms"
        datei = os.path.join("/dev/shm" if os.path.isdir("/dev/shm") else "/tmp", "tapgrid_kms.json")
        try:
            with open(datei, "w") as f:
                json.dump({"device": karte, "hwcursor": False}, f)
            env["QT_QPA_EGLFS_KMS_CONFIG"] = datei
        except OSError:
            pass
        if not ja:
            env["QT_QPA_EGLFS_HIDECURSOR"] = "1"
        if drehung in DREHUNG_EGLFS:
            env["QT_QPA_EGLFS_ROTATION"] = DREHUNG_EGLFS[drehung]
    else:
        if karte:
            print("Anzeige: libgbm/libdrm/libEGL oder Qt-Plugin eglfs-kms fehlen – nehme linuxfb "
                  "(sudo apt install libgbm1 libdrm2 libegl1)", file=sys.stderr)
        ziel = "linuxfb"
        env["QT_QPA_PLATFORM"] = "linuxfb" + (f":rotation={drehung}" if drehung in DREHUNG_EGLFS else "")
    if drehung in DREHUNG_EGLFS:            # Touch mitdrehen (evdev statt libinput, das kennt rotate)
        env["QT_QPA_EGLFS_NO_LIBINPUT"] = "1"
        env["QT_QPA_FB_NO_LIBINPUT"] = "1"
        env["QT_QPA_EVDEV_TOUCHSCREEN_PARAMETERS"] = f"rotate={drehung}"
    return ziel
