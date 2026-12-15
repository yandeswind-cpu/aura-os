#!/usr/bin/env bash
# Stage 03: turn the root filesystem into a bootable disk image.
#   stages/03-image.sh qemu   -> build/out/aura-os-qemu.img + build/out/qemu/{vmlinuz,initrd.img}
#   stages/03-image.sh rpi5   -> build/out/aura-os-rpi5.img (FAT boot partition + ext4 root)
#
# No loop mounts are needed: partitions are built as plain files and copied into
# the disk image with dd.
set -euo pipefail

PROJECT_ROOT="${PROJECT_ROOT:?run through build.sh}"
# shellcheck source=../lib/common.sh
. "$PROJECT_ROOT/lib/common.sh"

FLAVOR="${1:-}"
case "$FLAVOR" in qemu|rpi5) ;; *) die "usage: 03-image.sh <qemu|rpi5>" ;; esac

: "${ROOTFS:?}" "${OUT_DIR:?}" "${BUILD_DIR:?}"
ROOT_SLACK_MB="${ROOT_SLACK_MB:-1024}"
BOOT_PARTITION_MB="${BOOT_PARTITION_MB:-128}"

[ -d "$ROOTFS" ] || die "root filesystem not found: $ROOTFS"

# --- locate kernel, initrd and device trees ----------------------------------
find_one() {
    # find_one <dir> <pattern> : newest (by version sort) matching file/dir
    find "$1" -maxdepth 1 -name "$2" 2>/dev/null | sort -V | tail -n 1
}

KERNEL="$(find_one "$ROOTFS/boot" 'vmlinuz-*')"
INITRD="$(find_one "$ROOTFS/boot" 'initrd.img-*')"
[ -n "$KERNEL" ] && [ -f "$KERNEL" ] || die "no kernel found in $ROOTFS/boot (linux-image-arm64 missing?)"
[ -n "$INITRD" ] && [ -f "$INITRD" ] || die "no initrd found in $ROOTFS/boot"

DTB_DIR="$(find "$ROOTFS/usr/lib" -maxdepth 4 -type d -path '*/broadcom' 2>/dev/null | sort -V | tail -n 1)"
[ -n "$DTB_DIR" ] || DTB_DIR="$(find "$ROOTFS/usr/lib" -maxdepth 3 -type d -name 'linux-image-*' 2>/dev/null | sort -V | tail -n 1)"

# --- root ext4 filesystem ----------------------------------------------------
# make_root_ext4 <file>: builds an ext4 image filled from $ROOTFS, sets ROOT_EXT4_MB
make_root_ext4() {
    local out="$1"
    local used_mb size_mb
    used_mb=$(( $(du -sk "$ROOTFS" | cut -f1) / 1024 ))
    size_mb=$(( used_mb + ROOT_SLACK_MB ))
    size_mb=$(( (size_mb + 63) / 64 * 64 ))
    log "  root filesystem: ${used_mb} MiB used, ext4 image ${size_mb} MiB"
    rm -f "$out"
    truncate -s "${size_mb}M" "$out"
    mkfs.ext4 -q -F -L aura-root -d "$ROOTFS" "$out"
    ROOT_EXT4_MB="$size_mb"
}

write_disk() {
    # write_disk <disk> <size in bytes> <sfdisk script>; the caller dd's partitions into <disk>
    local disk="$1" size="$2" script="$3"
    rm -f "$disk"
    truncate -s "$size" "$disk"
    printf '%s' "$script" | sfdisk -q "$disk"
}

build_qemu() {
    log "stage 03: building QEMU image (arm64, virt machine)"
    local work="$BUILD_DIR/work-qemu"
    rm -rf "$work"; mkdir -p "$work" "$OUT_DIR/qemu"

    make_root_ext4 "$work/root.ext4"

    local root_start=2048
    local root_sectors=$(( ROOT_EXT4_MB * 2048 ))
    local disk="$OUT_DIR/aura-os-qemu.img"

    write_disk "$disk" "$(( (root_start + root_sectors) * 512 ))" "label: dos
unit: sectors

start=$root_start, size=$root_sectors, type=83
"
    dd if="$work/root.ext4" of="$disk" bs=512 seek="$root_start" conv=notrunc status=none

    cp "$KERNEL" "$OUT_DIR/qemu/vmlinuz"
    cp "$INITRD" "$OUT_DIR/qemu/initrd.img"
    rm -rf "$work"
    log "  wrote $disk ($(du -h "$disk" | cut -f1))"
}

