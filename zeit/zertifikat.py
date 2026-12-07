# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Eigene Zertifizierungsstelle (CA) und Server-Zertifikat für HTTPS, ohne openssl-Programm.

    python3 -m zeit.zertifikat [--ordner /etc/tapgrid/tls] [--name tapgrid] [--ip 192.168.178.50]
    tapgrid-zertifikat …        (dasselbe im deb-Paket)

Warum eine eigene CA? Der Server steht im Firmennetz ohne öffentlichen Namen, ein Zertifikat
von Let's Encrypt ist also nicht möglich. Statt jedem Gerät ein selbstsigniertes Server-Zertifikat
beizubringen, vertrauen Clients, Browser und Handys einmal der kleinen tapGrid-CA. Danach kann der
Server sein Zertifikat beliebig oft neu ausstellen (andere IP, Ablauf), ohne dass an den Geräten
etwas zu tun ist.

==============  ===========================================================
``ca.key``      privater Schlüssel der CA (RSA 3072, bleibt auf dem Server, 0600)
``ca.crt``      Stammzertifikat, 10 Jahre – wird an Clients und Handys verteilt
``server.key``  Schlüssel des Servers (RSA 2048)
``server.crt``  Server-Zertifikat, 825 Tage (Höchstgrenze, die Apple-Geräte akzeptieren)
==============  ===========================================================

