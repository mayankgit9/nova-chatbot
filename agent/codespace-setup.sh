#!/usr/bin/env bash
# One-time Codespaces setup (runs automatically when the Codespace is created).
# Installs Nova's Playwright server dependencies + Chromium (~3-5 min first time).
set -euo pipefail
cd "$(dirname "$0")/.."
echo "=== Nova Playwright server: installing dependencies ==="
python3 -m pip install --upgrade pip
python3 -m pip install -r agent/requirements.txt
python3 -m playwright install --with-deps chromium
mkdir -p agent/profiles
echo "✅ Setup done. Start the server with:  bash agent/codespace-start.sh"