build_rpi5() {
    log "stage 03: building Raspberry Pi 5 image"
    local work="$BUILD_DIR/work-rpi5" out="$OUT_DIR/rpi5"
    rm -rf "$work"; mkdir -p "$work/boot/overlays" "$out"

    # --- boot files (FAT partition) ------------------------------------------
    local boot="$work/boot"
    cp "$KERNEL" "$boot/kernel8.img"
    cp "$INITRD" "$boot/initrd.img"

    local dtb="$DTB_DIR/bcm2712-rpi-5-b.dtb"
    [ -f "$dtb" ] || die "device tree for Raspberry Pi 5 not found: $dtb
  The Debian kernel package must provide bcm2712-rpi-5-b.dtb."
    cp "$dtb" "$boot/bcm2712-rpi-5-b.dtb"

    [ -f "$ROOTFS/usr/lib/raspi-firmware/start4.elf" ] || die "raspi-firmware package is missing in the root filesystem"
    cp "$ROOTFS/usr/lib/raspi-firmware/start4.elf" "$boot/"
    cp "$ROOTFS/usr/lib/raspi-firmware/fixup4.dat" "$boot/"
    [ -f "$ROOTFS/usr/lib/raspi-firmware/bootcode.bin" ] && cp "$ROOTFS/usr/lib/raspi-firmware/bootcode.bin" "$boot/"

    if [ -d "$DTB_DIR/overlays" ]; then
        cp "$DTB_DIR"/overlays/*.dtbo "$boot/overlays/" 2>/dev/null || true
    fi
    cp "$PROJECT_ROOT/files/boot/rpi5/config.txt" "$boot/config.txt"
    cp "$PROJECT_ROOT/files/boot/rpi5/cmdline.txt" "$boot/cmdline.txt"
    cp "$PROJECT_ROOT/files/boot/rpi5/config.txt" "$PROJECT_ROOT/files/boot/rpi5/cmdline.txt" "$out/"

    # --- FAT32 boot partition built with mtools (no loop mount) --------------
    local boot_bytes=$(( BOOT_PARTITION_MB * 1024 * 1024 ))
    truncate -s "$boot_bytes" "$work/boot.fat"
    mkfs.vfat -F 32 -n AURA-BOOT "$work/boot.fat" >/dev/null
    mcopy -i "$work/boot.fat" \
        "$boot/kernel8.img" "$boot/initrd.img" "$boot/bcm2712-rpi-5-b.dtb" \
        "$boot/start4.elf" "$boot/fixup4.dat" "$boot/config.txt" "$boot/cmdline.txt" ::
    [ -f "$boot/bootcode.bin" ] && mcopy -i "$work/boot.fat" "$boot/bootcode.bin" ::
    if [ -n "$(ls -A "$boot/overlays" 2>/dev/null || true)" ]; then
        mcopy -i "$work/boot.fat" -s "$boot/overlays" ::
    fi

    # --- root partition ------------------------------------------------------
    make_root_ext4 "$work/root.ext4"

    local boot_start=2048
    local boot_sectors=$(( BOOT_PARTITION_MB * 2048 ))
    local root_start=$(( boot_start + boot_sectors ))
    local root_sectors=$(( ROOT_EXT4_MB * 2048 ))
    local disk="$OUT_DIR/aura-os-rpi5.img"

    write_disk "$disk" "$(( (root_start + root_sectors) * 512 ))" "label: dos
unit: sectors

start=$boot_start, size=$boot_sectors, type=c, bootable
start=$root_start, size=$root_sectors, type=83
"
    dd if="$work/boot.fat" of="$disk" bs=512 seek="$boot_start" conv=notrunc status=none
    dd if="$work/root.ext4" of="$disk" bs=512 seek="$root_start" conv=notrunc status=none

    rm -rf "$work"
    log "  wrote $disk ($(du -h "$disk" | cut -f1))"
}

case "$FLAVOR" in
    qemu) build_qemu ;;
    rpi5) build_rpi5 ;;
esac
