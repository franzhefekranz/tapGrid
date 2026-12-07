# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Minimaler Treiber für den RC522 (NXP MFRC522) über SPI – liest nur die Karten-UID.

Benötigt nur ``spidev`` (+ optional ``gpiozero`` für den RST-Pin) und funktioniert damit auf
Raspberry Pi OS Bookworm (Pi 4 und Pi 5), wo das alte RPi.GPIO-basierte ``mfrc522``-Paket oft
Probleme macht. Unterstützt 4-, 7- und 10-Byte-UIDs (MIFARE Classic, Ultralight/NTAG, DESFire).

Ablauf eines Lesevorgangs nach ISO/IEC 14443-3 Typ A:

1. **REQA** (7 Bit): Ist eine Karte im Feld? Sie antwortet mit 2 Byte ATQA.
2. **Antikollision + SELECT** je Kaskadenstufe (``0x93``, ``0x95``, ``0x97``): Die Karte liefert
   4 Byte UID-Teil + Prüfbyte (BCC = XOR der 4 Byte). Beginnt der Teil mit ``0x88`` (Cascade
   Tag) und meldet das SAK-Byte „UID unvollständig“ (Bit 2), folgt die nächste Stufe; das
   ``0x88`` selbst gehört nicht zur UID.
3. **HALT**: Karte schlafen legen, damit sie bis zum Wegnehmen nicht erneut antwortet.

SPI-Protokoll des MFRC522: erstes Byte ist die Registeradresse um 1 Bit nach links geschoben,
Bit 7 = 1 bedeutet Lesen. Die Zeitbegrenzung übernimmt der interne Timer des Chips (~25 ms);
die Schleifen in :meth:`RC522._transceive` warten nur auf dessen Interrupt-Bits.

Schnelltest am Pi: ``python3 -m zeit.rfid_mfrc522`` (zeigt Version und jede gelesene UID).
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
    """Der Chip antwortet nicht oder falsch – fast immer ein Verdrahtungsfehler."""
    pass


class RC522:
    """RC522 an einem SPI-Bus des Pi.

    bus/device: SPI-Bus und Chip-Select (``0``/``0`` = SPI0 CE0, Pin 24). rst_gpio: GPIO des
    RST-Pins; ``-1`` oder ``None``, wenn RST fest an 3,3 V hängt. speed_hz: 1 MHz ist auch mit
    längeren Dupont-Kabeln stabil. gain: Empfängerverstärkung 0–7 (7 = 48 dB, nötig zum Lesen
    durch 2–4 mm Sperrholz).
    """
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
        """Register schreiben."""
        self.spi.xfer2([(reg << 1) & 0x7E, val & 0xFF])

    def _r(self, reg):
        """Register lesen."""
        return self.spi.xfer2([((reg << 1) & 0x7E) | 0x80, 0])[1]

    def _set(self, reg, mask):
        """Bits (Maske) in einem Register setzen."""
        self._w(reg, self._r(reg) | mask)

    def _clr(self, reg, mask):
        """Bits (Maske) in einem Register löschen."""
        self._w(reg, self._r(reg) & (~mask & 0xFF))

    def version(self):
        """Inhalt von VersionReg: ``0x91``/``0x92`` = echter MFRC522 v1/v2, ``0x88``/``0x12`` = verbreitete Nachbauten.

        """
        return self._r(VersionReg)

    def init(self, gain=0x07):
        """Chip zurücksetzen und für ISO 14443A einstellen.

        Timer: Prescaler ``0xD3E`` und Reload 30 ergeben etwa 25 ms Zeitbegrenzung je Befehl;
        ``TxASKReg = 0x40`` erzwingt 100 % ASK-Modulation; ``ModeReg = 0x3D`` setzt den CRC-Startwert
        ``0x6363`` nach ISO 14443-3. Danach wird die Antenne eingeschaltet und die Version geprüft –
        ``0x00`` oder ``0xFF`` heißt, dass der Chip nicht antwortet (mit Hinweis auf die Ursache).
        """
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
        """Antenne ausschalten und SPI freigeben (Fehler beim Beenden werden ignoriert)."""
        try:
            self._clr(TxControlReg, 0x03)
            self.spi.close()
        except Exception:
            pass

    def _crc(self, data):
        """CRC_A über ``data`` vom Coprozessor des Chips berechnen lassen; gibt ``[low, high]`` zurück."""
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
        """Bytes zur Karte senden und die Antwort lesen.

        bits_last: Anzahl gültiger Bits im letzten Byte (7 für REQA, sonst 0 = ganzes Byte).
        Gibt die empfangenen Bytes zurück oder ``None`` bei Zeitüberschreitung (keine Karte) oder einem
        Fehler (Parität, CRC, Kollision, Pufferüberlauf).
        """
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
        """REQA senden; ``True``, wenn eine Karte im Feld geantwortet hat (2 Byte ATQA)."""
        self._clr(Status2Reg, 0x08)
        self._w(CollReg, 0x80)
        back = self._transceive([PICC_REQA], bits_last=7)
        return back is not None and len(back) == 2

    def _anticoll_select(self, level):
        """Antikollision und SELECT auf einer Kaskadenstufe (0, 1, 2).

        Gibt ``(4 Byte UID-Teil, SAK)`` zurück oder ``(None, None)``, wenn die Antwort fehlt, das
        Prüfbyte (BCC) nicht stimmt oder die Karte das SELECT nicht bestätigt.
        """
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
        """UID der Karte im Feld als Hex-Text (z. B. ``04A21F3C``) oder ``None``, wenn keine Karte da ist.

        Wird vom Terminal etwa zehnmal pro Sekunde aufgerufen. Nach dem Lesen wird die Karte mit HALT
        schlafen gelegt; sie antwortet erst wieder, wenn sie das Feld verlassen hat. Das „gleiche Karte
        liegt noch auf“ behandelt das Terminal zusätzlich über eine Zeitsperre.
        """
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
        """HALT an die Karte senden (sie antwortet bis zum nächsten Eintritt ins Feld nicht mehr auf REQA)."""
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
