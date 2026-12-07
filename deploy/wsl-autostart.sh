#!/usr/bin/env bash
# Start the tracker in the background when you log in to Windows (WSL only).
#   deploy/wsl-autostart.sh install     deploy/wsl-autostart.sh remove
# Output goes to data/server.log. Run "install" again if you change how Python is set up.
set -euo pipefail
folder="$(cd "$(dirname "$0")/.." && pwd)"
appdata="$(cd /mnt/c && cmd.exe /c 'echo %APPDATA%' 2>/dev/null | tr -d '\r')"
target="$(wslpath "$appdata")/Microsoft/Windows/Start Menu/Programs/Startup/shiny-ball-tracker.vbs"

# Use the same Python setup as the README: a .venv, uv, or the system Python.
if [[ -x "$folder/.venv/bin/python" ]]; then
  command=".venv/bin/python app.py"
elif uv="$(command -v uv)"; then
  command="$uv run app.py"
else
  command="python3 app.py"
fi

case "${1:-}" in
  install)
    mkdir -p "$folder/data"
    # A hidden window (the 0) that runs the server; WSL stays up as long as it runs.
    printf 'CreateObject("WScript.Shell").Run "wsl.exe -d %s --cd ""%s"" -- bash -c ""%s >> data/server.log 2>&1""", 0, False\r\n' \
      "$WSL_DISTRO_NAME" "$folder" "$command" > "$target"
    echo "Installed: $target"
    echo "Runs: $command"
    ;;
  remove)
    rm -f "$target"
    echo "Removed. A server that is already running keeps running."
    ;;
  *)
    echo "Usage: $0 install|remove" >&2
    exit 1
    ;;
esac
