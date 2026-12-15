#!/usr/bin/env bash
# Stage 00: create the arm64 Debian base system with debootstrap.
# Runs on the build host; the second debootstrap stage executes arm64 binaries
# through qemu-user-static (binfmt_misc).
set -euo pipefail

PROJECT_ROOT="${PROJECT_ROOT:?run through build.sh}"
# shellcheck source=../lib/common.sh
. "$PROJECT_ROOT/lib/common.sh"

: "${ROOTFS:?}" "${DEBIAN_SUITE:?}" "${DEBIAN_MIRROR:?}" "${DEBIAN_COMPONENTS:?}"

log "stage 00: debootstrap $DEBIAN_SUITE (arm64, components: $DEBIAN_COMPONENTS)"

QEMU_USER="$(find_qemu_user)" || die "qemu-aarch64-static not found"

debootstrap \
    --arch=arm64 \
    --foreign \
    --components="$DEBIAN_COMPONENTS" \
    --include=ca-certificates \
    "$DEBIAN_SUITE" \
    "$ROOTFS" \
    "$DEBIAN_MIRROR"

# Copy the qemu binary into the target only when it is statically linked
# (qemu-user-static). With a dynamic qemu the registered binfmt handler runs
# the interpreter on the host side, so no copy is needed.
if ! ldd "$QEMU_USER" >/dev/null 2>&1; then
    install -m 0755 "$QEMU_USER" "$ROOTFS/usr/bin/qemu-aarch64-static"
fi
chroot "$ROOTFS" /debootstrap/debootstrap --second-stage

log "stage 00: base system installed"
