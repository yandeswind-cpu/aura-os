"""Aura Settings: a GTK4 window with pages for sound, brightness, Wi-Fi,
the system language and the panel position."""

from __future__ import annotations

import threading
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from . import i18n, settings_core  # noqa: E402
from .common import configure_icon_theme, draw_logo, load_css  # noqa: E402

PAGES = ("sound", "brightness", "wifi", "language", "panel")


class SettingsWindow(Gtk.ApplicationWindow):
    def __init__(self, application: Gtk.Application, page: str = "sound") -> None:
        super().__init__(application=application)
        self.add_css_class("settings-window")
        self.set_default_size(940, 620)
        self.set_size_request(760, 520)
        self._lang = i18n.current_lang()
        self.page = page if page in PAGES else "sound"

        self._sound_guard = False
        self._sound_timer = 0
        self._sound_muted = False
        self._bright_guard = False
        self._bright_timer = 0
        self._wifi_row_data: dict[Gtk.ListBoxRow, settings_core.WifiNetwork] = {}
        self._lang_rows: dict[Gtk.ListBoxRow, str] = {}
        self._lang_notice: tuple[bool, str, str] | None = None
        self._panel_notice: str | None = None
        self._dialog: Gtk.Window | None = None
        self._wifi_device = ""
        self._panel_rows: dict[Gtk.ListBoxRow, str] = {}
        self._panel_checks: dict[str, Gtk.Image] = {}

        self._build()

        controller = Gtk.EventControllerKey()
        controller.connect("key-pressed", self._on_key)
        self.add_controller(controller)

        GLib.idle_add(self._idle, self._load_sound_bg)
        self._load_brightness()
        GLib.idle_add(self._idle, self._load_wifi_bg)

    # ---------------------------------------------------------------- helpers
    def _tr(self, key: str, *args) -> str:
        return i18n.t(key, self._lang, *args)

    @staticmethod
    def _idle(func, *args) -> bool:
        func(*args)
        return False

    @staticmethod
    def _run_bg(func, on_done) -> None:
        def worker() -> None:
            result = func()
            GLib.idle_add(on_done, result)

        threading.Thread(target=worker, daemon=True).start()

    def _on_key(self, _controller, keyval, _keycode, _state) -> bool:
        if keyval == Gdk.KEY_Escape and self._dialog is None:
            self.close()
            return True
        return False

    def _page_shell(self, title_key: str, desc_key: str) -> tuple[Gtk.Box, Gtk.Box]:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        page.add_css_class("settings-page")
        title = Gtk.Label(label=self._tr(title_key))
        title.add_css_class("settings-page-title")
        title.set_halign(Gtk.Align.START)
        page.append(title)
        desc = Gtk.Label(label=self._tr(desc_key))
        desc.add_css_class("settings-desc")
        desc.set_halign(Gtk.Align.START)
        desc.set_wrap(True)
        desc.set_xalign(0.0)
        page.append(desc)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        card.add_css_class("settings-card")
        page.append(card)
        return page, card

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        self.set_title(self._tr("settings_title"))
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_child(root)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        header.add_css_class("settings-header")
        logo = Gtk.DrawingArea()
        logo.set_content_width(22)
        logo.set_content_height(22)
        logo.set_valign(Gtk.Align.CENTER)
        logo.set_draw_func(draw_logo)
        header.append(logo)
        heading = Gtk.Label(label=self._tr("settings_title"))
        heading.add_css_class("settings-title")
        header.append(heading)
        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        header.append(spacer)
        version = settings_core.os_version()
        if version:
            tagline = Gtk.Label(label=self._tr("os_tagline", version))
            tagline.add_css_class("settings-version")
            header.append(tagline)
        root.append(header)

        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=22)
        body.add_css_class("settings-body")
        body.set_vexpand(True)
        root.append(body)

        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        sidebar.add_css_class("settings-sidebar")
        sidebar.set_size_request(190, -1)
        body.append(sidebar)

        self.nav_buttons: dict[str, Gtk.Button] = {}
        for name, key, icon_name in (
            ("sound", "settings_sound", "audio-volume-high-symbolic"),
            ("brightness", "settings_brightness", "display-brightness-symbolic"),
            ("wifi", "settings_wifi", "network-wireless-symbolic"),
            ("language", "settings_language", "preferences-desktop-locale-symbolic"),
            ("panel", "settings_panel", "video-display-symbolic"),
        ):
            button = Gtk.Button()
            button.add_css_class("settings-nav-btn")
            content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            icon = Gtk.Image.new_from_icon_name(icon_name)
            icon.set_pixel_size(18)
            content.append(icon)
            label = Gtk.Label(label=self._tr(key))
            label.set_xalign(0.0)
            content.append(label)
            button.set_child(content)
            button.connect("clicked", self._on_nav, name)
            sidebar.append(button)
            self.nav_buttons[name] = button

        self.stack = Gtk.Stack()
        self.stack.set_hexpand(True)
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)
        body.append(self.stack)

        self.stack.add_named(self._build_sound_page(), "sound")
        self.stack.add_named(self._build_brightness_page(), "brightness")
        self.stack.add_named(self._build_wifi_page(), "wifi")
        self.stack.add_named(self._build_language_page(), "language")
        self.stack.add_named(self._build_panel_page(), "panel")
        self._show_page(self.page)

    def _on_nav(self, _button: Gtk.Button, name: str) -> None:
        self._show_page(name)

    def _show_page(self, name: str) -> None:
        if name not in PAGES:
            name = "sound"
        self.page = name
        if hasattr(self, "stack") and self.stack is not None:
            self.stack.set_visible_child_name(name)
        for key, button in self.nav_buttons.items():
            if key == name:
                button.add_css_class("active")
            else:
                button.remove_css_class("active")

    # ------------------------------------------------------------------ sound
    def _build_sound_page(self) -> Gtk.Widget:
        page, card = self._page_shell("settings_sound", "settings_sound_desc")

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        self.sound_icon = Gtk.Image.new_from_icon_name("audio-volume-high-symbolic")
        self.sound_icon.set_pixel_size(44)
        self.sound_icon.add_css_class("settings-hero-icon")
        top.append(self.sound_icon)
        top.append(self._section_label("sound_volume"))
        card.append(top)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        self.sound_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.sound_scale.set_draw_value(False)
        self.sound_scale.set_digits(0)
        self.sound_scale.set_hexpand(True)
        self.sound_scale.set_sensitive(False)
        self.sound_scale.connect("value-changed", self._on_sound_volume)
        row.append(self.sound_scale)
        self.sound_value = Gtk.Label(label="—")
        self.sound_value.add_css_class("settings-value")
        self.sound_value.set_size_request(64, -1)
        row.append(self.sound_value)
        card.append(row)

        mute_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        mute_label = Gtk.Label(label=self._tr("sound_mute"))
        mute_label.set_hexpand(True)
        mute_label.set_halign(Gtk.Align.START)
        mute_row.append(mute_label)
        self.sound_mute = Gtk.Switch()
        self.sound_mute.set_sensitive(False)
        self.sound_mute.set_valign(Gtk.Align.CENTER)
        self.sound_mute.connect("notify::active", self._on_sound_mute)
        mute_row.append(self.sound_mute)
        card.append(mute_row)

        self.sound_msg = Gtk.Label(label="")
        self.sound_msg.add_css_class("settings-message")
        self.sound_msg.set_wrap(True)
        self.sound_msg.set_xalign(0.0)
        self.sound_msg.set_visible(False)
        card.append(self.sound_msg)

        self.sound_backend_label = Gtk.Label(label="")
        self.sound_backend_label.add_css_class("settings-muted")
        self.sound_backend_label.set_halign(Gtk.Align.START)
        self.sound_backend_label.set_visible(False)
        card.append(self.sound_backend_label)
        return page

    def _section_label(self, key: str) -> Gtk.Label:
        label = Gtk.Label(label=self._tr(key))
        label.add_css_class("settings-section")
        label.set_halign(Gtk.Align.START)
        label.set_hexpand(True)
        return label

    def _load_sound_bg(self) -> None:
        state = settings_core.sound_state()
        GLib.idle_add(self._show_sound_state, state)

    def _show_sound_state(self, state: settings_core.SoundState) -> bool:
        if not hasattr(self, "sound_scale"):
            return False
        if state.error:
            self.sound_msg.set_label(self._tr("sound_fail", state.error))
            self.sound_msg.set_visible(True)
        else:
            self.sound_msg.set_visible(False)
        if not state.available:
            self._sound_guard = True
            self.sound_scale.set_sensitive(False)
            self.sound_mute.set_sensitive(False)
            self.sound_mute.set_active(False)
            self.sound_value.set_label("—")
            self.sound_icon.set_from_icon_name("audio-volume-muted-symbolic")
            self._sound_guard = False
            if not state.error:
                self.sound_msg.set_label(self._tr("sound_no_card"))
                self.sound_msg.set_visible(True)
            self.sound_backend_label.set_visible(False)
            return False
        self._sound_muted = state.muted
        self._sound_guard = True
        self.sound_scale.set_sensitive(True)
        self.sound_scale.set_value(state.volume)
        self.sound_mute.set_sensitive(True)
        self.sound_mute.set_active(state.muted)
        self._sound_guard = False
        self.sound_value.set_label(f"{state.volume}%")
        self._update_sound_icon(state.volume, state.muted)
        self.sound_backend_label.set_label(self._tr("sound_backend", state.backend))
        self.sound_backend_label.set_visible(True)
        return False

    def _update_sound_icon(self, volume: int, muted: bool) -> None:
        if muted or volume == 0:
            name = "audio-volume-muted-symbolic"
        elif volume < 34:
            name = "audio-volume-low-symbolic"
        elif volume < 67:
            name = "audio-volume-medium-symbolic"
        else:
            name = "audio-volume-high-symbolic"
        self.sound_icon.set_from_icon_name(name)

    def _on_sound_volume(self, scale: Gtk.Scale) -> None:
        if self._sound_guard:
            return
        percent = int(round(scale.get_value()))
        self.sound_value.set_label(f"{percent}%")
        self._update_sound_icon(percent, self._sound_muted)
        if self._sound_timer:
            GLib.source_remove(self._sound_timer)
        self._sound_timer = GLib.timeout_add(120, self._apply_sound_volume, percent)

    def _apply_sound_volume(self, percent: int) -> bool:
        self._sound_timer = 0
        self._run_bg(
            lambda: settings_core.sound_set_volume(percent),
            self._show_sound_result,
        )
        return False

    def _on_sound_mute(self, switch: Gtk.Switch, _pspec) -> None:
        if self._sound_guard:
            return
        muted = switch.get_active()
        self._sound_muted = muted
        volume = int(round(self.sound_scale.get_value()))
        self._update_sound_icon(volume, muted)
        self._run_bg(
            lambda: settings_core.sound_set_muted(muted),
            self._show_sound_result,
        )

    def _show_sound_result(self, result: tuple[bool, str]) -> bool:
        ok, error = result
        if not hasattr(self, "sound_msg"):
            return False
        if ok:
            self.sound_msg.set_visible(False)
        else:
            self.sound_msg.set_label(self._tr("sound_fail", error))
            self.sound_msg.set_visible(True)
        return False

    # ------------------------------------------------------------- brightness
    def _build_brightness_page(self) -> Gtk.Widget:
        page, card = self._page_shell("settings_brightness", "settings_bright_desc")
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        icon = Gtk.Image.new_from_icon_name("display-brightness-symbolic")
        icon.set_pixel_size(44)
        icon.add_css_class("settings-hero-icon")
        top.append(icon)
        top.append(self._section_label("bright_level"))
        card.append(top)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        self.bright_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.bright_scale.set_draw_value(False)
        self.bright_scale.set_digits(0)
        self.bright_scale.set_hexpand(True)
        self.bright_scale.set_sensitive(False)
        self.bright_scale.connect("value-changed", self._on_brightness)
        row.append(self.bright_scale)
        self.bright_value = Gtk.Label(label="—")
        self.bright_value.add_css_class("settings-value")
        self.bright_value.set_size_request(64, -1)
        row.append(self.bright_value)
        card.append(row)

        self.bright_msg = Gtk.Label(label="")
        self.bright_msg.add_css_class("settings-message")
        self.bright_msg.set_wrap(True)
        self.bright_msg.set_xalign(0.0)
        self.bright_msg.set_visible(False)
        card.append(self.bright_msg)
        return page

    def _load_brightness(self) -> None:
        if not hasattr(self, "bright_scale"):
            return
        available, percent = settings_core.brightness_state()
        self._bright_guard = True
        if available:
            self.bright_scale.set_sensitive(True)
            self.bright_scale.set_value(percent)
            self.bright_value.set_label(f"{percent}%")
            self.bright_msg.set_visible(False)
        else:
            self.bright_scale.set_sensitive(False)
            self.bright_value.set_label("—")
            self.bright_msg.set_label(self._tr("bright_no_device"))
            self.bright_msg.set_visible(True)
        self._bright_guard = False

    def _on_brightness(self, scale: Gtk.Scale) -> None:
        if self._bright_guard:
            return
        percent = int(round(scale.get_value()))
        self.bright_value.set_label(f"{percent}%")
        if self._bright_timer:
            GLib.source_remove(self._bright_timer)
        self._bright_timer = GLib.timeout_add(150, self._apply_brightness, percent)

    def _apply_brightness(self, percent: int) -> bool:
        self._bright_timer = 0
        self._run_bg(
            lambda: settings_core.set_brightness(percent),
            self._show_brightness_result,
        )
        return False

    def _show_brightness_result(self, result: tuple[bool, str]) -> bool:
        ok, error = result
        if not hasattr(self, "bright_msg"):
            return False
        if ok:
            self.bright_msg.set_visible(False)
        else:
            self.bright_msg.set_label(self._tr("bright_fail", error))
            self.bright_msg.set_visible(True)
        return False

    # ------------------------------------------------------------------ Wi-Fi
    def _build_wifi_page(self) -> Gtk.Widget:
        page, card = self._page_shell("settings_wifi", "settings_wifi_desc")
        card.add_css_class("settings-card-grow")

        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.wifi_status = Gtk.Label(label="")
        self.wifi_status.add_css_class("settings-status")
        self.wifi_status.set_hexpand(True)
        self.wifi_status.set_halign(Gtk.Align.START)
        self.wifi_status.set_ellipsize(Pango.EllipsizeMode.END)
        toolbar.append(self.wifi_status)
        self.wifi_refresh = Gtk.Button()
        self.wifi_refresh.add_css_class("settings-btn")
        refresh_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        refresh_icon = Gtk.Image.new_from_icon_name("view-refresh-symbolic")
        refresh_icon.set_pixel_size(16)
        refresh_box.append(refresh_icon)
        refresh_box.append(Gtk.Label(label=self._tr("wifi_refresh")))
        self.wifi_refresh.set_child(refresh_box)
        self.wifi_refresh.connect("clicked", lambda *_: self._start_wifi_scan())
        toolbar.append(self.wifi_refresh)
        card.append(toolbar)

        self.wifi_msg = Gtk.Label(label="")
        self.wifi_msg.add_css_class("settings-message")
        self.wifi_msg.set_wrap(True)
        self.wifi_msg.set_xalign(0.0)
        self.wifi_msg.set_halign(Gtk.Align.FILL)
        card.append(self.wifi_msg)

        self.wifi_list = Gtk.ListBox()
        self.wifi_list.add_css_class("settings-list")
        self.wifi_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.wifi_list.connect("row-activated", self._on_wifi_row)
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_vexpand(True)
        scroller.set_min_content_height(280)
        scroller.set_visible(False)
        scroller.set_child(self.wifi_list)
        self.wifi_scroller = scroller
        card.append(scroller)
        return page

    def _load_wifi_bg(self) -> None:
        self._start_wifi_scan(schedule_only=True)

    def _start_wifi_scan(self, schedule_only: bool = False) -> None:
        if not hasattr(self, "wifi_status"):
            return
        self.wifi_refresh.set_sensitive(False)
        self.wifi_status.set_label(self._tr("wifi_scanning"))
        self.wifi_msg.set_visible(False)
        if schedule_only:
            GLib.idle_add(self._idle, lambda: self._run_bg(settings_core.wifi_scan, self._show_wifi))
        else:
            self._run_bg(settings_core.wifi_scan, self._show_wifi)

    def _show_wifi(self, scan: settings_core.WifiScan) -> bool:
        if not hasattr(self, "wifi_list"):
            return False
        self.wifi_refresh.set_sensitive(True)
        while True:
            child = self.wifi_list.get_first_child()
            if child is None:
                break
            self.wifi_list.remove(child)
        self._wifi_row_data = {}
        self._wifi_device = scan.device

        message = ""
        if scan.status == "no-nmcli":
            message = self._tr("wifi_no_nmcli")
        elif scan.status == "no-adapter":
            message = self._tr("wifi_no_adapter")
        elif scan.status == "radio-off":
            message = self._tr("wifi_radio_off")
        elif scan.status == "error":
            message = self._tr("wifi_scan_fail", scan.error)
        elif not scan.networks:
            message = self._tr("wifi_no_networks")

        if message:
            self.wifi_msg.set_label(message)
            self.wifi_msg.set_visible(True)
            self.wifi_status.set_label("")
        else:
            self.wifi_msg.set_visible(False)
            self.wifi_status.set_label(scan.device)

        self.wifi_scroller.set_visible(bool(scan.networks))
        for network in scan.networks:
            self.wifi_list.append(self._make_wifi_row(network))
        return False

    def _make_wifi_row(self, network: settings_core.WifiNetwork) -> Gtk.ListBoxRow:
        row = Gtk.ListBoxRow()
        row.add_css_class("settings-row")
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)

        icon = Gtk.Image.new_from_icon_name(
            "network-wireless-signal-excellent-symbolic" if network.signal >= 67
            else "network-wireless-signal-good-symbolic" if network.signal >= 34
            else "network-wireless-signal-weak-symbolic"
        )
        icon.set_pixel_size(20)
        icon.add_css_class("settings-row-icon")
        box.append(icon)

        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        texts.set_hexpand(True)
        name = Gtk.Label(label=network.ssid)
        name.add_css_class("net-name")
        name.set_halign(Gtk.Align.START)
        name.set_ellipsize(Pango.EllipsizeMode.END)
        texts.append(name)
        meta_text = self._tr("wifi_signal", network.signal)
        if network.security:
            meta_text = f"{network.security} · {meta_text}"
        else:
            meta_text = f"{self._tr('wifi_open')} · {meta_text}"
        meta = Gtk.Label(label=meta_text)
        meta.add_css_class("net-meta")
        meta.set_halign(Gtk.Align.START)
        texts.append(meta)
        box.append(texts)

        if network.security:
            lock = Gtk.Image.new_from_icon_name("channel-secure-symbolic")
            lock.set_pixel_size(16)
            lock.add_css_class("settings-row-icon")
            box.append(lock)

        if network.in_use:
            connected = Gtk.Label(label=self._tr("wifi_connected"))
            connected.add_css_class("net-connected")
            box.append(connected)

        row.set_child(box)
        self._wifi_row_data[row] = network
        return row

    def _on_wifi_row(self, _listbox: Gtk.ListBox, row: Gtk.ListBoxRow) -> None:
        network = self._wifi_row_data.get(row)
        if network is None or network.in_use:
            return
        if network.security:
            self._ask_password(network)
        else:
            self._connect_wifi(network, None)

    def _ask_password(self, network: settings_core.WifiNetwork) -> None:
        dialog = Gtk.Window(
            transient_for=self,
            modal=True,
            title=self._tr("wifi_password_title", network.ssid),
        )
        dialog.add_css_class("settings-window")
        dialog.add_css_class("settings-dialog")
        dialog.set_default_size(440, -1)
        dialog.set_resizable(False)
        self._dialog = dialog

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.add_css_class("settings-dialog-body")
        heading = Gtk.Label(label=network.ssid)
        heading.add_css_class("settings-dialog-title")
        heading.set_halign(Gtk.Align.START)
        heading.set_ellipsize(Pango.EllipsizeMode.END)
        box.append(heading)

        entry = Gtk.PasswordEntry()
        entry.set_show_peek_icon(True)
        entry.set_property("placeholder-text", self._tr("wifi_password"))
        box.append(entry)

        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        buttons.set_halign(Gtk.Align.END)
        cancel = Gtk.Button(label=self._tr("wifi_cancel"))
        cancel.add_css_class("settings-btn")
        cancel.connect("clicked", lambda *_: dialog.close())
        buttons.append(cancel)
        connect = Gtk.Button(label=self._tr("wifi_connect"))
        connect.add_css_class("settings-btn")
        connect.add_css_class("primary")
        buttons.append(connect)
        box.append(buttons)
        dialog.set_child(box)

        def submit(*_args) -> None:
            password = entry.get_text()
            dialog.close()
            self._connect_wifi(network, password)

        connect.connect("clicked", submit)
        entry.connect("activate", submit)
        dialog.connect("close-request", self._on_dialog_close)
        dialog.present()
        entry.grab_focus()

    def _on_dialog_close(self, _dialog) -> bool:
        self._dialog = None
        return False

    def _connect_wifi(self, network: settings_core.WifiNetwork, password: str | None) -> None:
        self.wifi_refresh.set_sensitive(False)
        self.wifi_status.set_label(self._tr("wifi_connecting", network.ssid))
        self.wifi_msg.set_visible(False)

        def work():
            ok, text = settings_core.wifi_connect(network.ssid, password)
            return network.ssid, ok, text

        self._run_bg(work, self._show_wifi_result)

    def _show_wifi_result(self, result: tuple[str, bool, str]) -> bool:
        ssid, ok, text = result
        if not hasattr(self, "wifi_status"):
            return False
        if ok:
            self.wifi_status.set_label(self._tr("wifi_connect_ok", ssid))
            GLib.timeout_add(1500, self._idle, self._start_wifi_scan)
        else:
            self.wifi_refresh.set_sensitive(True)
            self.wifi_msg.set_label(self._tr("wifi_connect_fail", text))
            self.wifi_msg.set_visible(True)
            self.wifi_status.set_label("")
        return False

    # ------------------------------------------------------------------ panel
    def _build_panel_page(self) -> Gtk.Widget:
        page, card = self._page_shell("settings_panel", "settings_panel_desc")
        card.add_css_class("settings-card-grow")
        self._panel_rows = {}
        self._panel_checks = {}
        current = i18n.current_panel_position()

        listing = Gtk.ListBox()
        listing.add_css_class("settings-list")
        listing.set_selection_mode(Gtk.SelectionMode.NONE)
        listing.connect("row-activated", self._on_panel_row)
        options = (
            ("top", "panel_pos_top", "go-up-symbolic"),
            ("bottom", "panel_pos_bottom", "go-down-symbolic"),
            ("left", "panel_pos_left", "go-previous-symbolic"),
            ("right", "panel_pos_right", "go-next-symbolic"),
        )
        for position, label_key, icon_name in options:
            row = Gtk.ListBoxRow()
            row.add_css_class("settings-row")
            row.add_css_class("panel-pos-row")
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            icon = Gtk.Image.new_from_icon_name(icon_name)
            icon.set_pixel_size(20)
            icon.add_css_class("settings-row-icon")
            box.append(icon)
            label = Gtk.Label(label=self._tr(label_key))
            label.add_css_class("net-name")
            label.set_halign(Gtk.Align.START)
            label.set_hexpand(True)
            box.append(label)
            check = Gtk.Image.new_from_icon_name("object-select-symbolic")
            check.set_pixel_size(18)
            check.add_css_class("net-connected")
            check.set_visible(position == current)
            box.append(check)
            row.set_child(box)
            if position == current:
                row.add_css_class("active")
            self._panel_rows[row] = position
            self._panel_checks[position] = check
            listing.append(row)
        card.append(listing)

        self.panel_notice = Gtk.Label(label=self._panel_notice or "")
        self.panel_notice.add_css_class("settings-message")
        self.panel_notice.set_wrap(True)
        self.panel_notice.set_xalign(0.0)
        self.panel_notice.set_visible(bool(self._panel_notice))
        card.append(self.panel_notice)

        note = Gtk.Label(label=self._tr("panel_pos_note"))
        note.add_css_class("settings-muted")
        note.set_wrap(True)
        note.set_xalign(0.0)
        card.append(note)
        return page

    def _on_panel_row(self, _listbox: Gtk.ListBox, row: Gtk.ListBoxRow) -> None:
        position = self._panel_rows.get(row)
        if position is None or position == i18n.current_panel_position():
            return
        i18n.set_panel_position(position)
        for candidate, candidate_position in self._panel_rows.items():
            selected = candidate_position == position
            check = self._panel_checks.get(candidate_position)
            if check is not None:
                check.set_visible(selected)
            if selected:
                candidate.add_css_class("active")
            else:
                candidate.remove_css_class("active")
        name = self._tr(f"panel_pos_{position}")
        self._panel_notice = self._tr("panel_pos_saved", name)
        if hasattr(self, "panel_notice"):
            self.panel_notice.set_label(self._panel_notice)
            self.panel_notice.set_visible(True)

    # --------------------------------------------------------------- language
    def _build_language_page(self) -> Gtk.Widget:
        page, card = self._page_shell("settings_language", "settings_lang_desc")
        card.add_css_class("settings-card-grow")

        locale = settings_core.system_locale() or i18n.locale_for(self._lang)
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        shell_label = Gtk.Label(
            label=self._tr("lang_shell", i18n.language_name(i18n.current_lang()))
        )
        shell_label.add_css_class("settings-info")
        shell_label.set_halign(Gtk.Align.START)
        info.append(shell_label)
        locale_label = Gtk.Label(label=self._tr("lang_system_locale", locale))
        locale_label.add_css_class("settings-info")
        locale_label.set_halign(Gtk.Align.START)
        info.append(locale_label)
        card.append(info)

        listing = Gtk.ListBox()
        listing.add_css_class("settings-list")
        listing.set_selection_mode(Gtk.SelectionMode.NONE)
        listing.connect("row-activated", self._on_language_row)
        current = i18n.current_lang()
        for code, name, locale_code in i18n.LANGUAGES:
            row = Gtk.ListBoxRow()
            row.add_css_class("settings-row")
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            texts.set_hexpand(True)
            title = Gtk.Label(label=name)
            title.add_css_class("net-name")
            title.set_halign(Gtk.Align.START)
            texts.append(title)
            meta = Gtk.Label(label=locale_code)
            meta.add_css_class("net-meta")
            meta.set_halign(Gtk.Align.START)
            texts.append(meta)
            box.append(texts)
            if code == current:
                check = Gtk.Image.new_from_icon_name("object-select-symbolic")
                check.set_pixel_size(18)
                check.add_css_class("net-connected")
                box.append(check)
            row.set_child(box)
            self._lang_rows[row] = code
            listing.append(row)
        card.append(listing)

        if self._lang_notice is not None:
            ok, lang_name, detail = self._lang_notice
            notice_text = (
                self._tr("lang_saved", lang_name, detail)
                if ok
                else self._tr("lang_fail", detail)
            )
            notice = Gtk.Label(label=notice_text)
            notice.add_css_class("settings-message" if ok else "settings-error")
            notice.set_wrap(True)
            notice.set_xalign(0.0)
            card.append(notice)

        note = Gtk.Label(label=self._tr("lang_note"))
        note.add_css_class("settings-muted")
        note.set_wrap(True)
        note.set_xalign(0.0)
        card.append(note)
        return page

    def _on_language_row(self, _listbox: Gtk.ListBox, row: Gtk.ListBoxRow) -> None:
        code = self._lang_rows.get(row)
        if code is None or code == i18n.current_lang():
            return
        i18n.set_language(code)
        locale = i18n.locale_for(code)
        settings_core.write_user_locale(locale)
        ok, detail = settings_core.apply_locale(locale)
        self._lang = code
        self._lang_notice = (ok, i18n.language_name(code), locale if ok else detail)
        self._rebuild("language")

    def _rebuild(self, page: str) -> None:
        sound_timer = self._sound_timer
        bright_timer = self._bright_timer
        self._sound_timer = 0
        self._bright_timer = 0
        if sound_timer:
            GLib.source_remove(sound_timer)
        if bright_timer:
            GLib.source_remove(bright_timer)
        self.page = page
        self.set_child(None)
        self._build()
        GLib.idle_add(self._idle, self._load_sound_bg)
        self._load_brightness()
        if page == "wifi":
            GLib.idle_add(self._idle, self._load_wifi_bg)


class AuraSettings(Gtk.Application):
    def __init__(self, page: str = "sound") -> None:
        super().__init__(
            application_id="org.auraos.AuraSettings",
            flags=Gio.ApplicationFlags.NON_UNIQUE,
        )
        self.initial_page = page if page in PAGES else "sound"
        self.window: SettingsWindow | None = None

    def do_activate(self) -> None:
        settings = Gtk.Settings.get_default()
        if settings is not None:
            settings.set_property("gtk-application-prefer-dark-theme", True)
        configure_icon_theme()
        load_css()
        self.window = SettingsWindow(self, self.initial_page)
        self.window.present()


def parse_page(argv: list[str]) -> str:
    """Read --page <name> or --page=<name> from the command line."""
    page = "sound"
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg == "--page" and index + 1 < len(argv):
            page = argv[index + 1]
            index += 2
            continue
        if arg.startswith("--page="):
            page = arg.split("=", 1)[1]
        index += 1
    return page if page in PAGES else "sound"


def main() -> int:
    app = AuraSettings(parse_page(sys.argv[1:]))
    return app.run([sys.argv[0] if sys.argv else "aura-settings"])


if __name__ == "__main__":
    raise SystemExit(main())
