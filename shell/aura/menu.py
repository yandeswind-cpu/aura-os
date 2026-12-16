"""Aura application menu.

A full-screen overlay on the Wayland overlay layer with a search field, an
application grid and power actions. Only one instance lives at a time: a second
call (`aura-menu --toggle`) closes the open menu through a Unix socket.
"""

from __future__ import annotations

import socket
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from . import i18n  # noqa: E402
from .apps import App, launch, load_apps  # noqa: E402
from .common import (  # noqa: E402
    configure_icon_theme,
    layer_setup,
    load_css,
    monitor_size,
    power_command,
    spawn,
)

MENU_SOCKET = "\0aura-menu"
COLUMNS = 4


def _icon_image(name: str, size: int) -> Gtk.Image:
    if name.startswith("/"):
        if Path(name).exists():
            image = Gtk.Image.new_from_file(name)
            image.set_pixel_size(size)
            return image
        name = "application-x-executable"
    display = Gdk.Display.get_default()
    theme = Gtk.IconTheme.get_for_display(display) if display is not None else None
    if theme is None or not name or not theme.has_icon(name):
        name = "application-x-executable"
    image = Gtk.Image.new_from_icon_name(name)
    image.set_pixel_size(size)
    return image


class MenuWindow(Gtk.ApplicationWindow):
    def __init__(self, application: Gtk.Application) -> None:
        super().__init__(application=application)
        self.set_title("Aura")
        self.set_decorated(False)
        self.add_css_class("aura-menu-window")
        self._lang = i18n.current_lang()
        self.tiles: list[tuple[Gtk.FlowBoxChild, App]] = []

        self._build()
        placed = layer_setup(
            self,
            namespace="aura-menu",
            layer="overlay",
            anchors=("top", "bottom", "left", "right"),
            exclusive_zone=-1,
            keyboard="exclusive",
        )
        if not placed:
            # Fallback for X11 or a compositor without layer-shell.
            width, height = monitor_size()
            self.set_default_size(width, height)
        self._setup_keys()

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.add_css_class("menu-backdrop")
        self.set_child(root)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        card.add_css_class("menu-card")
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.CENTER)
        card.set_size_request(960, 620)
        root.append(card)

        self.search = Gtk.SearchEntry()
        self.search.add_css_class("menu-search")
        self.search.set_placeholder_text(i18n.t("menu_search_placeholder", self._lang))
        self.search.set_size_request(-1, 50)
        self.search.connect("search-changed", self._on_search_changed)
        card.append(self.search)

        self.flow = Gtk.FlowBox()
        self.flow.add_css_class("app-grid")
        self.flow.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.flow.set_homogeneous(True)
        self.flow.set_min_children_per_line(COLUMNS)
        self.flow.set_max_children_per_line(COLUMNS)
        self.flow.set_row_spacing(6)
        self.flow.set_column_spacing(6)
        self.flow.set_valign(Gtk.Align.START)
        self.flow.set_halign(Gtk.Align.FILL)
        self.flow.connect("child-activated", self._on_child_activated)

        for app in load_apps():
            self.flow.append(self._make_tile(app))

        self.scroller = Gtk.ScrolledWindow()
        self.scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroller.set_vexpand(True)
        self.scroller.set_child(self.flow)

        self.empty = Gtk.Label(label=i18n.t("menu_empty", self._lang))
        self.empty.add_css_class("menu-empty")
        self.empty.set_halign(Gtk.Align.CENTER)
        self.empty.set_valign(Gtk.Align.CENTER)
        self.empty.set_visible(False)

        overlay = Gtk.Overlay()
        overlay.set_vexpand(True)
        overlay.set_child(self.scroller)
        overlay.add_overlay(self.empty)
        card.append(overlay)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hint = Gtk.Label(label=i18n.t("menu_hint", self._lang))
        hint.add_css_class("menu-hint")
        hint.set_hexpand(True)
        hint.set_halign(Gtk.Align.START)
        footer.append(hint)
        for key, action in (("power_off", "poweroff"), ("power_reboot", "reboot")):
            button = Gtk.Button(label=i18n.t(key, self._lang))
            button.add_css_class("menu-power")
            button.connect("clicked", self._on_power_clicked, action)
            footer.append(button)
        card.append(footer)

        children = self._visible_children()
        if children:
            self.flow.select_child(children[0])

    def _make_tile(self, app: App) -> Gtk.FlowBoxChild:
        child = Gtk.FlowBoxChild()
        child.add_css_class("app-tile")

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_valign(Gtk.Align.CENTER)
        box.set_margin_top(4)
        box.set_margin_bottom(4)

        icon = _icon_image(app.icon, 48)
        icon.add_css_class("app-icon")
        box.append(icon)

        label = Gtk.Label(label=app.name)
        label.add_css_class("app-name")
        label.set_justify(Gtk.Justification.CENTER)
        label.set_wrap(True)
        label.set_lines(2)
        label.set_ellipsize(Pango.EllipsizeMode.END)
        label.set_max_width_chars(18)
        box.append(label)

        child.set_child(box)
        child.set_tooltip_text(app.comment or app.name)
        self.tiles.append((child, app))
        return child

    # ------------------------------------------------------------------ input
    def _setup_keys(self) -> None:
        controller = Gtk.EventControllerKey()
        controller.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        controller.connect("key-pressed", self._on_key)
        self.add_controller(controller)

    def _on_key(self, _controller, keyval, _keycode, state) -> bool:
        if keyval == Gdk.KEY_Escape:
            self.close()
            return True
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_ISO_Enter):
            self._launch_selected()
            return True

        focus = self.get_focus()
        in_grid = focus is not None and (focus is self.flow or self.flow.is_ancestor(focus))
        if in_grid:
            modifiers = state & (
                Gdk.ModifierType.CONTROL_MASK
                | Gdk.ModifierType.ALT_MASK
                | Gdk.ModifierType.SUPER_MASK
            )
            if modifiers == 0:
                char = Gdk.keyval_to_unicode(keyval)
                if char >= 0x20 and char != 0x7F:
                    # Typing in the grid goes back to the search field.
                    self.search.grab_focus()
                    self.search.set_text(self.search.get_text() + chr(char))
                    self.search.set_position(-1)
                    return True
            return False

        # Focus is in the search field: arrow keys and Tab move into the grid.
        if keyval in (Gdk.KEY_Down, Gdk.KEY_Up, Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Tab):
            visible = self._visible_children()
            if not visible:
                return True
            selected = self.flow.get_selected_children()
            target = selected[0] if selected and selected[0] in visible else visible[0]
            self.flow.select_child(target)
            self.flow.grab_focus()
            return True
        return False

    # ----------------------------------------------------------------- search
    def _visible_children(self) -> list[Gtk.FlowBoxChild]:
        return [child for child, _app in self.tiles if child.get_visible()]

    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        words = entry.get_text().strip().casefold().split()
        first = None
        for child, app in self.tiles:
            haystack = f"{app.name} {app.comment} {app.desktop_id} {' '.join(app.categories)}".casefold()
            matches = all(word in haystack for word in words)
            child.set_visible(matches)
            if matches and first is None:
                first = child
        self.empty.set_visible(first is None)
        if first is not None:
            self.flow.select_child(first)
            self.scroller.get_vadjustment().set_value(0)

    # ---------------------------------------------------------------- actions
    def _launch_selected(self) -> None:
        selected = self.flow.get_selected_children()
        if not selected:
            return
        self._launch_child(selected[0])

    def _on_child_activated(self, _flow: Gtk.FlowBox, child: Gtk.FlowBoxChild) -> None:
        self._launch_child(child)

    def _launch_child(self, child: Gtk.FlowBoxChild) -> None:
        for candidate, app in self.tiles:
            if candidate is child:
                launch(app)
                break
        self.close()

    def _on_power_clicked(self, _button: Gtk.Button, action: str) -> None:
        spawn(power_command(action))
        self.close()


