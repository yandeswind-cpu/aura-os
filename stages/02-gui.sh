#!/usr/bin/env bash
# Stage 02: Wayland graphics stack (labwc), desktop apps and the Aura shell.
set -euo pipefail

PROJECT_ROOT="${PROJECT_ROOT:?run through build.sh}"
# shellcheck source=../lib/common.sh
. "$PROJECT_ROOT/lib/common.sh"

: "${ROOTFS:?}"

enter_chroot_mounts
trap leave_chroot_mounts EXIT

log "stage 02: graphics stack and Aura shell"

# --- packages ----------------------------------------------------------------
# labwc      lightweight Wayland compositor (windows, workspaces, keybinds)
# swaybg     wallpaper
# foot       terminal, mousepad editor, netsurf-gtk browser
# xwayland   runs X11 apps under labwc
# Aura Files is our own GTK4 file manager (shell/aura/files.py)
# gtk4 + gi  the Aura shell is written in Python with GTK4
# kernel     Debian arm64 kernel: bcm2712 (Raspberry Pi 5) + virt (QEMU) + device trees
# firmware   raspi-firmware (start4.elf/fixup4.dat), firmware-brcm80211 (Wi-Fi on Pi)
# gcc + wayland headers  build aura-toplevel, removed again below
run_chroot 'apt-get update -q'
run_chroot 'apt-get install -y --no-install-recommends \
    linux-image-arm64 \
    labwc swaybg foot mousepad netsurf-gtk xwayland wl-clipboard grim \
    libgl1-mesa-dri adwaita-icon-theme librsvg2-common fonts-inter fonts-dejavu-core \
    python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-4.0 libgtk4-layer-shell0 gir1.2-gtk4layershell-1.0 \
    firmware-brcm80211 raspi-firmware alsa-utils alsa-ucm-conf \
    gcc libc6-dev libwayland-dev libwayland-bin python3-pil'

# --- Aura shell sources ------------------------------------------------------
install -d "$ROOTFS/usr/lib/aura" "$ROOTFS/usr/bin" "$ROOTFS/usr/share/aura"
rm -rf "$ROOTFS/usr/lib/aura/aura"
cp -a "$PROJECT_ROOT/shell/aura" "$ROOTFS/usr/lib/aura/aura"
find "$ROOTFS/usr/lib/aura" -name '__pycache__' -type d -prune -exec rm -rf {} +
cp "$PROJECT_ROOT/shell/aura/style.css" "$ROOTFS/usr/lib/aura/aura.css"
cp "$PROJECT_ROOT/shell/wallpaper/make_wallpaper.py" "$ROOTFS/usr/lib/aura/make_wallpaper.py"
chmod 0644 "$ROOTFS/usr/lib/aura/aura.css" "$ROOTFS/usr/lib/aura/make_wallpaper.py"
# Wallpaper is drawn by a script (python3-pil is a build-only dependency).
run_chroot 'python3 /usr/lib/aura/make_wallpaper.py /usr/share/aura/wallpaper.png'
chmod 0644 "$ROOTFS/usr/share/aura/wallpaper.png"

# gtk4-layer-shell must be loaded before libwayland-client (loaded by GTK4),
# otherwise gtk_layer_init_for_window() fails and the panel/menu become plain
# floating windows instead of Wayland layer surfaces. LD_PRELOAD does that.
cat > "$ROOTFS/usr/bin/aura-panel" <<'EOF'
#!/bin/sh
# Aura panel launcher
if [ -n "${WAYLAND_DISPLAY:-}" ]; then
    for lib in /usr/lib/*/libgtk4-layer-shell.so.0 /usr/lib/libgtk4-layer-shell.so.0; do
        if [ -e "$lib" ]; then
            LD_PRELOAD="$lib${LD_PRELOAD:+:$LD_PRELOAD}"
            export LD_PRELOAD
            break
        fi
    done
fi
PYTHONPATH="/usr/lib/aura${PYTHONPATH:+:$PYTHONPATH}" exec /usr/bin/python3 -m aura.panel "$@"
EOF
cat > "$ROOTFS/usr/bin/aura-menu" <<'EOF'
#!/bin/sh
# Aura application menu launcher
if [ -n "${WAYLAND_DISPLAY:-}" ]; then
    for lib in /usr/lib/*/libgtk4-layer-shell.so.0 /usr/lib/libgtk4-layer-shell.so.0; do
        if [ -e "$lib" ]; then
            LD_PRELOAD="$lib${LD_PRELOAD:+:$LD_PRELOAD}"
            export LD_PRELOAD
            break
        fi
    done
fi
PYTHONPATH="/usr/lib/aura${PYTHONPATH:+:$PYTHONPATH}" exec /usr/bin/python3 -m aura.menu "$@"
EOF
install -m 0755 "$PROJECT_ROOT/shell/session/aura-session" "$ROOTFS/usr/bin/aura-session"

