"""Aura panel: the top bar of the Aura desktop.

Left: Aura menu button and the list of open windows.
Right: network state, battery (if present), clock and power menu.
"""

from __future__ import annotations

import math
import os
import shlex
import shutil
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from .common import (  # noqa: E402
    configure_icon_theme,
    layer_setup,
    load_css,
    monitor_size,
    power_command,
    spawn,
)

PANEL_HEIGHT = 40

WEEKDAYS = ("пн", "вт", "ср", "чт", "пт", "сб", "вс")
MONTHS = ("янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек")


def clock_text(now: datetime) -> str:
    return f"{WEEKDAYS[now.weekday()]}, {now.day} {MONTHS[now.month - 1]}  {now:%H:%M}"


def network_text() -> str:
    net = Path("/sys/class/net")
    if not net.is_dir():
        return ""
    wifi = wired = False
    for entry in net.iterdir():
        name = entry.name
        if name == "lo" or name.startswith(("docker", "veth", "br-", "virbr", "tun", "tap")):
            continue
        try:
            state = (entry / "operstate").read_text().strip()
        except OSError:
            continue
        if state != "up":
            continue
        if name.startswith("wl"):
            wifi = True
        elif (entry / "device").exists() or name.startswith(("eth", "en")):
            wired = True
    if wifi:
        return "Wi-Fi"
    if wired:
        return "Сеть"
    return "Нет сети"


def battery_text() -> str:
    supply = Path("/sys/class/power_supply")
    if not supply.is_dir():
        return ""
    for entry in sorted(supply.glob("BAT*")):
        try:
            capacity = int((entry / "capacity").read_text().strip())
        except (OSError, ValueError):
            continue
        status = ""
        try:
            status = (entry / "status").read_text().strip()
        except OSError:
            pass
        if status == "Charging":
            return f"Батарея {capacity}% (зарядка)"
        return f"Батарея {capacity}%"
    return ""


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


class ToplevelWatcher:
    """Reads window snapshots from aura-toplevel (wlr-foreign-toplevel bridge)."""

    def __init__(self, on_snapshot) -> None:
        self.on_snapshot = on_snapshot
        self.helper = shutil.which("aura-toplevel")
        self.process: subprocess.Popen | None = None

    def start(self) -> None:
        if not self.helper:
            return
        try:
            self.process = subprocess.Popen(
                [self.helper],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
                close_fds=True,
            )
        except OSError:
            self.process = None
            return
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self) -> None:
        if self.process is None or self.process.stdout is None:
            return
        windows: list[dict] = []
        for line in self.process.stdout:
            line = line.rstrip("\n")
            if line == "BEGIN":
                windows = []
            elif line == "END":
                GLib.idle_add(self.on_snapshot, windows)
            elif line.startswith("W\t"):
                parts = line.split("\t")
                if len(parts) >= 5:
                    flags = parts[2]
                    windows.append(
                        {
                            "id": parts[1],
                            "active": "a" in flags,
                            "minimized": "m" in flags,
                            "title": parts[3],
                            "app_id": parts[4],
                        }
                    )

    def command(self, action: str, window_id: str) -> None:
        if self.helper:
            spawn([self.helper, action, str(window_id)])


