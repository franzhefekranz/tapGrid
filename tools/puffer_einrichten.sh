#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
#
# Beschreibbaren Bereich TGPUFFER für den Offline-Puffer eines Client-Terminals anlegen.
# Die SD-Karte des Clients bleibt schreibgeschützt (Overlay); nur dieser kleine Bereich wird beschrieben.
#
#   sudo tools/puffer_einrichten.sh sd  /dev/sdX   SD-Karte des Clients im Kartenleser eines ANDEREN
#                                                  Linux-Rechners (z. B. des Servers): Systempartition
#                                                  um 64 MB verkleinern, dahinter TGPUFFER anlegen
#   sudo tools/puffer_einrichten.sh usb /dev/sdX   USB-Stick komplett als TGPUFFER formatieren (löscht ihn!)
#   tools/puffer_einrichten.sh status              am Client: ist TGPUFFER eingehängt, wie viel ist gepuffert?
#
# Die SD-Karte muss vorher mindestens einmal im Client gestartet haben (Systempartition schon vergrößert).
set -euo pipefail

GROESSE_MB=${GROESSE_MB:-64}
LABEL=TGPUFFER
ZIEL=/var/lib/tgpuffer

fehler() { echo "FEHLER: $*" >&2; exit 1; }
partition() { lsblk -lnpo NAME,TYPE "$1" | awk '$2=="part"{print $1}' | sed -n "${2}p"; }
nachfrage() {
    lsblk -o NAME,SIZE,FSTYPE,LABEL,MOUNTPOINTS "$1"
    read -r -p "$2 – zum Fortfahren „ja“ eingeben: " a
    [ "$a" = "ja" ] || fehler "abgebrochen"
}
pruef_geraet() {
    local dev=$1
    [ "$(id -u)" = 0 ] || fehler "bitte mit sudo starten"
    [ -b "$dev" ] || fehler "$dev ist kein Datenträger"
    [ "$(lsblk -dno TYPE "$dev")" = disk ] || [ "$(lsblk -dno TYPE "$dev")" = loop ] \
        || fehler "$dev ist eine Partition – bitte den ganzen Datenträger angeben (z. B. /dev/sda)"
    local wurzel
    wurzel=$(lsblk -no PKNAME "$(findmnt -no SOURCE /)" 2>/dev/null || true)
    [ -n "$wurzel" ] && [ "/dev/$wurzel" = "$dev" ] && fehler "$dev ist der Datenträger dieses Systems"
    for p in $(lsblk -lnpo NAME "$dev" | tail -n +2); do umount "$p" 2>/dev/null || true; done
}

case "${1:-}" in
sd)
    dev=${2:-}; pruef_geraet "$dev"
    p1=$(partition "$dev" 1); p2=$(partition "$dev" 2); p3=$(partition "$dev" 3)
    [ -n "$p2" ] || fehler "keine Raspberry-Pi-SD-Karte (Partition 2 fehlt)"
    if [ -n "$p3" ]; then
        [ "$(blkid -o value -s LABEL "$p3")" = "$LABEL" ] && { echo "$LABEL ist schon vorhanden ($p3)."; exit 0; }
        fehler "$dev hat schon eine dritte Partition"
    fi
    [ "$(blkid -o value -s TYPE "$p2")" = ext4 ] || fehler "Partition 2 ist kein ext4"
    [ "$(blkid -o value -s TYPE "$p1")" = vfat ] || fehler "Partition 1 ist keine Boot-Partition (vfat)"
    nachfrage "$dev" "Systempartition $p2 wird um $GROESSE_MB MB verkleinert, dahinter entsteht $LABEL"

    s=/sys/class/block/$(basename "$p2")
    start=$(cat "$s/start"); groesse=$(cat "$s/size")          # in 512-Byte-Sektoren
    puffer=$((GROESSE_MB * 2048))
    ende=$(( (start + groesse - puffer) / 2048 * 2048 ))        # auf 1 MiB ausrichten
    neu=$((ende - start))
    [ "$neu" -gt 0 ] || fehler "Systempartition zu klein"

    e2fsck -f -y "$p2" || [ $? -le 1 ]
    resize2fs "$p2" "$(( neu / 2 - 8192 ))K"                   # Dateisystem mit 8 MB Reserve kleiner
    echo "$start,$neu" | sfdisk -q --no-reread -N 2 "$dev"
    echo "$ende,,L" | sfdisk -q --no-reread --append "$dev"
    partprobe "$dev" 2>/dev/null || blockdev --rereadpt "$dev" || true
    udevadm settle || true
    p3=$(partition "$dev" 3); [ -n "$p3" ] || fehler "neue Partition nicht gefunden"
    resize2fs "$p2"                                             # Reserve wieder auffüllen
    e2fsck -f -y "$p2" || [ $? -le 1 ]
    mkfs.ext4 -q -F -m 0 -L "$LABEL" "$p3"
    echo "Fertig: $p3 = $LABEL ($GROESSE_MB MB). Karte zurück in den Client stecken."
    ;;
usb)
    dev=${2:-}; pruef_geraet "$dev"
    nachfrage "$dev" "ALLE Daten auf $dev werden gelöscht"
    wipefs -q -a "$dev"
    echo ",,L" | sfdisk -q "$dev"
    partprobe "$dev" 2>/dev/null || true
    udevadm settle || true
    mkfs.ext4 -q -F -m 0 -L "$LABEL" "$(partition "$dev" 1)"
    echo "Fertig: USB-Stick $dev = $LABEL. Am Client einstecken und neu starten."
    ;;
status)
    if mountpoint -q "$ZIEL"; then
        echo "$LABEL eingehängt: $(findmnt -no SOURCE,OPTIONS "$ZIEL")"
        n=$(grep -c . "$ZIEL/puffer.jsonl" 2>/dev/null || true)
        echo "Gepufferte Buchungen: ${n:-0}"
    else
        echo "$LABEL ist NICHT eingehängt – das Terminal puffert nur im RAM."
        [ -e /dev/disk/by-label/$LABEL ] && echo "Bereich vorhanden: sudo systemctl restart tapgrid-puffer" \
            || echo "Bereich fehlt: Einrichtungsanleitung 7.6"
        n=$(grep -c . /dev/shm/tapgrid_puffer.jsonl 2>/dev/null || true)
        echo "Gepufferte Buchungen im RAM: ${n:-0}"
    fi
    ;;
*)
    sed -n '5,14p' "$0" | sed 's/^# \{0,1\}//'
    exit 1
    ;;
esac
