#!/usr/bin/env bash
# Nova Browser Server — one-command install on a free VM
# (Oracle Cloud Always Free recommended: cloud.oracle.com -> sign up ->
#  create VM.Standard.A1.Flex or E2.1.Micro, Ubuntu 22.04/24.04)
#
# Usage ON the VM:
#   git clone https://github.com/mayankgit9/nova-chatbot.git ~/nova
#   cd ~/nova/agent && bash install.sh
# It asks for a secret token, installs Playwright + Chromium, and sets up
# a systemd service that restarts automatically. Done in ~5 minutes.
set -euo pipefail
cd "$(dirname "$0")"

echo "=== Nova Browser Server installer ==="
sudo apt-get update -y
sudo apt-get install -y python3 python3-pip python3-venv git curl

python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install playwright flask openai
playwright install --with-deps chromium

if [ -z "${NOVA_BROWSER_TOKEN:-}" ]; then
  read -rsp "Choose a secret token for this browser server (you will paste this in Nova Settings): " NOVA_BROWSER_TOKEN
  echo
fi
mkdir -p profiles
printf 'NOVA_BROWSER_TOKEN=%s\nNOVA_BROWSER_PORT=8765\n' "$NOVA_BROWSER_TOKEN" > .env
chmod 600 .env

cat > /tmp/nova-browser.service <<EOF
[Unit]
Description=Nova Playwright Browser Server
After=network.target

[Service]
Type=simple
WorkingDirectory=$PWD
EnvironmentFile=$PWD/.env
ExecStart=$PWD/.venv/bin/python server.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
sudo cp /tmp/nova-browser.service /etc/systemd/system/nova-browser.service
sudo systemctl daemon-reload
sudo systemctl enable --now nova-browser
sleep 2

IP=$(curl -s ifconfig.me || hostname -I | awk '{print $1}')
echo
echo "✅ Nova Browser Server is running!"
echo "   Local check : curl http://127.0.0.1:8765/health"
echo "   Server IP   : $IP"
echo "   Token       : (the one you just entered)"
echo
echo "Next steps:"
echo "1) In Oracle Cloud console, open port 8765 in the VM's Security List / NSG."
echo "2) For HTTPS (strongly recommended): put Caddy in front, e.g."
echo "     sudo apt install caddy && echo 'browser.yourdomain.com { reverse_proxy 127.0.0.1:8765 }' | sudo tee -a /etc/caddy/Caddyfile && sudo systemctl reload caddy"
echo "   No domain? Use a free tunnel: cloudflare tunnel / ngrok / Tailscale Funnel."
echo "3) In Nova: Settings -> 'Playwright browser server' -> paste URL + token -> Save."
echo "   Then ask Nova: 'Use Playwright browser to open ...' or tap 🌐 Playwright toggle."