class PanelWindow(Gtk.ApplicationWindow):
    def __init__(self, application: Gtk.Application) -> None:
        super().__init__(application=application)
        self.set_title("Aura Panel")
        self.set_decorated(False)
        self.add_css_class("aura-panel-window")
        self._clock_source = 0

        self._build()

        placed = layer_setup(
            self,
            namespace="aura-panel",
            layer="top",
            anchors=("top", "left", "right"),
            exclusive_zone=PANEL_HEIGHT,
            keyboard="none",
        )
        if not placed:
            width, _height = monitor_size()
            self.set_default_size(width, PANEL_HEIGHT)

        self.watcher = ToplevelWatcher(self._on_windows)
        self.watcher.start()

        self.connect("map", lambda *_: self._start_timers())
        self.connect("unmap", lambda *_: self._stop_timers())

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        root.add_css_class("panel-root")
        root.set_size_request(-1, PANEL_HEIGHT)
        self.set_child(root)

        # Menu button: logo + wordmark.
        menu_button = Gtk.Button()
        menu_button.add_css_class("panel-menu-btn")
        menu_button.set_tooltip_text("Меню приложений (Super или Super+Space)")
        menu_content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        logo = Gtk.DrawingArea()
        logo.set_content_width(18)
        logo.set_content_height(18)
        logo.set_valign(Gtk.Align.CENTER)
        logo.set_draw_func(draw_logo)
        menu_content.append(logo)
        brand = Gtk.Label(label="Aura")
        brand.add_css_class("panel-brand")
        menu_content.append(brand)
        menu_button.set_child(menu_content)
        menu_button.connect("clicked", self._on_menu_clicked)
        root.append(menu_button)
        self._menu_button = menu_button

        # Open windows.
        self.tasks = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.tasks.add_css_class("panel-tasks")
        self.tasks.set_hexpand(True)
        self.tasks.set_halign(Gtk.Align.START)
        root.append(self.tasks)

        # Status area.
        self.net_label = Gtk.Label(label="")
        self.net_label.add_css_class("panel-chip")
        root.append(self.net_label)

        self.battery_label = Gtk.Label(label="")
        self.battery_label.add_css_class("panel-chip")
        self.battery_label.set_visible(False)
        root.append(self.battery_label)

        self.clock_label = Gtk.Label(label=clock_text(datetime.now()))
        self.clock_label.add_css_class("panel-clock")
        root.append(self.clock_label)

        # Power menu.
        power_button = Gtk.MenuButton()
        power_button.add_css_class("panel-icon-btn")
        power_button.set_tooltip_text("Питание")
        power_button.set_icon_name("system-shutdown-symbolic")
        power_button.set_popover(self._build_power_popover())
        root.append(power_button)

    def _build_power_popover(self) -> Gtk.Popover:
        popover = Gtk.Popover()
        popover.add_css_class("power-popover")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        for text, action, css in (
            ("Выключить", "poweroff", "danger"),
            ("Перезагрузить", "reboot", "danger"),
        ):
            button = Gtk.Button(label=text)
            button.add_css_class("power-item")
            button.add_css_class(css)
            button.connect("clicked", self._on_power_clicked, action, popover)
            box.append(button)
        popover.set_child(box)
        return popover

    # ----------------------------------------------------------------- timers
    def _start_timers(self) -> None:
        if self._clock_source:
            return
        self._refresh_status()
        self._clock_source = GLib.timeout_add_seconds(1, self._tick)
        GLib.timeout_add_seconds(4, self._status_tick)

    def _stop_timers(self) -> None:
        if self._clock_source:
            GLib.source_remove(self._clock_source)
            self._clock_source = 0

    def _tick(self) -> bool:
        self.clock_label.set_label(clock_text(datetime.now()))
        return True

    def _status_tick(self) -> bool:
        self._refresh_status()
        return True

    def _refresh_status(self) -> None:
        self.net_label.set_label(network_text())
        battery = battery_text()
        self.battery_label.set_label(battery)
        self.battery_label.set_visible(bool(battery))

    # ---------------------------------------------------------------- actions
    def _menu_argv(self) -> list[str]:
        override = os.environ.get("AURA_MENU_CMD")
        if override:
            return shlex.split(override)
        if Path("/usr/bin/aura-menu").exists():
            return ["/usr/bin/aura-menu"]
        return [sys.executable, "-m", "aura.menu"]

    def _on_menu_clicked(self, _button: Gtk.Button) -> None:
        spawn(self._menu_argv())

    def _on_power_clicked(self, _button: Gtk.Button, action: str, popover: Gtk.Popover) -> None:
        popover.popdown()
        spawn(power_command(action))

    def _on_task_clicked(self, _button: Gtk.Button, window_id: str) -> None:
        self.watcher.command("activate", window_id)

    def _on_task_middle_click(self, _gesture, _n_press: int, _x: float, _y: float, window_id: str) -> None:
        self.watcher.command("close", window_id)

    def _on_windows(self, windows: list[dict]) -> bool:
        while True:
            child = self.tasks.get_first_child()
            if child is None:
                break
            self.tasks.remove(child)
        for window in windows:
            title = window["title"] or window["app_id"] or "Окно"
            button = Gtk.Button()
            button.add_css_class("task-btn")
            if window["active"]:
                button.add_css_class("active")
            label = Gtk.Label(label=title)
            label.set_ellipsize(Pango.EllipsizeMode.END)
            label.set_max_width_chars(24)
            button.set_child(label)
            button.set_tooltip_text(f"{title}\nСредняя кнопка — закрыть окно")
            button.connect("clicked", self._on_task_clicked, window["id"])
            gesture = Gtk.GestureClick()
            gesture.set_button(Gdk.BUTTON_MIDDLE)
            gesture.connect("pressed", self._on_task_middle_click, window["id"])
            button.add_controller(gesture)
            self.tasks.append(button)
        return False


class AuraPanel(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(
            application_id="org.auraos.AuraPanel",
            flags=Gio.ApplicationFlags.NON_UNIQUE,
        )
        self.window: PanelWindow | None = None

    def do_activate(self) -> None:
        configure_icon_theme()
        load_css()
        self.window = PanelWindow(self)
        self.window.present()


def main() -> int:
    app = AuraPanel()
    return app.run([sys.argv[0] if sys.argv else "aura-panel"])


if __name__ == "__main__":
    raise SystemExit(main())
