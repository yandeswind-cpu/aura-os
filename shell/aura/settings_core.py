"""System backends for Aura Settings: sound, brightness, Wi-Fi, locale.

Only the Python standard library is used here (no GTK), so the logic can be
checked on a normal computer without a desktop session.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

BACKLIGHT_DIR = "/sys/class/backlight"
LOCALE_FILES = ("/etc/default/locale", "/etc/locale.conf")


def _run(argv: list[str], timeout: float = 15.0) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        return 127, "", f"{argv[0]}: not found"
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"
    except OSError as exc:
        return 126, "", str(exc)
    return proc.returncode, proc.stdout, proc.stderr


def _sudo(argv: list[str]) -> list[str]:
    """Prefix with passwordless sudo when not running as root."""
    if os.geteuid() == 0:
        return argv
    return ["sudo", "-n"] + argv


def _last_line(text: str) -> str:
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    return lines[-1] if lines else ""


def os_version() -> str:
    try:
        for line in Path("/etc/aura-os-release").read_text(encoding="utf-8").splitlines():
            if line.startswith("VERSION="):
                return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return ""


# ------------------------------------------------------------------- sound

@dataclass
class SoundState:
    available: bool = False
    volume: int = 0
    muted: bool = False
    backend: str = ""
    error: str = ""


def _amixer_control(amixer: str) -> str | None:
    for control in ("Master", "Headphones", "PCM"):
        rc, _out, _err = _run([amixer, "-q", "sget", control])
        if rc == 0:
            return control
    return None


def detect_sound_backend() -> str | None:
    """Return 'wpctl', 'pactl' or 'amixer' when a usable audio backend exists."""
    wpctl = shutil.which("wpctl")
    if wpctl:
        rc, out, _err = _run([wpctl, "get-volume", "@DEFAULT_AUDIO_SINK@"])
        if rc == 0 and out.strip():
            return "wpctl"
    pactl = shutil.which("pactl")
    if pactl:
        rc, out, _err = _run([pactl, "get-sink-volume", "@DEFAULT_SINK@"])
        if rc == 0 and "%" in out:
            return "pactl"
    amixer = shutil.which("amixer")
    if amixer and _amixer_control(amixer):
        return "amixer"
    return None


def sound_state() -> SoundState:
    backend = detect_sound_backend()
    if backend is None:
        return SoundState(available=False)
    if backend == "wpctl":
        rc, out, err = _run([shutil.which("wpctl") or "wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
        if rc != 0:
            return SoundState(available=False, error=_last_line(err))
        match = re.search(r"Volume:\s*([0-9.]+)", out)
        volume = int(round(float(match.group(1)) * 100)) if match else 0
        return SoundState(True, max(0, min(100, volume)), "[MUTED]" in out, backend)
    if backend == "pactl":
        pactl = shutil.which("pactl") or "pactl"
        rc, out, err = _run([pactl, "get-sink-volume", "@DEFAULT_SINK@"])
        if rc != 0:
            return SoundState(available=False, error=_last_line(err))
        match = re.search(r"(\d+)%", out)
        volume = int(match.group(1)) if match else 0
        rc_mute, out_mute, _ = _run([pactl, "get-sink-mute", "@DEFAULT_SINK@"])
        muted = rc_mute == 0 and "yes" in out_mute.lower()
        return SoundState(True, max(0, min(100, volume)), muted, backend)
    amixer = shutil.which("amixer") or "amixer"
    control = _amixer_control(amixer)
    if control is None:
        return SoundState(available=False)
    rc, out, err = _run([amixer, "-q", "sget", control])
    if rc != 0:
        return SoundState(available=False, error=_last_line(err))
    match = re.search(r"\[(\d+)%\]", out)
    volume = int(match.group(1)) if match else 0
    return SoundState(True, max(0, min(100, volume)), "[off]" in out, backend)


def sound_set_volume(percent: int) -> tuple[bool, str]:
    percent = max(0, min(100, int(percent)))
    backend = detect_sound_backend()
    if backend is None:
        return False, "no audio backend"
    if backend == "wpctl":
        argv = [shutil.which("wpctl") or "wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{percent}%"]
    elif backend == "pactl":
        argv = [shutil.which("pactl") or "pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{percent}%"]
    else:
        amixer = shutil.which("amixer") or "amixer"
        control = _amixer_control(amixer)
        if control is None:
            return False, "no mixer control"
        argv = [amixer, "-q", "sset", control, f"{percent}%"]
    rc, _out, err = _run(argv)
    return (rc == 0, _last_line(err))


def sound_set_muted(muted: bool) -> tuple[bool, str]:
    backend = detect_sound_backend()
    if backend is None:
        return False, "no audio backend"
    if backend == "wpctl":
        argv = [shutil.which("wpctl") or "wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1" if muted else "0"]
    elif backend == "pactl":
        argv = [shutil.which("pactl") or "pactl", "set-sink-mute", "@DEFAULT_SINK@", "1" if muted else "0"]
    else:
        amixer = shutil.which("amixer") or "amixer"
        control = _amixer_control(amixer)
        if control is None:
            return False, "no mixer control"
        argv = [amixer, "-q", "sset", control, "mute" if muted else "unmute"]
    rc, _out, err = _run(argv)
    return (rc == 0, _last_line(err))


# -------------------------------------------------------------- brightness

def backlight_device(base: str | os.PathLike = BACKLIGHT_DIR) -> Path | None:
    directory = Path(base)
    if not directory.is_dir():
        return None
    for entry in sorted(directory.iterdir()):
        if (entry / "brightness").exists() and (entry / "max_brightness").exists():
            return entry
    return None


def brightness_state(base: str | os.PathLike = BACKLIGHT_DIR) -> tuple[bool, int]:
    device = backlight_device(base)
    if device is None:
        return False, 0
    try:
        current = int((device / "brightness").read_text().strip())
        maximum = int((device / "max_brightness").read_text().strip())
    except (OSError, ValueError):
        return False, 0
    if maximum <= 0:
        return False, 0
    percent = max(0, min(100, round(current * 100 / maximum)))
    return True, percent


def set_brightness(percent: int, base: str | os.PathLike = BACKLIGHT_DIR) -> tuple[bool, str]:
    percent = max(0, min(100, int(percent)))
    device = backlight_device(base)
    if device is None:
        return False, "no backlight device"
    try:
        maximum = int((device / "max_brightness").read_text().strip())
    except (OSError, ValueError) as exc:
        return False, str(exc)
    if maximum <= 0:
        return False, "max_brightness is 0"
    raw = (percent * maximum + 50) // 100
    if percent > 0 and raw < 1:
        raw = 1
    raw = max(0, min(maximum, raw))
    try:
        (device / "brightness").write_text(f"{raw}\n")
        return True, ""
    except OSError:
        pass
    helper = shutil.which("aura-set-brightness") or "/usr/bin/aura-set-brightness"
    if not Path(helper).exists():
        return False, "permission denied"
    rc, out, err = _run(_sudo([helper, str(percent)]))
    if rc != 0:
        return False, _last_line(err) or _last_line(out) or "permission denied"
    return True, ""


# -------------------------------------------------------------------- Wi-Fi

@dataclass
class WifiNetwork:
    ssid: str
    signal: int
    security: str
    in_use: bool


@dataclass
class WifiScan:
    status: str = "ok"  # ok | no-nmcli | no-adapter | radio-off | error
    device: str = ""
    networks: list[WifiNetwork] = field(default_factory=list)
    error: str = ""


def _split_terse(line: str) -> list[str]:
    """Split a `nmcli -t` line; ':' and '\\' inside fields are backslash-escaped."""
    fields: list[str] = []
    current: list[str] = []
    escaped = False
    for char in line:
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == ":":
            fields.append("".join(current))
            current = []
        else:
            current.append(char)
    fields.append("".join(current))
    return fields


def _nmcli() -> str | None:
    return shutil.which("nmcli")


def wifi_device() -> tuple[str | None, str]:
    nmcli = _nmcli()
    if nmcli is None:
        return None, "nmcli not found"
    rc, out, err = _run(_sudo([nmcli, "-t", "-f", "DEVICE,TYPE,STATE", "device"]))
    if rc != 0:
        return None, _last_line(err) or _last_line(out)
    for line in out.splitlines():
        parts = _split_terse(line)
        if len(parts) >= 3 and parts[1] == "wifi":
            return parts[0], ""
    return None, ""


def _wifi_radio_on(nmcli: str) -> bool:
    rc, out, _err = _run(_sudo([nmcli, "radio", "wifi"]))
    if rc != 0:
        return True
    return "enabled" in out.lower()


def wifi_scan() -> WifiScan:
    nmcli = _nmcli()
    if nmcli is None:
        return WifiScan(status="no-nmcli")
    device, device_error = wifi_device()
    if device is None:
        return WifiScan(status="no-adapter", error=device_error)
    if not _wifi_radio_on(nmcli):
        return WifiScan(status="radio-off", device=device)
    rc, out, err = _run(
        _sudo([nmcli, "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list", "--rescan", "yes"]),
        timeout=45,
    )
    if rc != 0:
        return WifiScan(status="error", device=device, error=_last_line(err) or _last_line(out))
    networks: dict[str, WifiNetwork] = {}
    for line in out.splitlines():
        parts = _split_terse(line)
        if len(parts) < 4:
            continue
        in_use, ssid, signal, security = parts[0].strip() == "*", parts[1], parts[2], parts[3]
        if not ssid:
            continue
        security = "" if security in ("", "--") else security
        try:
            strength = int(signal)
        except ValueError:
            strength = 0
        previous = networks.get(ssid)
        if previous is None or strength > previous.signal or in_use:
            networks[ssid] = WifiNetwork(ssid, strength, security, in_use or bool(previous and previous.in_use))
        elif previous is not None and previous.in_use:
            previous.signal = max(previous.signal, strength)
    ordered = sorted(networks.values(), key=lambda net: (not net.in_use, -net.signal, net.ssid.casefold()))
    return WifiScan(status="ok", device=device, networks=ordered)


def wifi_connect(ssid: str, password: str | None = None) -> tuple[bool, str]:
    nmcli = _nmcli()
    if nmcli is None:
        return False, "nmcli not found"
    device, _error = wifi_device()
    if device is None:
        return False, "no Wi-Fi adapter"
    argv = [nmcli, "device", "wifi", "connect", ssid]
    if password:
        argv += ["password", password]
    if device:
        argv += ["ifname", device]
    rc, out, err = _run(_sudo(argv), timeout=60)
    if rc == 0:
        return True, _last_line(out)
    return False, _last_line(err) or _last_line(out) or "nmcli failed"


# ------------------------------------------------------------------- locale

def system_locale() -> str:
    for name in LOCALE_FILES:
        try:
            for line in Path(name).read_text(encoding="utf-8").splitlines():
                if line.strip().startswith("LANG="):
                    return line.split("=", 1)[1].strip().strip('"')
        except OSError:
            continue
    return os.environ.get("LANG", "")


def apply_locale(locale: str) -> tuple[bool, str]:
    helper = shutil.which("aura-set-locale") or "/usr/bin/aura-set-locale"
    if not Path(helper).exists():
        return False, "aura-set-locale not found"
    rc, out, err = _run(_sudo([helper, locale]))
    if rc != 0:
        return False, _last_line(err) or _last_line(out) or "aura-set-locale failed"
    return True, _last_line(out)


def write_user_locale(locale: str) -> None:
    """Write the locale for the user systemd session (applies after re-login)."""
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    directory = Path(base) / "environment.d"
    try:
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "10-aura-locale.conf").write_text(f"LANG={locale}\n", encoding="utf-8")
    except OSError:
        pass
