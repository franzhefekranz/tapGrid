#!/bin/sh
# Erzeugt eine eigene Zertifizierungsstelle (CA) und ein Server-Zertifikat für HTTPS.
#
#   sudo sh tools/zertifikat.sh tapgrid 192.168.178.50
#
# Ergebnis in /etc/tapgrid/tls/:
#   ca.crt      -> auf die Client-Terminals kopieren (config.ini: ca_datei) und auf Büro-PCs
#                  als vertrauenswürdige Stammzertifizierungsstelle importieren
#   ca.key      -> geheim halten, nur zum Erneuern nötig
#   server.crt, server.key -> von nginx benutzt
# Das Server-Zertifikat gilt 825 Tage (Höchstwert, den Browser akzeptieren); danach Skript erneut
# ausführen – die CA (10 Jahre) bleibt erhalten, Clients müssen nichts ändern.
set -e
NAME="${1:-tapgrid}"
IP="${2:-$(hostname -I | awk '{print $1}')}"
DIR="${TLS_DIR:-/etc/tapgrid/tls}"
mkdir -p "$DIR"
cd "$DIR"

if [ ! -f ca.key ]; then
  openssl req -x509 -newkey rsa:3072 -nodes -days 3650 -keyout ca.key -out ca.crt \
    -subj "/CN=tapGrid CA $NAME" \
    -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
    -addext "keyUsage=critical,keyCertSign,cRLSign" \
    -addext "subjectKeyIdentifier=hash"
  chmod 600 ca.key
fi

cat > server.ext <<EOF
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
extendedKeyUsage=serverAuth
subjectAltName=DNS:$NAME,DNS:$NAME.local,DNS:localhost,IP:$IP,IP:127.0.0.1
EOF
openssl req -newkey rsa:2048 -nodes -keyout server.key -out server.csr -subj "/CN=$NAME"
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 825 \
  -extfile server.ext -out server.crt
chmod 600 server.key
rm -f server.csr
echo
echo "Fertig: https://$NAME.local  bzw.  https://$IP"
echo "Stammzertifikat für Clients und PCs: $DIR/ca.crt"
openssl x509 -in server.crt -noout -subject -enddate -ext subjectAltName
