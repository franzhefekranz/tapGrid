# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Minimaler Treiber für den RC522 (NXP MFRC522) über SPI – liest nur die Karten-UID.

Benötigt nur 'spidev' (+ optional 'gpiozero' für den RST-Pin) und funktioniert damit
auf Raspberry Pi OS Bookworm (Pi 4 und Pi 5), wo das alte RPi.GPIO-basierte
'mfrc522'-Paket oft Probleme macht. Unterstützt 4- und 7-Byte-UIDs (MIFARE Classic,
Ultralight/NTAG, DESFire).
"""
import time

# Register
CommandReg, ComIEnReg, ComIrqReg, DivIrqReg, ErrorReg = 0x01, 0x02, 0x04, 0x05, 0x06
Status2Reg, FIFODataReg, FIFOLevelReg, ControlReg, BitFramingReg = 0x08, 0x09, 0x0A, 0x0C, 0x0D
CollReg, ModeReg, TxControlReg, TxASKReg = 0x0E, 0x11, 0x14, 0x15
CRCResultRegH, CRCResultRegL, RFCfgReg = 0x21, 0x22, 0x26
TModeReg, TPrescalerReg, TReloadRegH, TReloadRegL, VersionReg = 0x2A, 0x2B, 0x2C, 0x2D, 0x37
# Befehle
PCD_IDLE, PCD_CALCCRC, PCD_TRANSCEIVE, PCD_SOFTRESET = 0x00, 0x03, 0x0C, 0x0F
PICC_REQA, PICC_HALT = 0x26, 0x50
SEL_CL = (0x93, 0x95, 0x97)


class RC522Error(Exception):
    pass


class RC522:
    def __init__(self, bus=0, device=0, rst_gpio=25, speed_hz=1_000_000, gain=0x07):
        import spidev  # erst hier importieren, damit der Rest auch ohne Pi testbar ist
        self.spi = spidev.SpiDev()
        self.spi.open(bus, device)
        self.spi.max_speed_hz = speed_hz
        self.spi.mode = 0
        self._rst = None
        if rst_gpio is not None and rst_gpio >= 0:
            try:
                from gpiozero import OutputDevice
                self._rst = OutputDevice(rst_gpio, initial_value=False)
                time.sleep(0.05)
                self._rst.on()
                time.sleep(0.05)
            except Exception as e:   # RST kann alternativ fest an 3,3 V hängen
                self._rst = None
                import sys
                print(f"RC522: RST an GPIO{rst_gpio} nicht schaltbar ({e}) – RST muss dann an 3,3 V hängen",
                      file=sys.stderr)
        self.init(gain)

    # ------------------------------------------------------------------ Low level
    def _w(self, reg, val):
        self.spi.xfer2([(reg << 1) & 0x7E, val & 0xFF])

    def _r(self, reg):
        return self.spi.xfer2([((reg << 1) & 0x7E) | 0x80, 0])[1]

    def _set(self, reg, mask):
        self._w(reg, self._r(reg) | mask)

    def _clr(self, reg, mask):
        self._w(reg, self._r(reg) & (~mask & 0xFF))

    def version(self):
        return self._r(VersionReg)

    def init(self, gain=0x07):
        self._w(CommandReg, PCD_SOFTRESET)
        time.sleep(0.05)
        self._w(TModeReg, 0x8D)
        self._w(TPrescalerReg, 0x3E)
        self._w(TReloadRegL, 30)
        self._w(TReloadRegH, 0)
        self._w(TxASKReg, 0x40)
        self._w(ModeReg, 0x3D)
        self._w(RFCfgReg, (gain & 0x07) << 4)   # 0x07 = 48 dB, gut für Lesen durch Holz
        if not (self._r(TxControlReg) & 0x03):
            self._set(TxControlReg, 0x03)       # Antenne ein
        v = self.version()
        if v in (0x00, 0xFF):
            raise RC522Error(f"RC522 antwortet nicht (VersionReg=0x{v:02X}) – Verkabelung/SPI prüfen; "
                             f"0x00: MISO, RST oder 3,3 V fehlen; 0xFF: MISO hängt fest oder falscher CS-Pin")

    def close(self):
        try:
            self._clr(TxControlReg, 0x03)
            self.spi.close()
        except Exception:
            pass

    def _crc(self, data):
        self._clr(DivIrqReg, 0x04)
        self._set(FIFOLevelReg, 0x80)
        for b in data:
            self._w(FIFODataReg, b)
        self._w(CommandReg, PCD_CALCCRC)
        for _ in range(255):
            if self._r(DivIrqReg) & 0x04:
                break
        return [self._r(CRCResultRegL), self._r(CRCResultRegH)]

    def _transceive(self, data, bits_last=0):
        self._w(ComIEnReg, 0x77 | 0x80)
        self._clr(ComIrqReg, 0x80)
        self._set(FIFOLevelReg, 0x80)
        self._w(CommandReg, PCD_IDLE)
        for b in data:
            self._w(FIFODataReg, b)
        self._w(BitFramingReg, bits_last & 0x07)
        self._w(CommandReg, PCD_TRANSCEIVE)
        self._set(BitFramingReg, 0x80)          # StartSend
        n = 0
        for _ in range(2000):
            n = self._r(ComIrqReg)
            if n & 0x30 or n & 0x01:
                break
        self._clr(BitFramingReg, 0x80)
        if not (n & 0x30):
            return None                          # Timeout: keine Karte
        if self._r(ErrorReg) & 0x1B:
            return None
        cnt = self._r(FIFOLevelReg)
        return [self._r(FIFODataReg) for _ in range(cnt)]

    # ------------------------------------------------------------------ High level
    def request(self) -> bool:
        self._clr(Status2Reg, 0x08)
        self._w(CollReg, 0x80)
        back = self._transceive([PICC_REQA], bits_last=7)
        return back is not None and len(back) == 2

    def _anticoll_select(self, level):
        cmd = SEL_CL[level]
        back = self._transceive([cmd, 0x20])
        if not back or len(back) != 5:
            return None, None
        if back[0] ^ back[1] ^ back[2] ^ back[3] != back[4]:
            return None, None
        frame = [cmd, 0x70] + back
        sak = self._transceive(frame + self._crc(frame))
        if not sak:
            return None, None
        return back[:4], sak[0]

    def read_uid(self):
        """Gibt die UID als Hex-String zurück oder None, wenn keine Karte im Feld ist."""
        if not self.request():
            return None
        uid = []
        for level in range(3):
            part, sak = self._anticoll_select(level)
            if part is None:
                return None
            if part[0] == 0x88 and sak & 0x04:   # Kaskaden-Tag -> nächste Stufe
                uid += part[1:]
                continue
            uid += part
            break
        self._halt()
        return "".join(f"{b:02X}" for b in uid)

    def _halt(self):
        frame = [PICC_HALT, 0x00]
        self._transceive(frame + self._crc(frame))


if __name__ == "__main__":
    # Schnelltest:  python3 -m zeit.rfid_mfrc522
    r = RC522()
    print(f"RC522 Version: 0x{r.version():02X}  – Karte vorhalten (Strg+C beendet)")
    try:
        while True:
            u = r.read_uid()
            if u:
                print("UID:", u)
                time.sleep(1)
            time.sleep(0.1)
    except KeyboardInterrupt:
        r.close()
