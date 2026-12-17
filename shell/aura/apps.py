"""Read installed applications from XDG desktop entries and start them."""

from __future__ import annotations

import os
import shlex
import shutil
from dataclasses import dataclass
from pathlib import Path

from . import i18n
from .common import spawn

# Field codes from the Desktop Entry specification that must not reach argv.
_FIELD_CODES = {
    "%f", "%F", "%u", "%U", "%d", "%D", "%n", "%N",
    "%i", "%c", "%k", "%v", "%m",
}


@dataclass
class App:
    desktop_id: str
    name: str
    comment: str
    icon: str
    argv: list[str]
    categories: tuple[str, ...] = ()


def _read_desktop_entry(path: Path) -> dict[str, str]:
    """Parse the [Desktop Entry] group of a .desktop file."""
    data: dict[str, str] = {}
    in_entry = False
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return data
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            in_entry = line == "[Desktop Entry]"
            continue
        if not in_entry or not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        data.setdefault(key.strip(), value.strip())
    return data


def _parse_exec(exec_line: str, terminal: bool) -> list[str]:
    try:
        tokens = shlex.split(exec_line)
    except ValueError:
        tokens = exec_line.split()
    argv = [token for token in tokens if token not in _FIELD_CODES]
    if terminal and argv:
        # foot runs a command directly: `foot <command> [args]`.
        argv = ["foot"] + argv
    return argv


def _pick(data: dict[str, str], key: str) -> str:
    """Use the name in the Aura shell language, falling back to the default one."""
    lang = i18n.current_lang()
    return data.get(f"{key}[{lang}]" ) or data.get(key, "") or data.get(f"{key}[ru]", "")


def load_apps() -> list[App]:
    """Load visible applications, sorted by name. User entries shadow system ones."""
    home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    system = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    dirs = [Path(home) / "applications"]
    dirs += [Path(part) / "applications" for part in system.split(":") if part]

    entries: dict[str, App] = {}
    for directory in dirs:
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.desktop")):
            desktop_id = path.name
            if desktop_id in entries:
                continue
            data = _read_desktop_entry(path)
            if data.get("Type") != "Application":
                continue
            if data.get("NoDisplay", "").lower() == "true" or data.get("Hidden", "").lower() == "true":
                continue
            name = _pick(data, "Name")
            exec_line = data.get("Exec", "")
            if not name or not exec_line:
                continue
            try_exec = data.get("TryExec", "")
            if try_exec and shutil.which(try_exec) is None:
                continue
            argv = _parse_exec(exec_line, data.get("Terminal", "").lower() == "true")
            if not argv or shutil.which(argv[0]) is None:
                continue
            entries[desktop_id] = App(
                desktop_id=desktop_id,
                name=name,
                comment=_pick(data, "Comment"),
                icon=data.get("Icon", "application-x-executable"),
                argv=argv,
                categories=tuple(c for c in data.get("Categories", "").split(";") if c),
            )

    return sorted(entries.values(), key=lambda app: (app.name.casefold(), app.desktop_id))


def _app_env() -> dict[str, str]:
    """Environment for launched apps: without the Aura shell's library preloads.

    The session exports LD_PRELOAD=libgtk4-layer-shell.so.0 for the Aura panel
    and menu. A GTK 2/3 app (for example Mousepad) that inherits it aborts with
    "GTK 2/3 symbols detected. Using GTK 2/3 and GTK 4 in the same process is
    not supported". Layer-shell libraries are only for the Aura shell itself.
    """
    env = os.environ.copy()
    preload = env.get("LD_PRELOAD")
    if preload:
        keep = [part for part in preload.split() if "gtk4-layer-shell" not in part]
        if keep:
            env["LD_PRELOAD"] = " ".join(keep)
        else:
            env.pop("LD_PRELOAD", None)
    return env


def launch(app: App) -> bool:
    return spawn(app.argv, env=_app_env())
