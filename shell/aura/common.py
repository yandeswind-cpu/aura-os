"""Shared helpers for the Aura shell: CSS, layer-shell, process launching."""

from __future__ import annotations

import math
import os
import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402


def load_css() -> None:
    """Load the Aura stylesheet (installed copy or the one next to this file)."""
    installed = Path("/usr/lib/aura/aura.css")
    css = installed if installed.exists() else Path(__file__).with_name("style.css")
    provider = Gtk.CssProvider()
    provider.load_from_path(str(css))
    display = Gdk.Display.get_default()
    if display is not None:
        Gtk.StyleContext.add_provider_for_display(
            display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1
        )


def configure_icon_theme() -> None:
    settings = Gtk.Settings.get_default()
    if settings is not None:
        settings.set_property("gtk-icon-theme-name", "Adwaita")


def draw_logo(_area: Gtk.DrawingArea, cr, width: int, height: int) -> None:
    """Four-pointed Aura star logo."""
    cx, cy = width / 2.0, height / 2.0
    radius = min(width, height) / 2.0
    points = []
    for index in range(8):
        angle = -math.pi / 2.0 + index * math.pi / 4.0
        distance = radius if index % 2 == 0 else radius * 0.3
        points.append((cx + distance * math.cos(angle), cy + distance * math.sin(angle)))
    cr.set_source_rgba(0.545, 0.486, 1.0, 1.0)
    cr.move_to(*points[0])
    for point in points[1:]:
        cr.line_to(*point)
    cr.close_path()
    cr.fill()


def spawn(argv: list[str], env: dict[str, str] | None = None) -> bool:
    """Start a detached program. Returns False when the program is not found."""
    try:
        subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
            env=env,
        )
        return True
    except OSError as exc:
        print(f"aura: cannot start {argv[0]}: {exc}", file=sys.stderr)
        return False


def power_command(action: str) -> list[str]:
    """Systemd power action with the NOPASSWD sudo rule installed by Aura OS."""
    return ["sudo", "-n", "/usr/bin/systemctl", action]


def _layer_shell_module():
    """Return the Gtk4LayerShell module when running on Wayland, else None."""
    if not os.environ.get("WAYLAND_DISPLAY"):
        return None
    try:
        gi.require_version("Gtk4LayerShell", "1.0")
        from gi.repository import Gtk4LayerShell  # type: ignore

        return Gtk4LayerShell
    except (ValueError, ImportError):
        return None


def layer_setup(
    window: Gtk.Window,
    *,
    namespace: str,
    layer: str = "overlay",
    anchors: tuple[str, ...] = ("top", "left", "right", "bottom"),
    exclusive_zone: int = -1,
    keyboard: str = "none",
) -> bool:
    """Put a window on the Wayland layer shell. Returns False when unavailable."""
    module = _layer_shell_module()
    if module is None:
        return False
    try:
        module.init_for_window(window)
        module.set_namespace(window, namespace)

        layers = {
            "background": module.Layer.BACKGROUND,
            "bottom": module.Layer.BOTTOM,
            "top": module.Layer.TOP,
            "overlay": module.Layer.OVERLAY,
        }
        module.set_layer(window, layers[layer])

        edges = {
            "top": module.Edge.TOP,
            "bottom": module.Edge.BOTTOM,
            "left": module.Edge.LEFT,
            "right": module.Edge.RIGHT,
        }
        for anchor in ("top", "bottom", "left", "right"):
            module.set_anchor(window, edges[anchor], anchor in anchors)

        module.set_exclusive_zone(window, exclusive_zone)

        modes = {
            "none": module.KeyboardMode.NONE,
            "on_demand": module.KeyboardMode.ON_DEMAND,
            "exclusive": module.KeyboardMode.EXCLUSIVE,
        }
        module.set_keyboard_mode(window, modes[keyboard])
        return True
    except Exception as exc:  # pragma: no cover - depends on the compositor
        print(f"aura: layer-shell setup failed for {namespace}: {exc}", file=sys.stderr)
        return False


def layer_reanchor(
    window: Gtk.Window,
    *,
    anchors: tuple[str, ...],
    exclusive_zone: int = -1,
) -> bool:
    """Move an existing layer-shell window to new edges (for the panel position)."""
    module = _layer_shell_module()
    if module is None:
        return False
    try:
        edges = {
            "top": module.Edge.TOP,
            "bottom": module.Edge.BOTTOM,
            "left": module.Edge.LEFT,
            "right": module.Edge.RIGHT,
        }
        for anchor in ("top", "bottom", "left", "right"):
            module.set_anchor(window, edges[anchor], anchor in anchors)
        module.set_exclusive_zone(window, exclusive_zone)
        return True
    except Exception as exc:  # pragma: no cover - depends on the compositor
        print(f"aura: layer-shell reanchor failed: {exc}", file=sys.stderr)
        return False


def monitor_size() -> tuple[int, int]:
    """Size of the first monitor, used as a fallback without layer-shell (e.g. X11)."""
    display = Gdk.Display.get_default()
    if display is not None:
        monitors = display.get_monitors()
        if monitors is not None and monitors.get_n_items() > 0:
            geometry = monitors.get_item(0).get_geometry()
            return geometry.width, geometry.height
    return 1280, 800
