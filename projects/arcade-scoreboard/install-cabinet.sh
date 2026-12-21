#!/usr/bin/env bash
# Install the scoreboard on the Arch Linux arcade cabinet.
# Usage: ./install-cabinet.sh [install_dir] [--skip-packages] [--no-esde] [--no-service]
# Env:   SERVER_URL=http://100.x.x.x:8765 API_TOKEN=...   (written into config.json)
#        ES_DE_HOME=~/ES-DE ROM_DIRECTORY=~/ROMs          (if your ES-DE lives elsewhere)
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR=""
SKIP_PACKAGES=0; NO_ESDE=0; NO_SERVICE=0
for arg in "$@"; do
  case "$arg" in
    --skip-packages) SKIP_PACKAGES=1 ;;
    --no-esde) NO_ESDE=1 ;;
    --no-service) NO_SERVICE=1 ;;
    *) INSTALL_DIR="$arg" ;;
  esac
done
INSTALL_DIR="${INSTALL_DIR:-$HOME/arcade-scoreboard}"
CABINET_DIR="$INSTALL_DIR/cabinet"

command -v python3 >/dev/null || { echo "ERROR: python3 not found (Arch: sudo pacman -S python)"; exit 1; }

if [[ "$SKIP_PACKAGES" -eq 0 ]] && command -v pacman >/dev/null; then
  echo "Installing python-pygame (the only cabinet dependency)..."
  sudo pacman -S --needed --noconfirm python-pygame || echo "WARNING: pacman failed - install python-pygame manually, or the UI will refuse to start."
fi

mkdir -p "$CABINET_DIR"
INSTALL_DIR="$(cd "$CABINET_DIR/.." && pwd)"   # absolutize for the systemd unit + launcher script
CABINET_DIR="$INSTALL_DIR/cabinet"
cp -r "$SRC_DIR/cabinet/." "$CABINET_DIR/"
echo "Installed cabinet code -> $CABINET_DIR"

CONFIG="$CABINET_DIR/config.json"
[[ -f "$CONFIG" ]] || cp "$CABINET_DIR/config.example.json" "$CONFIG"
if [[ -n "${SERVER_URL:-}" || -n "${API_TOKEN:-}" ]]; then
  SERVER_URL="${SERVER_URL:-}" API_TOKEN="${API_TOKEN:-}" python3 - "$CONFIG" <<'PY'
import json, os, sys
path = sys.argv[1]
with open(path, encoding="utf-8") as fh:
    cfg = json.load(fh)
if os.environ.get("SERVER_URL"):
    cfg["server_url"] = os.environ["SERVER_URL"]
if os.environ.get("API_TOKEN"):
    cfg["api_token"] = os.environ["API_TOKEN"]
with open(path, "w", encoding="utf-8") as fh:
    json.dump(cfg, fh, indent=2)
    fh.write("\n")
print(f"Updated {path}: server_url={cfg.get('server_url')} token={'set' if cfg.get('api_token') else 'NOT set'}")
PY
else
  echo "NOTE: edit $CONFIG - set server_url (your server's Tailscale IP/hostname) and api_token (from the server install)."
fi

if [[ "$NO_ESDE" -eq 0 ]]; then
  ES_DIR="${ES_DE_HOME:-$HOME/ES-DE}"
  ROM_DIR="${ROM_DIRECTORY:-$HOME/ROMs}"
  mkdir -p "$ES_DIR/custom_systems" "$ROM_DIR/scoreboard"
  cat > "$ROM_DIR/scoreboard/Scoreboard.sh" <<EOF
#!/bin/sh
exec python3 "$CABINET_DIR/arcade_ui.py" --config "$CONFIG"
EOF
  chmod +x "$ROM_DIR/scoreboard/Scoreboard.sh"
  SYSTEMS_XML="$ES_DIR/custom_systems/es_systems.xml"
  python3 "$CABINET_DIR/esde_merge.py" "$SYSTEMS_XML"
  echo "ES-DE: restart ES-DE (or press F5 to refresh) - a 'Scoreboard' system should appear."
  echo "       If your ROM directory is not $ROM_DIR, re-run with ROM_DIRECTORY=<your roms dir>."
fi

if [[ "$NO_SERVICE" -eq 0 ]] && command -v systemctl >/dev/null; then
  mkdir -p "$HOME/.config/systemd/user"
  cp "$CABINET_DIR/arcade-scoreboard-sync.service" "$HOME/.config/systemd/user/"
  sed -i "s#%h/arcade-scoreboard#$INSTALL_DIR#g" "$HOME/.config/systemd/user/arcade-scoreboard-sync.service"
  systemctl --user daemon-reload
  systemctl --user enable --now arcade-scoreboard-sync.service \
    && echo "Sync service enabled (pushes scores home + watches save files, even while ES-DE games run)." \
    || echo "WARNING: could not enable sync service - scores still save locally and sync whenever the Scoreboard app is open. Logs: journalctl --user -u arcade-scoreboard-sync -n 50"
fi

cat <<EOF

Done. Test it now:
  python3 "$CABINET_DIR/sync_client.py" --config "$CONFIG" --once
  python3 "$CABINET_DIR/arcade_ui.py" --config "$CONFIG" --calibrate   # map your joystick buttons here
  python3 "$CABINET_DIR/arcade_ui.py" --config "$CONFIG" --windowed    # look around (arrows/Enter/Esc work too)
EOF
