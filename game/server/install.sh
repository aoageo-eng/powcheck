#!/usr/bin/env bash
# Installerer spillserveren på Ubuntu 24.04 eller nyere.
# Bruk: sudo bash install.sh spill.powcheck.no
set -euo pipefail
DOMENE="${1:-}"; WS_VER="8.23.4"; WS_SHA="fCvBW950sCPQdxt9hnxMvBNfEuoVX+yoX47AfFV1lrNkH2UVa51ek9M44MbNYqJ8yL6akB3JNdzSYGjeDv3DMw=="
[[ $EUID -eq 0 ]] || { echo "Kjør med sudo."; exit 1; }
[[ "$DOMENE" =~ ^[a-z0-9.-]+\.[a-z]+$ ]] || { echo "Bruk: sudo bash install.sh spill.powcheck.no"; exit 1; }
for p in 80 443; do
  if ss -ltnpH "sport = :$p" | grep -v caddy | grep -q .; then echo "Port $p er i bruk av et annet program. Avbryter uten å endre noe."; exit 1; fi
done
if [[ -f /etc/systemd/system/kraton.service ]]; then :; elif ss -ltnH "sport = :8787" | grep -q .; then echo "Port 8787 er i bruk. Avbryter."; exit 1; fi

apt-get update -q && apt-get install -y -q nodejs caddy git curl
NODE=$(node -p 'process.versions.node.split(".")[0]')
(( NODE >= 18 )) || { echo "Node $NODE er for gammel. Bruk Ubuntu 24.04 eller nyere."; exit 1; }

DIR=/opt/kraton
if [[ -d $DIR/.git ]]; then git -C $DIR pull -q --ff-only
else git clone -q --depth 1 --filter=blob:none --sparse https://github.com/aoageo-eng/powcheck $DIR; git -C $DIR sparse-checkout set game; fi

TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
curl -fsSL -o "$TMP/ws.tgz" "https://registry.npmjs.org/ws/-/ws-$WS_VER.tgz"
[[ "$(openssl dgst -sha512 -binary "$TMP/ws.tgz" | base64 -w0)" == "$WS_SHA" ]] || { echo "Feil sjekksum på ws-pakken. Avbryter."; exit 1; }
rm -rf $DIR/game/server/node_modules/ws; mkdir -p $DIR/game/server/node_modules/ws
tar xzf "$TMP/ws.tgz" -C $DIR/game/server/node_modules/ws --strip-components=1

cat > /etc/systemd/system/kraton.service <<U
[Unit]
Description=Kraton spillserver
After=network.target
[Service]
ExecStart=/usr/bin/node --max-old-space-size=180 $DIR/game/server/server.mjs
Environment=PORT=8787 HOST=127.0.0.1 TRUST_PROXY=1 MAX_ROOMS=3
DynamicUser=yes
Restart=always
RestartSec=3
MemoryMax=300M
CPUQuota=70%
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
[Install]
WantedBy=multi-user.target
U
mkdir -p /etc/caddy/conf.d
printf '%s {\n\treverse_proxy 127.0.0.1:8787\n}\n' "$DOMENE" > /etc/caddy/conf.d/kraton.caddy
grep -qF 'import /etc/caddy/conf.d/*.caddy' /etc/caddy/Caddyfile || printf '\nimport /etc/caddy/conf.d/*.caddy\n' >> /etc/caddy/Caddyfile
if command -v ufw >/dev/null && ufw status | grep -q '^Status: active'; then ufw allow 80/tcp; ufw allow 443/tcp; fi
systemctl daemon-reload; systemctl enable -q kraton caddy; systemctl restart kraton; systemctl reload-or-restart caddy
sleep 2; curl -fsS http://127.0.0.1:8787/helse && echo && echo "Ferdig. Test https://$DOMENE/helse når DNS peker hit."
