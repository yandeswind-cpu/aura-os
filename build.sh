#!/usr/bin/env bash
# Aura OS image builder.
#
#   sudo ./build.sh qemu            build build/out/aura-os-qemu.img (boots in QEMU)
#   sudo ./build.sh rpi5            build build/out/aura-os-rpi5.img (Raspberry Pi 5)
#   sudo ./build.sh all             build both images
#   sudo ./build.sh qemu --reuse-rootfs   reuse build/rootfs from an earlier run
#
# Options: see ./build.sh --help
set -euo pipefail

cd "$(dirname "$0")"
PROJECT_ROOT="$PWD"

# shellcheck source=lib/common.sh
. "$PROJECT_ROOT/lib/common.sh"

CONFIG_FILE="${AURA_CONFIG:-$PROJECT_ROOT/config/aura-os.conf}"
[ -f "$CONFIG_FILE" ] && . "$CONFIG_FILE"

# Defaults (keep in sync with config/aura-os.conf).
AURA_USER="${AURA_USER:-aura}"
AURA_PASSWORD="${AURA_PASSWORD:-aura}"
AURA_OS_NAME="${AURA_OS_NAME:-Aura OS}"
AURA_OS_VERSION="${AURA_OS_VERSION:-0.1.0}"
AURA_HOSTNAME="${AURA_HOSTNAME:-aura-os}"
AURA_TIMEZONE="${AURA_TIMEZONE:-Europe/Moscow}"
DEBIAN_SUITE="${DEBIAN_SUITE:-trixie}"
DEBIAN_MIRROR="${DEBIAN_MIRROR:-http://deb.debian.org/debian}"
DEBIAN_SECURITY_MIRROR="${DEBIAN_SECURITY_MIRROR:-http://deb.debian.org/debian-security}"
DEBIAN_COMPONENTS="${DEBIAN_COMPONENTS:-main,non-free-firmware}"
ROOT_SLACK_MB="${ROOT_SLACK_MB:-1024}"
BOOT_PARTITION_MB="${BOOT_PARTITION_MB:-128}"

export PROJECT_ROOT AURA_USER AURA_PASSWORD AURA_OS_NAME AURA_OS_VERSION AURA_HOSTNAME AURA_TIMEZONE
export DEBIAN_SUITE DEBIAN_MIRROR DEBIAN_SECURITY_MIRROR DEBIAN_COMPONENTS ROOT_SLACK_MB BOOT_PARTITION_MB

BUILD_DIR="$PROJECT_ROOT/build"
ROOTFS="$BUILD_DIR/rootfs"
OUT_DIR="$BUILD_DIR/out"
export BUILD_DIR ROOTFS OUT_DIR

usage() {
    cat <<'EOF'
Aura OS builder

Usage:
  sudo ./build.sh <target> [options]

Targets:
  qemu     build build/out/aura-os-qemu.img; tools/run-qemu.sh boots it
  rpi5     build build/out/aura-os-rpi5.img for Raspberry Pi 5
  all      build both images from one root filesystem

Options:
  --reuse-rootfs   skip stages 00-02 when build/rootfs is already complete
  -h, --help       show this help

Configuration:
  config/aura-os.conf   user name, password, host name, Debian suite, image sizes.
                        Any value can be overridden for one run:
                          AURA_USER=dev AURA_PASSWORD=secret sudo -E ./build.sh all

Requirements (checked at start): root, debootstrap, qemu-user-static (with binfmt
enabled), e2fsprogs >= 1.47, dosfstools, mtools, fdisk (sfdisk).
EOF
}

TARGETS=()
REUSE_ROOTFS=0
while [ "$#" -gt 0 ]; do
    case "$1" in
        qemu|rpi5|all) TARGETS+=("$1") ;;
        --reuse-rootfs) REUSE_ROOTFS=1 ;;
        -h|--help) usage; exit 0 ;;
        *) usage >&2; die "unknown argument: $1" ;;
    esac
    shift
done
[ "${#TARGETS[@]}" -gt 0 ] || { usage >&2; exit 2; }

check_root
validate_config
check_deps
check_binfmt

mkdir -p "$BUILD_DIR/logs" "$OUT_DIR"

rootfs_ready() {
    [ -f "$ROOTFS/.aura-rootfs-done" ] && [ -x "$ROOTFS/usr/bin/aura-panel" ] && [ -x "$ROOTFS/usr/bin/aura-toplevel" ]
}

build_rootfs() {
    if [ "$REUSE_ROOTFS" = 1 ] && rootfs_ready; then
        log "reusing existing root filesystem in build/rootfs"
        return 0
    fi
    log "building root filesystem (${DEBIAN_SUITE}, arm64), log: build/logs/rootfs.log"
    rm -rf "$ROOTFS"
    mkdir -p "$ROOTFS"
    for stage in "$PROJECT_ROOT"/stages/00-base.sh "$PROJECT_ROOT"/stages/01-system.sh "$PROJECT_ROOT"/stages/02-gui.sh; do
        bash "$stage" 2>&1 | tee -a "$BUILD_DIR/logs/rootfs.log"
        [ "${PIPESTATUS[0]}" -eq 0 ] || die "stage failed: $(basename "$stage") (see build/logs/rootfs.log)"
    done
    touch "$ROOTFS/.aura-rootfs-done"
    log "root filesystem ready: $(du -sh "$ROOTFS" | cut -f1)"
}

want_qemu=0
want_rpi5=0
for t in "${TARGETS[@]}"; do
    [ "$t" = "qemu" ] || [ "$t" = "all" ] && want_qemu=1
    [ "$t" = "rpi5" ] || [ "$t" = "all" ] && want_rpi5=1
done

build_rootfs

if [ "$want_qemu" = 1 ]; then
    bash "$PROJECT_ROOT/stages/03-image.sh" qemu
fi
if [ "$want_rpi5" = 1 ]; then
    bash "$PROJECT_ROOT/stages/03-image.sh" rpi5
fi

log "done"
for img in "$OUT_DIR"/aura-os-*.img; do
    [ -f "$img" ] && log "  image: $img ($(du -h "$img" | cut -f1))"
done
cat <<'EOF'
[aura] next steps:
[aura]   QEMU:  tools/run-qemu.sh
[aura]   Pi 5:  sudo dd if=build/out/aura-os-rpi5.img of=/dev/sdX bs=4M status=progress conv=fsync
EOF