Das Server-Zertifikat enthält als Subject Alternative Names den Rechnernamen, ``name.local``,
``localhost`` und alle IP-Adressen. Es wird neu ausgestellt, wenn es fehlt, in weniger als 30
Tagen abläuft oder Name/IP-Adressen nicht mehr passen; bisherige IPs bleiben dabei enthalten,
damit gekoppelte Handys mit der alten Adresse weiter funktionieren.
"""
import argparse
import ipaddress
import os
import socket
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID


def eigene_ips():
    """IPv4-Adressen dieses Rechners ohne 127.x, die bevorzugte zuerst.

    Die bevorzugte ist die Quelladresse der Standardroute: Ein UDP-„connect“ an eine beliebige
    Adresse sendet nichts, legt aber fest, über welche Schnittstelle Pakete gehen würden.
    """
    ips = []
    try:                                             # Adresse der Standardroute, ohne etwas zu senden
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.append(info[4][0])
    except OSError:
        pass
    erg = []
    for ip in ips:
        if not ip.startswith("127.") and ip not in erg:
            erg.append(ip)
    return erg


def _schluessel(pfad: Path, bits: int):
    """RSA-Schlüssel aus der Datei laden oder neu erzeugen und mit Rechten 0600 speichern."""
    if pfad.exists():
        return serialization.load_pem_private_key(pfad.read_bytes(), None)
    k = rsa.generate_private_key(public_exponent=65537, key_size=bits)
    pfad.write_bytes(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
                                     serialization.NoEncryption()))
    try:
        os.chmod(pfad, 0o600)
    except OSError:
        pass
    return k


def _sans(name, ips):
    """Subject Alternative Names: Name, ``name.local``, ``localhost`` und die IPs plus ``127.0.0.1`` (ohne Doppelte)."""
    dns = [name, f"{name}.local", "localhost"]
    return [x509.DNSName(d) for d in dict.fromkeys(dns)] + \
        [x509.IPAddress(ipaddress.ip_address(i)) for i in dict.fromkeys(list(ips) + ["127.0.0.1"])]


def erstellen(ordner, name=None, ips=None, erzwingen=False) -> dict:
    """CA und Server-Zertifikat in ``ordner`` anlegen bzw. das Server-Zertifikat bei Bedarf erneuern.

    name: Rechnername (Standard: Hostname); ips: IP-Adressen (Standard: :func:`eigene_ips`);
    erzwingen: Server-Zertifikat auf jeden Fall neu ausstellen. Eine vorhandene CA wird nie ersetzt.
    Rückgabe: ``{"ordner", "name", "ips", "neu"}`` – ``neu`` sagt, ob ein Zertifikat ausgestellt wurde
    (dann muss nginx bzw. der eingebaute Server neu laden).
    """
    ordner = Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    name = (name or socket.gethostname().split(".")[0] or "tapgrid").lower()
    ips = list(ips) if ips else eigene_ips()
    jetzt = datetime.now(timezone.utc)

    ca_key = _schluessel(ordner / "ca.key", 3072)
    if not (ordner / "ca.crt").exists():
        subj = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, f"tapGrid CA {name}")])
        ski = x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key())
        ca = (x509.CertificateBuilder().subject_name(subj).issuer_name(subj)
              .public_key(ca_key.public_key()).serial_number(x509.random_serial_number())
              .not_valid_before(jetzt - timedelta(minutes=5)).not_valid_after(jetzt + timedelta(days=3650))
              .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
              .add_extension(x509.KeyUsage(digital_signature=False, content_commitment=False, key_encipherment=False,
                                           data_encipherment=False, key_agreement=False, key_cert_sign=True,
                                           crl_sign=True, encipher_only=False, decipher_only=False), critical=True)
              .add_extension(ski, critical=False)
              .sign(ca_key, hashes.SHA256()))
        (ordner / "ca.crt").write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    ca = x509.load_pem_x509_certificate((ordner / "ca.crt").read_bytes())

    sans = _sans(name, ips)
    crt_pfad = ordner / "server.crt"
    if crt_pfad.exists() and (ordner / "server.key").exists() and not erzwingen:
        alt = x509.load_pem_x509_certificate(crt_pfad.read_bytes())
        try:
            vorhanden = set(map(str, alt.extensions.get_extension_for_class(x509.SubjectAlternativeName).value))
        except x509.ExtensionNotFound:
            vorhanden = set()
        gueltig_bis = alt.not_valid_after_utc if hasattr(alt, "not_valid_after_utc") else \
            alt.not_valid_after.replace(tzinfo=timezone.utc)
        if set(map(str, sans)) <= vorhanden and gueltig_bis - jetzt > timedelta(days=30):
            return {"ordner": ordner, "name": name, "ips": ips, "neu": False}
        try:                                         # bisherige IPs behalten (gekoppelte Handys, Clients)
            alte_ips = alt.extensions.get_extension_for_class(x509.SubjectAlternativeName).value \
                .get_values_for_type(x509.IPAddress)
            ips += [str(i) for i in alte_ips if str(i) not in ips and str(i) != "127.0.0.1"]
            sans = _sans(name, ips)
        except x509.ExtensionNotFound:
            pass
        (ordner / "server.key").unlink()
    key = _schluessel(ordner / "server.key", 2048)
    crt = (x509.CertificateBuilder()
           .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)]))
           .issuer_name(ca.subject).public_key(key.public_key()).serial_number(x509.random_serial_number())
           .not_valid_before(jetzt - timedelta(minutes=5)).not_valid_after(jetzt + timedelta(days=825))
           .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
           .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False, key_encipherment=True,
                                        data_encipherment=False, key_agreement=False, key_cert_sign=False,
                                        crl_sign=False, encipher_only=False, decipher_only=False), critical=True)
           .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
           .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
           .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
           .add_extension(x509.SubjectAlternativeName(sans), critical=False)
           .sign(ca_key, hashes.SHA256()))
    crt_pfad.write_bytes(crt.public_bytes(serialization.Encoding.PEM))
    return {"ordner": ordner, "name": name, "ips": ips, "neu": True}


def main():
    """Kommandozeile; gibt Ergebnis und Pfad des Stammzertifikats aus."""
    ap = argparse.ArgumentParser(description="CA und Server-Zertifikat für tapGrid")
    ap.add_argument("--ordner", default=os.environ.get("TLS_DIR", "/etc/tapgrid/tls"))
    ap.add_argument("--name", default=None, help="Rechnername (Standard: dieser Rechner)")
    ap.add_argument("--ip", action="append", help="IP-Adresse (mehrfach möglich; Standard: automatisch)")
    ap.add_argument("--neu", action="store_true", help="Server-Zertifikat auf jeden Fall neu ausstellen")
    a = ap.parse_args()
    e = erstellen(a.ordner, a.name, a.ip, a.neu)
    print(("Neu ausgestellt" if e["neu"] else "Server-Zertifikat passt noch") +
          f": {e['name']} {' '.join(e['ips'])}  ->  {e['ordner']}")
    print(f"Stammzertifikat für Clients und Handys: {Path(e['ordner']) / 'ca.crt'}")


if __name__ == "__main__":
    main()
