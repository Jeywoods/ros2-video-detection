#!/bin/bash
# Ключи и конфиги для локального WireGuard-сервера.
set -euo pipefail
umask 077
cd /lab
mkdir -p wg
if [[ -e wg/server.conf ]]; then echo 'wg/server.conf уже есть, ничего не меняю'; exit 0; fi
S=$(wg genkey); T=$(wg genkey); L=$(wg genkey)
pub() { echo "$1" | wg pubkey; }
cat > wg/server.conf <<CONF
[Interface]
PrivateKey = $S
Address = 10.10.0.1/24
ListenPort = 51820

[Peer]
PublicKey = $(pub "$T")
AllowedIPs = 10.10.0.3/32

[Peer]
PublicKey = $(pub "$L")
AllowedIPs = 10.10.0.4/32
CONF
client() {
cat > "wg/$1.conf" <<CONF
[Interface]
PrivateKey = $2
Address = $3/32

[Peer]
PublicKey = $(pub "$S")
Endpoint = wg-server:51820
AllowedIPs = 10.10.0.0/24
PersistentKeepalive = 25
CONF
}
client talker "$T" 10.10.0.3
client listener "$L" 10.10.0.4
echo 'Готово: lab/wg/'
