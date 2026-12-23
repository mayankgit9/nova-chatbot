#!/usr/bin/env bash
# Start Nova's Playwright browser server inside GitHub Codespaces.
#
# Before first run, set these as Codespaces secrets (github.com ->
# Settings -> Codespaces -> Secrets), OR export them in this terminal:
#   NOVA_BROWSER_TOKEN      any secret you invent (paste same value in Nova)
#   SUPABASE_URL            https://kwavmbowgvgphaccrqlc.supabase.co
#   SUPABASE_SERVICE_KEY    Supabase Dashboard -> Project Settings -> API ->
#                           service_role key (login vault; NEVER put in Nova/git)
#
# Then:  bash agent/codespace-start.sh
# Open the PORTS tab, copy the https URL for port 8765 (Visibility: Public),
# and paste it into Nova -> Settings -> Playwright server URL.
set -euo pipefail
cd "$(dirname "$0")"

export NOVA_BROWSER_PORT="${NOVA_BROWSER_PORT:-8765}"
export SUPABASE_URL="${SUPABASE_URL:-https://kwavmbowgvgphaccrqlc.supabase.co}"
# SUPABASE_SERVICE_KEY + NOVA_BROWSER_TOKEN should come from Codespaces secrets.
if [ -z "${NOVA_BROWSER_TOKEN:-}" ]; then
  echo "⚠️  NOVA_BROWSER_TOKEN is not set — anyone who finds the URL could use your server."
  echo "   Create it: github.com -> Settings -> Codespaces -> New secret: NOVA_BROWSER_TOKEN"
  if [ -t 0 ]; then
    read -rsp "Or type a token now (Enter for none): " NOVA_BROWSER_TOKEN || true
    echo
    export NOVA_BROWSER_TOKEN
  else
    echo "   (non-interactive auto-start: continuing without token — set the secret!) "
  fi
fi
if [ -z "${SUPABASE_SERVICE_KEY:-}" ]; then
  echo "ℹ️  SUPABASE_SERVICE_KEY not set — logins will only live on this Codespace's disk."
  echo "   For permanent logins across restarts, add it as a Codespaces secret."
fi

echo "🎭 Nova Playwright server starting on port ${NOVA_BROWSER_PORT} ..."
echo "   -> Open VS Code PORTS tab and copy the Public https URL for ${NOVA_BROWSER_PORT}"
echo "   -> Paste it in Nova: Settings -> Playwright browser server URL"
echo "   -> Keep this Codespace running while you browse with Nova (60 free hrs/month)."
exec python3 server.py
