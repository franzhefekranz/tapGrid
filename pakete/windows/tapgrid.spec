# -*- mode: python -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
# PyInstaller: ein Ordner dist/tapGrid mit tapgrid-server.exe (Konsole) und tapgrid-terminal.exe (Fenster).
#   pyinstaller --noconfirm pakete/windows/tapgrid.spec
import os
from PyInstaller.utils.hooks import collect_submodules

WURZEL = os.path.abspath(os.path.join(SPECPATH, "..", ".."))
daten = [
    (os.path.join(WURZEL, "web", "templates"), os.path.join("web", "templates")),
    (os.path.join(WURZEL, "web", "static"), os.path.join("web", "static")),
    (os.path.join(WURZEL, "i18n", "texte.csv"), "i18n"),
    (os.path.join(WURZEL, "pakete", "config_vorlage.ini"), "pakete"),
    (os.path.join(WURZEL, "LICENSE"), "."),
]
verborgen = (collect_submodules("zeit") + collect_submodules("web") + collect_submodules("terminal")
             + collect_submodules("cheroot") + ["smartcard", "smartcard.System", "smartcard.Exceptions"])
icon = os.path.join(SPECPATH, "tapgrid.ico")

server = Analysis([os.path.join(SPECPATH, "server_start.py")], pathex=[WURZEL], datas=daten,
                  hiddenimports=verborgen, excludes=["PyQt6", "tkinter", "gpiozero", "spidev"])
terminal = Analysis([os.path.join(SPECPATH, "terminal_start.py")], pathex=[WURZEL], datas=daten,
                    hiddenimports=verborgen, excludes=["tkinter", "gpiozero", "spidev"])

exe_server = EXE(PYZ(server.pure), server.scripts, [], exclude_binaries=True, name="tapgrid-server",
                 console=True, icon=icon)
exe_terminal = EXE(PYZ(terminal.pure), terminal.scripts, [], exclude_binaries=True, name="tapgrid-terminal",
                   console=False, icon=icon)
COLLECT(exe_server, server.binaries, server.datas, exe_terminal, terminal.binaries, terminal.datas,
        name="tapGrid")
