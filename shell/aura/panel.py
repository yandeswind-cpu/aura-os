"""Aura panel: the taskbar of the Aura desktop.

It can sit at the top, bottom, left or right edge (Settings -> Panel).
Start: Aura menu button and the pinned applications of the taskbar.
Middle: buttons of open windows (through aura-toplevel).
End (tray): sound, brightness, network, battery (if present), clock, Settings
button and the power menu. Tray buttons open the matching Settings page.
"""

from __future__ import annotations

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

from . import i18n, pinned, settings_core  # noqa: E402
from .apps import App, launch, load_apps  # noqa: E402
from .common import (  # noqa: E402
    configure_icon_theme,
    draw_logo,
    layer_setup,
    layer_reanchor,
    load_css,
    monitor_size,
    power_command,
    spawn,
)

PANEL_HEIGHT = 40
PANEL_WIDTH = 56
SOUND_POLL_SECONDS = 10
ICON_SIZE = 18
PANEL_ANCHORS = {
    "top": ("top", "left", "right"),
    "bottom": ("bottom", "left", "right"),
    "left": ("left", "top", "bottom"),
    "right": ("right", "top", "bottom"),
}


def clock_text(now: datetime, lang: str | None = None) -> str:
    return i18n.clock_text(now, lang)


def network_state(lang: str | None = None) -> tuple[str, str]:
    """Return (symbolic icon name, text) for the current network state."""
    net = Path("/sys/class/net")
    wifi = wired = False
    if net.is_dir():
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
        return "network-wireless-symbolic", i18n.t("net_wifi", lang)
    if wired:
        return "network-wired-symbolic", i18n.t("net_wired", lang)
    return "network-offline-symbolic", i18n.t("net_none", lang)


def network_text(lang: str | None = None) -> str:
    return network_state(lang)[1]


def battery_text(lang: str | None = None) -> str:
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
            return i18n.t("battery_charging", lang, capacity)
        return i18n.t("battery", lang, capacity)
    return ""


def sound_icon_name(state: settings_core.SoundState) -> str:
    if not state.available or state.muted or state.volume == 0:
        return "audio-volume-muted-symbolic"
    if state.volume < 34:
        return "audio-volume-low-symbolic"
    if state.volume < 67:
        return "audio-volume-medium-symbolic"
    return "audio-volume-high-symbolic"


