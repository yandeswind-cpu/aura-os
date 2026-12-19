#!/usr/bin/env bash
# Stage 01: configure the base system: apt sources, packages, time zone,
# host name, the Aura user, sudo rules and console autologin.
set -euo pipefail

PROJECT_ROOT="${PROJECT_ROOT:?run through build.sh}"
# shellcheck source=../lib/common.sh
. "$PROJECT_ROOT/lib/common.sh"

: "${ROOTFS:?}" "${AURA_USER:?}" "${AURA_PASSWORD:?}" "${AURA_HOSTNAME:?}" "${AURA_OS_NAME:?}" "${AURA_OS_VERSION:?}" "${AURA_TIMEZONE:?}"
: "${DEBIAN_SUITE:?}" "${DEBIAN_MIRROR:?}" "${DEBIAN_SECURITY_MIRROR:?}" "${DEBIAN_COMPONENTS:?}"

enter_chroot_mounts
trap leave_chroot_mounts EXIT

log "stage 01: base system configuration"

# --- apt ---------------------------------------------------------------------
APT_COMPONENTS="${DEBIAN_COMPONENTS//,/ }"
cat > "$ROOTFS/etc/apt/sources.list" <<EOF
deb $DEBIAN_MIRROR $DEBIAN_SUITE $APT_COMPONENTS
deb $DEBIAN_MIRROR $DEBIAN_SUITE-updates $APT_COMPONENTS
deb $DEBIAN_SECURITY_MIRROR $DEBIAN_SUITE-security $APT_COMPONENTS
EOF
rm -f "$ROOTFS"/etc/apt/sources.list.d/*.sources "$ROOTFS"/etc/apt/sources.list.d/*.list 2>/dev/null || true

run_chroot 'apt-get update -q'
run_chroot 'apt-get install -y --no-install-recommends \
    systemd-sysv dbus dbus-user-session \
    sudo network-manager wpasupplicant rfkill iproute2 iputils-ping \
    curl ca-certificates tzdata e2fsprogs systemd-timesyncd locales'

# --- identity ----------------------------------------------------------------
printf '%s\n' "$AURA_HOSTNAME" > "$ROOTFS/etc/hostname"
cat > "$ROOTFS/etc/hosts" <<EOF
127.0.0.1      localhost
127.0.1.1      $AURA_HOSTNAME
::1            localhost ip6-localhost ip6-loopback
EOF

ln -sf "/usr/share/zoneinfo/$AURA_TIMEZONE" "$ROOTFS/etc/localtime"
printf '%s\n' "$AURA_TIMEZONE" > "$ROOTFS/etc/timezone"

# Locales offered in Settings → Language: Russian, English, German, French.
cat > "$ROOTFS/etc/locale.gen" <<'EOF'
en_US.UTF-8 UTF-8
ru_RU.UTF-8 UTF-8
de_DE.UTF-8 UTF-8
fr_FR.UTF-8 UTF-8
EOF
run_chroot 'locale-gen'
printf 'LANG=ru_RU.UTF-8\n' > "$ROOTFS/etc/default/locale"
printf 'LANG=ru_RU.UTF-8\n' > "$ROOTFS/etc/locale.conf"

cat > "$ROOTFS/etc/aura-os-release" <<EOF
NAME="$AURA_OS_NAME"
VERSION="$AURA_OS_VERSION"
ID=aura-os
ID_LIKE=debian
PRETTY_NAME="$AURA_OS_NAME $AURA_OS_VERSION"
HOME_URL="https://example.invalid/aura-os"
EOF

# --- user --------------------------------------------------------------------
# Make sure the desktop groups exist, then create the user.
run_chroot 'for g in video render input audio netdev plugdev; do getent group "$g" >/dev/null || groupadd --system "$g"; done'
run_chroot "useradd --create-home --shell /bin/bash '$AURA_USER'"
run_chroot "usermod --append --groups sudo,video,render,input,audio,netdev,plugdev '$AURA_USER'"
printf '%s:%s\n' "$AURA_USER" "$AURA_PASSWORD" | chroot "$ROOTFS" /usr/sbin/chpasswd
printf 'root:%s\n' "$AURA_PASSWORD" | chroot "$ROOTFS" /usr/sbin/chpasswd

cat > "$ROOTFS/etc/sudoers.d/10-aura-user" <<EOF
# Aura OS: the desktop user can use sudo with a password.
$AURA_USER ALL=(ALL:ALL) ALL
EOF
cat > "$ROOTFS/etc/sudoers.d/20-aura-power" <<EOF
# Aura OS: power actions, brightness, locale, Wi-Fi and first-run setup need no password prompt.
$AURA_USER ALL=(root) NOPASSWD: /usr/bin/systemctl poweroff, /usr/bin/systemctl reboot, /usr/bin/systemctl suspend, /usr/bin/aura-set-brightness, /usr/bin/aura-set-locale, /usr/bin/nmcli, /usr/bin/aura-welcome-apply
EOF
chmod 0440 "$ROOTFS/etc/sudoers.d/10-aura-user" "$ROOTFS/etc/sudoers.d/20-aura-power"
run_chroot 'visudo -cf /etc/sudoers.d/10-aura-user >/dev/null && visudo -cf /etc/sudoers.d/20-aura-power >/dev/null'

# --- NetworkManager (nmcli is used by Settings → Wi-Fi) ----------------------
run_chroot 'systemctl enable NetworkManager.service'

# --- first-run welcome marker (must be absent in a fresh image) --------------
install -d -m 0755 "$ROOTFS/var/lib/aura"
rm -f "$ROOTFS/var/lib/aura/welcome-done" "$ROOTFS/var/lib/aura/old-user" "$ROOTFS/var/lib/aura/lock"

# --- console autologin into the Aura session ---------------------------------
mkdir -p "$ROOTFS/etc/systemd/system/getty@tty1.service.d"
cat > "$ROOTFS/etc/systemd/system/getty@tty1.service.d/autologin.conf" <<EOF
# Aura OS: log in as $AURA_USER on the first console without a password prompt.
[Service]
ExecStart=
ExecStart=-/sbin/agetty --noclear --autologin $AURA_USER %I \$TERM
Type=simple
EOF

# ~/.profile starts the Aura session when the user is logged in on tty1.
cat >> "$ROOTFS/home/$AURA_USER/.profile" <<'EOF'

# Aura OS: start the Aura desktop session on the first console.
if [ -z "${WAYLAND_DISPLAY:-}" ] && [ -z "${DISPLAY:-}" ] && [ "$(tty 2>/dev/null || true)" = "/dev/tty1" ] && [ -x /usr/bin/aura-session ]; then
    exec /usr/bin/aura-session
fi
EOF
run_chroot "chown '$AURA_USER:$AURA_USER' '/home/$AURA_USER/.profile'"

# --- cleanup -----------------------------------------------------------------
run_chroot 'apt-get clean && rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*.deb'

log "stage 01: base system configured"
