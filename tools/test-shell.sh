#!/usr/bin/env bash
# Run the Aura shell straight from shell/ on a Linux development machine,
# without building an image. Needs GTK4 + PyGObject + gtk4-layer-shell:
#   sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-4.0 \
#        libgtk4-layer-shell0 gir1.2-gtk4layershell-1.0 adwaita-icon-theme \
#        fonts-inter fonts-dejavu-core
#
#   tools/test-shell.sh panel    start the panel (layer-shell on Wayland, a window on X11)
#   tools/test-shell.sh menu     open the application menu window
#   tools/test-shell.sh settings open the Aura Settings window
#   tools/test-shell.sh files    open the Aura Files window
#   tools/test-shell.sh welcome  open the Aura Welcome wizard window
#   tools/test-shell.sh xvfb    start both under Xvfb, save out/shell-xvfb.png and quit
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"

MODE="${1:-panel}"
export PYTHONPATH="$ROOT/shell${PYTHONPATH:+:$PYTHONPATH}"

# On Wayland, gtk4-layer-shell must be loaded before libwayland-client (which GTK4
# pulls in), otherwise gtk_layer_init_for_window() fails and the panel/menu open as
# plain floating windows. The installed launchers do the same with LD_PRELOAD.
if [ -n "${WAYLAND_DISPLAY:-}" ]; then
    for lib in /usr/lib/*/libgtk4-layer-shell.so.0 /usr/lib/libgtk4-layer-shell.so.0; do
        if [ -e "$lib" ]; then
            export LD_PRELOAD="$lib${LD_PRELOAD:+:$LD_PRELOAD}"
            break
        fi
    done
fi

if [ "$MODE" = "xvfb" ]; then
    if ! command -v xvfb-run >/dev/null 2>&1; then
        echo "aura: xvfb-run not found - install xvfb" >&2
        exit 1
    fi
    if ! command -v import >/dev/null 2>&1; then
        echo "aura: ImageMagick 'import' not found - install imagemagick (or use panel/menu on a real display)" >&2
        exit 1
    fi
    mkdir -p "$ROOT/out"
    cat > "$ROOT/out/test-shell-xvfb.sh" <<'EOF'
#!/bin/sh
python3 -m aura.panel >/dev/null 2>&1 &
PANEL=$!
sleep 4
import -window root "$AURA_SHOT_PANEL"
python3 -m aura.menu >/dev/null 2>&1 &
MENU=$!
sleep 4
import -window root "$AURA_SHOT_MENU"
kill "$MENU" "$PANEL" 2>/dev/null
EOF
    chmod +x "$ROOT/out/test-shell-xvfb.sh"
    export AURA_SHOT_PANEL="$ROOT/out/shell-panel-xvfb.png"
    export AURA_SHOT_MENU="$ROOT/out/shell-menu-xvfb.png"
    xvfb-run -a -s "-screen 0 1440x900x24" "$ROOT/out/test-shell-xvfb.sh"
    echo "saved: $AURA_SHOT_PANEL"
    echo "saved: $AURA_SHOT_MENU"
    exit 0
fi

if [ -z "${WAYLAND_DISPLAY:-}" ] && [ -z "${DISPLAY:-}" ]; then
    echo "aura: no display found. Use 'tools/test-shell.sh xvfb' or run inside a graphical session." >&2
    exit 1
fi

case "$MODE" in
    panel)    exec python3 -m aura.panel ;;
    menu)     exec python3 -m aura.menu ;;
    settings) exec python3 -m aura.settings ;;
    files)    exec python3 -m aura.files ;;
    welcome)  exec python3 -m aura.welcome ;;
    *)        echo "usage: tools/test-shell.sh [panel|menu|settings|files|welcome|xvfb]" >&2; exit 2 ;;
esac
