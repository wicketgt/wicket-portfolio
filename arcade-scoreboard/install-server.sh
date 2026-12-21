#!/usr/bin/env bash
# Install the scoreboard server on your always-on PC / Pi (Linux).
# Usage:  ./install-server.sh [install_dir]
# Env:    SCOREBOARD_PORT (8765), CABINET_TOKEN / ADMIN_TOKEN to preset secrets.
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR="${1:-$HOME/arcade-scoreboard-server}"
PORT="${SCOREBOARD_PORT:-8765}"
ENV_FILE="$HOME/.config/arcade-scoreboard/server.env"
UNIT_FILE="$HOME/.config/systemd/user/arcade-scoreboard.service"

command -v python3 >/dev/null || { echo "ERROR: python3 not found. Install it first (Arch: sudo pacman -S python; Pi OS: sudo apt install python3)"; exit 1; }
command -v systemctl >/dev/null || { echo "ERROR: systemctl not found (systemd user services unavailable on this system)."; exit 1; }

mkdir -p "$INSTALL_DIR" "$(dirname "$ENV_FILE")" "$(dirname "$UNIT_FILE")"
INSTALL_DIR="$(cd "$INSTALL_DIR" && pwd)"   # absolutize for the systemd unit
cp "$SRC_DIR/server/score_server.py" "$INSTALL_DIR/"
rm -rf "$INSTALL_DIR/web"
cp -r "$SRC_DIR/server/web" "$INSTALL_DIR/web"
cp "$SRC_DIR/server/arcade-scoreboard.service" "$UNIT_FILE"
sed -i "s#%h/arcade-scoreboard-server#$INSTALL_DIR#g" "$UNIT_FILE"
echo "Installed server code -> $INSTALL_DIR"

if [[ ! -f "$ENV_FILE" ]]; then
  gen_token() { openssl rand -hex 16 2>/dev/null || head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n'; }
  CABINET_TOKEN="${CABINET_TOKEN:-$(gen_token)}"
  ADMIN_TOKEN="${ADMIN_TOKEN:-$(gen_token)}"
  cat > "$ENV_FILE" <<EOF
SCOREBOARD_HOST=0.0.0.0
SCOREBOARD_PORT=$PORT
CABINET_TOKEN=$CABINET_TOKEN
ADMIN_TOKEN=$ADMIN_TOKEN
EOF
  chmod 600 "$ENV_FILE"
  echo "Wrote $ENV_FILE"
  echo "  CABINET_TOKEN=$CABINET_TOKEN   <- paste this into the cabinet config.json"
  echo "  ADMIN_TOKEN  =$ADMIN_TOKEN"
else
  echo "Keeping existing $ENV_FILE"
fi

systemctl --user daemon-reload
systemctl --user enable --now arcade-scoreboard.service \
  || echo "WARNING: could not start the service (see the error above)."
sleep 1
if systemctl --user --no-pager --full status arcade-scoreboard.service >/dev/null 2>&1; then
  echo "Server is running: http://localhost:$PORT"
else
  echo "WARNING: service not running yet. Logs: journalctl --user -u arcade-scoreboard -n 50"
fi
command -v tailscale >/dev/null && echo "This machine on your tailnet: http://$(tailscale ip -4 2>/dev/null | head -1):$PORT"
echo "Next: install the cabinet side (see README) and point it at this machine."