def _icon_image(name: str, size: int = ICON_SIZE) -> Gtk.Image:
    if name.startswith("/") and Path(name).exists():
        image = Gtk.Image.new_from_file(name)
    else:
        display = Gdk.Display.get_default()
        theme = Gtk.IconTheme.get_for_display(display) if display is not None else None
        if theme is None or not name or not theme.has_icon(name):
            name = "application-x-executable"
        image = Gtk.Image.new_from_icon_name(name)
    image.set_pixel_size(size)
    return image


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
        self._sound_busy = False
        self._sound_icon = "audio-volume-muted-symbolic"
        self._lang = i18n.current_lang()
        self._settings_mtime = i18n.settings_mtime()
        self._pinned_mtime = pinned.pinned_mtime()
        self._apps: list[App] = []
        self._pinned_buttons: list[tuple[Gtk.Button, App]] = []
        self._power_items: list[tuple[Gtk.Button, str]] = []
        self._windows: list[dict] = []
        self._position = i18n.current_panel_position()
        self._vertical = self._position in ("left", "right")

        self._build()

        placed = layer_setup(
            self,
            namespace="aura-panel",
            layer="top",
            anchors=PANEL_ANCHORS[self._position],
            exclusive_zone=self._zone_size(),
            keyboard="none",
        )
        self._layer_placed = placed
        if not placed:
            self._fallback_size()
        self._apply_position(self._position, update_layer=False)

        self.watcher = ToplevelWatcher(self._on_windows)
        self.watcher.start()

        self.connect("map", lambda *_: self._start_timers())
        self.connect("unmap", lambda *_: self._stop_timers())

    # ------------------------------------------------------------------ build
    def _t(self, key: str, *args) -> str:
        return i18n.t(key, self._lang, *args)

    def _build(self) -> None:
        self.root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.root.add_css_class("panel-root")
        self.root.set_size_request(-1, PANEL_HEIGHT)
        self.set_child(self.root)
        root = self.root

        # Menu button: logo + wordmark.
        menu_button = Gtk.Button()
        menu_button.add_css_class("panel-menu-btn")
        menu_button.set_tooltip_text(self._t("app_menu_tooltip"))
        self._menu_content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        logo = Gtk.DrawingArea()
        logo.set_content_width(18)
        logo.set_content_height(18)
        logo.set_valign(Gtk.Align.CENTER)
        logo.set_draw_func(draw_logo)
        self._menu_content.append(logo)
        self._brand = Gtk.Label(label="Aura")
        self._brand.add_css_class("panel-brand")
        self._menu_content.append(self._brand)
        menu_button.set_child(self._menu_content)
        menu_button.connect("clicked", self._on_menu_clicked)
        root.append(menu_button)
        self._menu_button = menu_button

        # Taskbar: pinned applications.
        self.pinned_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.pinned_box.add_css_class("panel-pinned")
        root.append(self.pinned_box)

        self._separator = Gtk.Box()
        self._separator.add_css_class("panel-sep")
        root.append(self._separator)

        # Open windows.
        self.tasks = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.tasks.add_css_class("panel-tasks")
        self.tasks.set_hexpand(True)
        self.tasks.set_halign(Gtk.Align.START)
        root.append(self.tasks)

        # In vertical panels this spacer pushes the tray to the bottom edge.
        self._spacer = Gtk.Box()
        self._spacer.set_visible(False)
        root.append(self._spacer)

        # Tray.
        self.tray = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.tray.add_css_class("panel-tray")
        root.append(self.tray)
        tray = self.tray

        sound_button = Gtk.Button()
        sound_button.add_css_class("panel-icon-btn")
        sound_button.add_css_class("tray-btn")
        sound_button.set_tooltip_text(self._t("tray_sound_tooltip"))
        self._sound_image = Gtk.Image.new_from_icon_name(self._sound_icon)
        self._sound_image.set_pixel_size(ICON_SIZE)
        sound_button.set_child(self._sound_image)
        sound_button.connect("clicked", lambda *_: self._open_settings("sound"))
        tray.append(sound_button)
        self._sound_button = sound_button

        brightness_button = Gtk.Button()
        brightness_button.add_css_class("panel-icon-btn")
        brightness_button.add_css_class("tray-btn")
        brightness_button.set_tooltip_text(self._t("tray_brightness_tooltip"))
        brightness_button.set_child(_icon_image("display-brightness-symbolic"))
        brightness_button.connect("clicked", lambda *_: self._open_settings("brightness"))
        tray.append(brightness_button)
        self._brightness_button = brightness_button

        self.net_button = Gtk.Button()
        self.net_button.add_css_class("panel-icon-btn")
        self.net_button.add_css_class("tray-btn")
        self._net_image = Gtk.Image.new_from_icon_name("network-offline-symbolic")
        self._net_image.set_pixel_size(ICON_SIZE)
        self.net_button.set_child(self._net_image)
        self.net_button.connect("clicked", lambda *_: self._open_settings("wifi"))
        tray.append(self.net_button)

        self.battery_label = Gtk.Label(label="")
        self.battery_label.add_css_class("panel-chip")
        self.battery_label.set_visible(False)
        tray.append(self.battery_label)

        # Clock: a button that opens Settings.
        clock_button = Gtk.Button()
        clock_button.add_css_class("panel-clock-btn")
        clock_button.set_tooltip_text(self._t("panel_settings_tooltip"))
        self.clock_label = Gtk.Label(label=clock_text(datetime.now(), self._lang))
        self.clock_label.add_css_class("panel-clock")
        clock_button.set_child(self.clock_label)
        clock_button.connect("clicked", lambda *_: self._open_settings())
        tray.append(clock_button)
        self._clock_button = clock_button

        # Settings button.
        settings_button = Gtk.Button()
        settings_button.add_css_class("panel-icon-btn")
        settings_button.add_css_class("tray-btn")
        settings_button.set_tooltip_text(self._t("panel_settings_tooltip"))
        settings_button.set_child(_icon_image("preferences-system-symbolic"))
        settings_button.connect("clicked", lambda *_: self._open_settings())
        tray.append(settings_button)
        self._settings_button = settings_button

        # Power menu.
        power_button = Gtk.MenuButton()
        power_button.add_css_class("panel-icon-btn")
        power_button.add_css_class("tray-btn")
        power_button.set_tooltip_text(self._t("panel_power_tooltip"))
        power_button.set_child(_icon_image("system-shutdown-symbolic"))
        power_button.set_popover(self._build_power_popover())
        tray.append(power_button)
        self._power_button = power_button

        self._build_pinned()

    def _zone_size(self) -> int:
        return PANEL_WIDTH if self._position in ("left", "right") else PANEL_HEIGHT

    def _fallback_size(self) -> None:
        width, height = monitor_size()
        if self._position in ("left", "right"):
            self.set_default_size(PANEL_WIDTH, height)
        else:
            self.set_default_size(width, PANEL_HEIGHT)

    def _apply_position(self, position: str, *, update_layer: bool = True) -> None:
        self._position = position
        vertical = position in ("left", "right")
        self._vertical = vertical
        for name in ("panel-top", "panel-bottom", "panel-left", "panel-right"):
            self.root.remove_css_class(name)
        self.root.add_css_class(f"panel-{position}")
        orientation = Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL
        for box in (self.root, self.pinned_box, self.tasks, self.tray):
            box.set_orientation(orientation)
        if vertical:
            self.root.set_size_request(PANEL_WIDTH, -1)
            self._menu_content.set_spacing(0)
            self._brand.set_visible(False)
            self._menu_button.set_halign(Gtk.Align.CENTER)
            self.pinned_box.set_halign(Gtk.Align.CENTER)
            self.tasks.set_hexpand(False)
            self.tasks.set_halign(Gtk.Align.FILL)
            self._spacer.set_visible(True)
            self._spacer.set_vexpand(True)
            self.tray.set_halign(Gtk.Align.CENTER)
        else:
            self.root.set_size_request(-1, PANEL_HEIGHT)
            self._menu_content.set_spacing(7)
            self._brand.set_visible(True)
            self._menu_button.set_halign(Gtk.Align.FILL)
            self.pinned_box.set_halign(Gtk.Align.FILL)
            self.tasks.set_hexpand(True)
            self.tasks.set_halign(Gtk.Align.START)
            self._spacer.set_visible(False)
            self._spacer.set_vexpand(False)
            self.tray.set_halign(Gtk.Align.FILL)
        self._update_clock_label()
        self._render_tasks(self._windows)
        if update_layer:
            if self._layer_placed:
                layer_reanchor(
                    self,
                    anchors=PANEL_ANCHORS[position],
                    exclusive_zone=PANEL_WIDTH if vertical else PANEL_HEIGHT,
                )
            else:
                self._fallback_size()
        self.queue_resize()

    def _update_clock_label(self) -> None:
        now = datetime.now()
        if self._vertical:
            self.clock_label.set_label(i18n.clock_short_text(now))
        else:
            self.clock_label.set_label(clock_text(now, self._lang))

    def _build_pinned(self, reload_apps: bool = False) -> None:
        while True:
            child = self.pinned_box.get_first_child()
            if child is None:
                break
            self.pinned_box.remove(child)
        self._pinned_buttons = []
        if reload_apps or not self._apps:
            self._apps = load_apps()
        for app in pinned.resolve_pinned(pinned.pinned_ids(), self._apps):
            button = Gtk.Button()
            button.add_css_class("panel-icon-btn")
            button.add_css_class("pinned-btn")
            button.set_child(_icon_image(pinned.icon_for(app)))
            button.set_tooltip_text(self._t("pinned_tooltip", app.name))
            button.connect("clicked", lambda _button, item=app: launch(item))
            self.pinned_box.append(button)
            self._pinned_buttons.append((button, app))

    def _build_power_popover(self) -> Gtk.Popover:
        popover = Gtk.Popover()
        popover.add_css_class("power-popover")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self._power_items = []
        for key, action, css in (
            ("power_off", "poweroff", "danger"),
            ("power_reboot", "reboot", "danger"),
        ):
            button = Gtk.Button(label=self._t(key))
            button.add_css_class("power-item")
            button.add_css_class(css)
            button.connect("clicked", self._on_power_clicked, action, popover)
            box.append(button)
            self._power_items.append((button, key))
        popover.set_child(box)
        return popover

    def _retranslate(self) -> None:
        self._menu_button.set_tooltip_text(self._t("app_menu_tooltip"))
        self._sound_button.set_tooltip_text(self._t("tray_sound_tooltip"))
        self._brightness_button.set_tooltip_text(self._t("tray_brightness_tooltip"))
        self._clock_button.set_tooltip_text(self._t("panel_settings_tooltip"))
        self._settings_button.set_tooltip_text(self._t("panel_settings_tooltip"))
        self._power_button.set_tooltip_text(self._t("panel_power_tooltip"))
        for button, key in self._power_items:
            button.set_label(self._t(key))
        self._update_clock_label()
        self._build_pinned(reload_apps=True)
        self._refresh_status()

    # ----------------------------------------------------------------- timers
    def _start_timers(self) -> None:
        if self._clock_source:
            return
        self._refresh_status()
        self._request_sound_state()
        self._clock_source = GLib.timeout_add_seconds(1, self._tick)
        GLib.timeout_add_seconds(4, self._status_tick)
        GLib.timeout_add_seconds(SOUND_POLL_SECONDS, self._sound_tick)

    def _stop_timers(self) -> None:
        if self._clock_source:
            GLib.source_remove(self._clock_source)
            self._clock_source = 0

    def _tick(self) -> bool:
        mtime = i18n.settings_mtime()
        if mtime != self._settings_mtime:
            self._settings_mtime = mtime
            self._lang = i18n.current_lang()
            self._retranslate()
            position = i18n.current_panel_position()
            if position != self._position:
                self._apply_position(position)
        pinned_mtime = pinned.pinned_mtime()
        if pinned_mtime != self._pinned_mtime:
            self._pinned_mtime = pinned_mtime
            self._build_pinned()
        self._update_clock_label()
        return True

    def _status_tick(self) -> bool:
        self._refresh_status()
        return True

    def _sound_tick(self) -> bool:
        self._request_sound_state()
        return True

    def _request_sound_state(self) -> None:
        if self._sound_busy:
            return
        self._sound_busy = True

        def worker() -> None:
            state = settings_core.sound_state()
            GLib.idle_add(self._show_sound_state, state)

        threading.Thread(target=worker, daemon=True).start()

    def _show_sound_state(self, state: settings_core.SoundState) -> bool:
        self._sound_busy = False
        name = sound_icon_name(state)
        if name != self._sound_icon:
            self._sound_icon = name
            self._sound_image.set_from_icon_name(name)
        return False

    def _refresh_status(self) -> None:
        icon_name, text = network_state(self._lang)
        self._net_image.set_from_icon_name(icon_name)
        self.net_button.set_tooltip_text(self._t("tray_network_tooltip", text))
        battery = battery_text(self._lang)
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

    def _settings_argv(self) -> list[str]:
        override = os.environ.get("AURA_SETTINGS_CMD")
        if override:
            return shlex.split(override)
        if Path("/usr/bin/aura-settings").exists():
            return ["/usr/bin/aura-settings"]
        return [sys.executable, "-m", "aura.settings"]

    def _on_menu_clicked(self, _button: Gtk.Button) -> None:
        spawn(self._menu_argv())

    def _open_settings(self, page: str | None = None) -> None:
        argv = self._settings_argv()
        if page:
            argv += ["--page", page]
        spawn(argv)

    def _on_power_clicked(self, _button: Gtk.Button, action: str, popover: Gtk.Popover) -> None:
        popover.popdown()
        spawn(power_command(action))

    def _on_task_clicked(self, _button: Gtk.Button, window_id: str) -> None:
        self.watcher.command("activate", window_id)

    def _on_task_middle_click(self, _gesture, _n_press: int, _x: float, _y: float, window_id: str) -> None:
        self.watcher.command("close", window_id)

    def _on_windows(self, windows: list[dict]) -> bool:
        self._windows = windows
        self._render_tasks(windows)
        return False

    def _render_tasks(self, windows: list[dict]) -> None:
        while True:
            child = self.tasks.get_first_child()
            if child is None:
                break
            self.tasks.remove(child)
        max_chars = 5 if self._vertical else 24
        for window in windows:
            title = window["title"] or window["app_id"] or self._t("task_window")
            button = Gtk.Button()
            button.add_css_class("task-btn")
            if window["active"]:
                button.add_css_class("active")
            label = Gtk.Label(label=title)
            label.set_ellipsize(Pango.EllipsizeMode.END)
            label.set_max_width_chars(max_chars)
            button.set_child(label)
            button.set_tooltip_text(f"{title}\n{self._t('task_close_hint')}")
            button.connect("clicked", self._on_task_clicked, window["id"])
            gesture = Gtk.GestureClick()
            gesture.set_button(Gdk.BUTTON_MIDDLE)
            gesture.connect("pressed", self._on_task_middle_click, window["id"])
            button.add_controller(gesture)
            self.tasks.append(button)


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
