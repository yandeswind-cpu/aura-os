"""Pinned applications for the Aura taskbar.

The list lives in a plain text file: one desktop entry name per line
(`foot.desktop` or `foot`), `#` starts a comment. The user file
`~/.config/aura/pinned.conf` replaces the system default
`/usr/share/aura/pinned.conf`. No GTK imports here: the list can be checked
on a normal computer.
"""

from __future__ import annotations

import os
from pathlib import Path

SYSTEM_FILE = Path("/usr/share/aura/pinned.conf")
DEFAULT_IDS = ("netsurf-gtk", "aura-files", "foot", "org.xfce.mousepad", "aura-settings")

# Adwaita symbolic icons for apps whose own icon name is missing in the theme.
PINNED_ICONS = {
    "netsurf-gtk.desktop": "web-browser-symbolic",
    "aura-files.desktop": "system-file-manager-symbolic",
    "org.xfce.mousepad.desktop": "accessories-text-editor-symbolic",
    "aura-settings.desktop": "preferences-system-symbolic",
}


def icon_for(app) -> str:
    """Panel icon name for a pinned application."""
    return PINNED_ICONS.get(app.desktop_id, app.icon)


def _config_base() -> Path:
    base = os.environ.get("AURA_CONFIG_DIR")
    if base:
        return Path(base)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg)
    return Path.home() / ".config"


def user_file() -> Path:
    return _config_base() / "aura" / "pinned.conf"


def pinned_file() -> Path:
    """File used now: env override, then the user file, then the system file."""
    override = os.environ.get("AURA_PINNED_FILE")
    if override:
        return Path(override)
    user = user_file()
    if user.exists():
        return user
    return SYSTEM_FILE


def parse_ids(text: str) -> list[str]:
    ids: list[str] = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line not in ids:
            ids.append(line)
    return ids


def pinned_ids(path: str | os.PathLike | None = None) -> list[str]:
    target = Path(path) if path is not None else pinned_file()
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return list(DEFAULT_IDS)
    return parse_ids(text)


def pinned_mtime() -> float:
    try:
        return pinned_file().stat().st_mtime
    except OSError:
        return 0.0


def _matches(ident: str, desktop_id: str) -> bool:
    name = desktop_id[:-8] if desktop_id.endswith(".desktop") else desktop_id
    return ident in (desktop_id, name) or ident.casefold() in (desktop_id.casefold(), name.casefold())


def resolve_pinned(ids: list[str], apps) -> list:
    """Return App objects for the pinned ids, in the pinned order."""
    result = []
    for ident in ids:
        for app in apps:
            if _matches(ident, app.desktop_id):
                result.append(app)
                break
    return result