# Aura Settings (sound, brightness, Wi-Fi, language)
cat > "$ROOTFS/usr/bin/aura-settings" <<'EOF'
#!/bin/sh
# Aura Settings launcher
PYTHONPATH="/usr/lib/aura${PYTHONPATH:+:$PYTHONPATH}" exec /usr/bin/python3 -m aura.settings "$@"
EOF
# Aura Files (file manager)
cat > "$ROOTFS/usr/bin/aura-files" <<'EOF'
#!/bin/sh
# Aura Files launcher
PYTHONPATH="/usr/lib/aura${PYTHONPATH:+:$PYTHONPATH}" exec /usr/bin/python3 -m aura.files "$@"
EOF
# Aura Welcome (first-run wizard: language, user name, password)
cat > "$ROOTFS/usr/bin/aura-welcome" <<'EOF'
#!/bin/sh
# Aura Welcome launcher
PYTHONPATH="/usr/lib/aura${PYTHONPATH:+:$PYTHONPATH}" exec /usr/bin/python3 -m aura.welcome "$@"
EOF
install -d "$ROOTFS/usr/share/applications"
install -m 0644 "$PROJECT_ROOT/shell/desktop/aura-settings.desktop" "$ROOTFS/usr/share/applications/aura-settings.desktop"
install -m 0644 "$PROJECT_ROOT/shell/desktop/aura-files.desktop" "$ROOTFS/usr/share/applications/aura-files.desktop"
install -m 0644 "$PROJECT_ROOT/shell/pinned.conf" "$ROOTFS/usr/share/aura/pinned.conf"
install -m 0755 "$PROJECT_ROOT/shell/helpers/aura-set-brightness" "$ROOTFS/usr/bin/aura-set-brightness"
install -m 0755 "$PROJECT_ROOT/shell/helpers/aura-set-locale" "$ROOTFS/usr/bin/aura-set-locale"
install -m 0755 "$PROJECT_ROOT/shell/helpers/aura-welcome-apply" "$ROOTFS/usr/bin/aura-welcome-apply"
install -m 0755 "$PROJECT_ROOT/shell/helpers/aura-welcome-cleanup" "$ROOTFS/usr/bin/aura-welcome-cleanup"
chmod 0755 "$ROOTFS/usr/bin/aura-panel" "$ROOTFS/usr/bin/aura-menu" "$ROOTFS/usr/bin/aura-settings" "$ROOTFS/usr/bin/aura-files" "$ROOTFS/usr/bin/aura-welcome"

# Remove the old default account on the first boot after the welcome wizard.
install -m 0644 "$PROJECT_ROOT/shell/systemd/aura-welcome-cleanup.service" "$ROOTFS/etc/systemd/system/aura-welcome-cleanup.service"
run_chroot 'systemctl enable aura-welcome-cleanup.service >/dev/null'
rm -f "$ROOTFS/var/lib/aura/welcome-done" "$ROOTFS/var/lib/aura/old-user" "$ROOTFS/var/lib/aura/lock"

# --- labwc configuration and Aura theme --------------------------------------
install -d "$ROOTFS/etc/xdg/labwc" "$ROOTFS/usr/share/themes/Aura/labwc"
cp "$PROJECT_ROOT"/shell/labwc/* "$ROOTFS/etc/xdg/labwc/"
chmod 0755 "$ROOTFS/etc/xdg/labwc/autostart" "$ROOTFS/etc/xdg/labwc/shutdown"
chmod 0644 "$ROOTFS"/etc/xdg/labwc/rc.xml "$ROOTFS"/etc/xdg/labwc/menu.xml "$ROOTFS"/etc/xdg/labwc/environment
cp "$PROJECT_ROOT"/shell/theme/Aura/labwc/* "$ROOTFS/usr/share/themes/Aura/labwc/"
chmod 0644 "$ROOTFS"/usr/share/themes/Aura/labwc/*

# --- aura-toplevel: bridge from labwc window list to the panel ---------------
install -d "$ROOTFS/tmp/aura-build"
cp "$PROJECT_ROOT/shell/aura-toplevel/main.c" "$ROOTFS/tmp/aura-build/"
cp "$PROJECT_ROOT/shell/aura-toplevel/wlr-foreign-toplevel-management-unstable-v1.xml" "$ROOTFS/tmp/aura-build/"
run_chroot '
    cd /tmp/aura-build
    wayland-scanner client-header wlr-foreign-toplevel-management-unstable-v1.xml protocol.h
    wayland-scanner private-code wlr-foreign-toplevel-management-unstable-v1.xml protocol.c
    gcc -O2 -Wall -Wextra -Wno-unused-parameter -o /usr/bin/aura-toplevel main.c protocol.c -lwayland-client
    chmod 0755 /usr/bin/aura-toplevel
    cd /
    rm -rf /tmp/aura-build
'

# --- remove build-only packages ----------------------------------------------
run_chroot 'apt-get purge -y gcc libc6-dev libwayland-dev libwayland-bin python3-pil >/dev/null && apt-get autoremove -y >/dev/null'
run_chroot 'apt-get clean && rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*.deb'

log "stage 02: Aura shell installed"
