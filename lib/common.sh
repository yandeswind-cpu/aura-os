# shellcheck shell=bash
# Shared helpers for the Aura OS build. Sourced by build.sh and by stages/*.sh.

log() {
    printf '\033[1;35m[aura]\033[0m %s\n' "$*"
}

die() {
    printf '\033[1;31m[aura] error:\033[0m %s\n' "$*" >&2
    exit 1
}

check_root() {
    [ "$(id -u)" -eq 0 ] || die "build.sh must run as root (use sudo). Read-only checks: see README.md."
}

find_qemu_user() {
    local candidate
    for candidate in qemu-aarch64-static /usr/bin/qemu-aarch64-static /usr/libexec/qemu-binfmt/aarch64-binfmt-P qemu-aarch64 /usr/bin/qemu-aarch64 /usr/lib/qemu/qemu-aarch64-static; do
        if command -v "$candidate" >/dev/null 2>&1; then
            command -v "$candidate"
            return 0
        fi
    done
    candidate="$(find /usr -maxdepth 5 -type f \( -name 'qemu-aarch64-static' -o -name 'aarch64-binfmt-P' -o -name 'qemu-aarch64' \) 2>/dev/null | sort | head -n 1)"
    if [ -n "$candidate" ]; then
        printf '%s\n' "$candidate"
        return 0
    fi
    return 1
}

binfmt_has_aarch64() {
    ls /proc/sys/fs/binfmt_misc/ 2>/dev/null | grep -qi aarch64
}

check_binfmt() {
    if binfmt_has_aarch64; then
        return 0
    fi
    if command -v update-binfmts >/dev/null 2>&1; then
        update-binfmts --enable qemu-aarch64 >/dev/null 2>&1 || true
    fi
    if binfmt_has_aarch64; then
        return 0
    fi
    die "arm64 binaries cannot run on this host. Install qemu-user-static and enable binfmt:
  sudo apt install qemu-user-static
  sudo update-binfmts --enable qemu-aarch64   (only if the first command did not register it)"
}

check_deps() {
    local missing=() cmd
    for cmd in debootstrap chroot mount umount mkfs.ext4 mkfs.vfat mcopy mmd sfdisk truncate dd du awk sort sed grep; do
        command -v "$cmd" >/dev/null 2>&1 || missing+=("$cmd")
    done
    if ! find_qemu_user >/dev/null; then
        missing+=("qemu-aarch64-static")
    fi
    if [ "${#missing[@]}" -gt 0 ]; then
        die "missing build tools: ${missing[*]}
  sudo apt install debootstrap qemu-user-static dosfstools mtools fdisk util-linux e2fsprogs"
    fi

    # mkfs.ext4 -d (populate from a directory) needs e2fsprogs 1.47 or newer.
    local e2fs_ver
    e2fs_ver="$(mkfs.ext4 -V 2>&1 | head -n 1 | awk '{print $2}')"
    if [ -z "$e2fs_ver" ] || ! printf '%s\n' "1.47" "$e2fs_ver" | sort -V -C; then
        die "e2fsprogs 1.47 or newer is required (found: ${e2fs_ver:-unknown}); mkfs.ext4 -d is used to fill the image without loop mounts"
    fi
}

# Run a command inside the target root filesystem with a clean environment.
# Usage: run_chroot '<shell command>'
run_chroot() {
    local command="$1"
    chroot "$ROOTFS" /usr/bin/env -i \
        HOME=/root \
        TERM=dumb \
        LANG=C.UTF-8 \
        LC_ALL=C.UTF-8 \
        PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
        DEBIAN_FRONTEND=noninteractive \
        /bin/bash -euo pipefail -c "$command"
}

# Bind the pseudo filesystems that apt and maintainer scripts expect.
enter_chroot_mounts() {
    mkdir -p "$ROOTFS/proc" "$ROOTFS/sys" "$ROOTFS/dev/pts"
    mount --bind /dev "$ROOTFS/dev"
    mount --bind /dev/pts "$ROOTFS/dev/pts"
    mount -t proc proc "$ROOTFS/proc"
    mount -t sysfs sysfs "$ROOTFS/sys"
    CHROOT_MOUNTS_ACTIVE=1
}

leave_chroot_mounts() {
    [ "${CHROOT_MOUNTS_ACTIVE:-0}" = 1 ] || return 0
    CHROOT_MOUNTS_ACTIVE=0
    umount -R "$ROOTFS/dev" 2>/dev/null || true
    umount -R "$ROOTFS/proc" 2>/dev/null || true
    umount -R "$ROOTFS/sys" 2>/dev/null || true
}

validate_config() {
    printf '%s' "$AURA_USER" | grep -Eq '^[a-z_][a-z0-9_-]{0,31}$' || die "AURA_USER='$AURA_USER' is not a valid user name (use lowercase letters, digits, '_' or '-')"
    [ -n "$AURA_PASSWORD" ] || die "AURA_PASSWORD must not be empty"
    case "$AURA_PASSWORD" in
        *$'\n'*) die "AURA_PASSWORD must not contain a newline" ;;
    esac
    printf '%s' "$AURA_HOSTNAME" | grep -Eq '^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$' || die "AURA_HOSTNAME='$AURA_HOSTNAME' is not a valid host name"
}
