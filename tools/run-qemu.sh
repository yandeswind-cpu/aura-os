#!/usr/bin/env bash
# Boot build/out/aura-os-qemu.img in QEMU (arm64 virt machine, no KVM needed).
#
#   tools/run-qemu.sh                       normal window on the host desktop
#   tools/run-qemu.sh -display none         no window (use with a monitor socket)
#   tools/run-qemu.sh -- -monitor unix:/tmp/aura-monitor,server,nowait
#
# Environment:
#   QEMU_BIN            qemu-system-aarch64 binary (default: from PATH)
#   AURA_IMAGE          disk image   (default: build/out/aura-os-qemu.img)
#   AURA_QEMU_KERNEL    kernel       (default: build/out/qemu/vmlinuz)
#   AURA_QEMU_INITRD    initrd       (default: build/out/qemu/initrd.img)
#   QEMU_MEMORY         RAM in MiB   (default: 2048)
#   QEMU_CPUS           CPU count    (default: 2)
set -euo pipefail
cd "$(dirname "$0")/.."

QEMU_BIN="${QEMU_BIN:-qemu-system-aarch64}"
IMAGE="${AURA_IMAGE:-build/out/aura-os-qemu.img}"
KERNEL="${AURA_QEMU_KERNEL:-build/out/qemu/vmlinuz}"
INITRD="${AURA_QEMU_INITRD:-build/out/qemu/initrd.img}"
MEMORY="${QEMU_MEMORY:-2048}"
CPUS="${QEMU_CPUS:-2}"

# Allow "tools/run-qemu.sh -- -display none ..." style extra arguments.
if [ "${1:-}" = "--" ]; then shift; fi

for file in "$IMAGE" "$KERNEL" "$INITRD"; do
    if [ ! -f "$file" ]; then
        echo "aura: missing $file - run 'sudo ./build.sh qemu' first" >&2
        exit 1
    fi
done

if ! command -v "$QEMU_BIN" >/dev/null 2>&1; then
    echo "aura: $QEMU_BIN not found - install it: sudo apt install qemu-system-arm" >&2
    exit 1
fi

exec "$QEMU_BIN" \
    -name "Aura OS" \
    -machine virt \
    -cpu cortex-a72 \
    -smp "$CPUS" \
    -m "$MEMORY" \
    -kernel "$KERNEL" \
    -initrd "$INITRD" \
    -append "root=LABEL=aura-root rw rootwait console=ttyAMA0 quiet loglevel=3" \
    -drive "file=$IMAGE,format=raw,if=virtio" \
    -device virtio-gpu-pci \
    -device qemu-xhci \
    -device usb-kbd \
    -device usb-tablet \
    -device virtio-rng-pci \
    -nic user,model=virtio-net-pci \
    "$@"