class AuraMenu(Gtk.Application):
    def __init__(self, server: socket.socket) -> None:
        super().__init__(
            application_id="org.auraos.AuraMenu",
            flags=Gio.ApplicationFlags.NON_UNIQUE,
        )
        self.server = server
        self.window: MenuWindow | None = None

    def do_activate(self) -> None:
        configure_icon_theme()
        load_css()
        self.window = MenuWindow(self)
        self.window.present()
        self.window.search.grab_focus()
        GLib.io_add_watch(
            self.server,
            GLib.PRIORITY_DEFAULT,
            GLib.IOCondition.IN | GLib.IOCondition.HUP,
            self._on_toggle_request,
        )

    def _on_toggle_request(self, *args) -> bool:
        try:
            connection, _addr = self.server.accept()
            connection.settimeout(0.2)
            try:
                connection.recv(64)
            except OSError:
                pass
            connection.close()
        except OSError:
            pass
        self._close_menu()
        return False

    def _close_menu(self) -> None:
        if self.window is not None:
            self.window.close()


def _listen() -> socket.socket | None:
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
    try:
        server.bind(MENU_SOCKET)
        server.listen(1)
        return server
    except OSError:
        server.close()
        return None


def _send_toggle() -> None:
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
    try:
        client.connect(MENU_SOCKET)
        client.sendall(b"toggle\n")
    except OSError:
        pass
    finally:
        client.close()


def main() -> int:
    server = _listen()
    if server is None:
        # A menu is already open: ask it to close and exit.
        _send_toggle()
        return 0
    app = AuraMenu(server)
    try:
        return app.run([sys.argv[0] if sys.argv else "aura-menu"])
    finally:
        server.close()


if __name__ == "__main__":
    raise SystemExit(main())
