"""Aura Welcome: the first-run wizard of Aura OS.

It asks for the system language, the user name and the password, then calls
/usr/bin/aura-welcome-apply (through sudo) to create the account, set the
password and locale, and write /var/lib/aura/welcome-done. After that the
desktop session restarts as the new user and the panel starts normally.
"""

from __future__ import annotations

import os
import pwd
import re
import subprocess
import sys
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

from . import i18n  # noqa: E402
from .common import configure_icon_theme, draw_logo, load_css, monitor_size, spawn  # noqa: E402

STEPS = ("language", "user", "password", "done")
MIN_PASSWORD_LENGTH = 4
USER_NAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
WALLPAPER = Path("/usr/share/aura/wallpaper.png")
APPLY_HELPER = "/usr/bin/aura-welcome-apply"


def current_user_name() -> str:
    try:
        return pwd.getpwuid(os.getuid()).pw_name
    except (KeyError, OSError):
        return os.environ.get("USER", "")


def user_name_problem(name: str) -> str | None:
    """Return an error key for a user name, or None when it is usable."""
    if not USER_NAME_RE.match(name):
        return "welcome_err_name"
    if name == current_user_name():
        return None
    try:
        pwd.getpwnam(name)
    except KeyError:
        return None
    except OSError:
        return None
    return "welcome_err_name_taken"


class WelcomeWindow(Gtk.ApplicationWindow):
    def __init__(self, application: Gtk.Application) -> None:
        super().__init__(application=application)
        self.set_title("Aura OS")
        self.set_decorated(False)
        self.add_css_class("welcome-window")
        self._lang = i18n.current_lang()
        self.step = "language"
        self.username = ""
        self.password = ""
        self.password2 = ""
        self.error = ""
        self.applying = False
        self.done_username = ""

        self._lang_rows: dict[Gtk.ListBoxRow, str] = {}
        self._entry: Gtk.Entry | None = None
        self._focus_widget: Gtk.Widget | None = None
        self._build()
        self._present_size()

    # ---------------------------------------------------------------- helpers
    def _t(self, key: str, *args) -> str:
        return i18n.t(key, self._lang, *args)

    def _present_size(self) -> None:
        width, height = monitor_size()
        self.set_default_size(width, height)

    def _build(self) -> None:
        self.set_title("Aura OS")
        root = Gtk.Overlay()
        self.set_child(root)

        if WALLPAPER.exists():
            picture = Gtk.Picture.new_for_filename(str(WALLPAPER))
            picture.set_content_fit(Gtk.ContentFit.COVER)
            picture.set_hexpand(True)
            picture.set_vexpand(True)
            root.set_child(picture)
        else:
            backdrop = Gtk.Box()
            backdrop.add_css_class("welcome-backdrop")
            backdrop.set_hexpand(True)
            backdrop.set_vexpand(True)
            root.set_child(backdrop)

        scrim = Gtk.Box()
        scrim.add_css_class("welcome-scrim")
        scrim.set_hexpand(True)
        scrim.set_vexpand(True)
        root.add_overlay(scrim)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        card.add_css_class("welcome-card")
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.CENTER)
        card.set_size_request(720, -1)
        root.add_overlay(card)
        self._card = card

        self._lang_rows = {}
        self._entry = None
        self._focus_widget = None

        card.append(self._build_header())
        card.append(self._build_heading())
        card.append(self._build_body())
        card.append(self._build_footer())

        if self._focus_widget is not None:
            GLib.idle_add(self._grab_focus, self._focus_widget)

    def _grab_focus(self, widget: Gtk.Widget) -> bool:
        if widget.get_realized() or widget.get_mapped():
            widget.grab_focus()
        else:
            GLib.timeout_add(60, self._grab_focus_later, widget)
        return False

    def _grab_focus_later(self, widget: Gtk.Widget) -> bool:
        try:
            if widget.get_mapped():
                widget.grab_focus()
                return False
        except Exception:
            return False
        return True

    def _build_header(self) -> Gtk.Widget:
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        header.add_css_class("welcome-header")
        logo = Gtk.DrawingArea()
        logo.set_content_width(24)
        logo.set_content_height(24)
        logo.set_valign(Gtk.Align.CENTER)
        logo.set_draw_func(draw_logo)
        header.append(logo)
        brand = Gtk.Label(label="Aura OS")
        brand.add_css_class("welcome-brand")
        header.append(brand)
        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        header.append(spacer)
        if self.step == "done":
            counter_text = self._t("welcome_done_step")
        else:
            number = STEPS.index(self.step) + 1
            counter_text = self._t("welcome_step", number, 3)
        counter = Gtk.Label(label=counter_text)
        counter.add_css_class("welcome-step")
        header.append(counter)
        return header

    def _build_heading(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_hexpand(True)
        if self.step == "language":
            title_key, desc_key = "welcome_lang_title", "welcome_lang_desc"
        elif self.step == "user":
            title_key, desc_key = "welcome_user_title", "welcome_user_desc"
        elif self.step == "password":
            title_key, desc_key = "welcome_password_title", "welcome_password_desc"
        else:
            title_key, desc_key = "welcome_done_title", "welcome_done_desc"
            desc_key = ""

        if self.step == "done":
            title_text = self._t("welcome_done_title", self.done_username)
        else:
            title_text = self._t(title_key)
        title = Gtk.Label(label=title_text)
        title.add_css_class("welcome-title")
        title.set_halign(Gtk.Align.FILL)
        title.set_hexpand(True)
        title.set_xalign(0.0)
        title.set_wrap(True)
        box.append(title)

        if desc_key:
            desc_text = self._t(desc_key)
        else:
            desc_text = self._t(
                "welcome_done_desc",
                self.done_username,
                i18n.language_name(self._lang),
            )
        desc = Gtk.Label(label=desc_text)
        desc.add_css_class("welcome-desc")
        desc.set_halign(Gtk.Align.FILL)
        desc.set_hexpand(True)
        desc.set_xalign(0.0)
        desc.set_wrap(True)
        box.append(desc)
        return box

    def _build_body(self) -> Gtk.Widget:
        if self.step == "language":
            return self._build_language_body()
        if self.step == "user":
            return self._build_user_body()
        if self.step == "password":
            return self._build_password_body()
        return self._build_done_body()

    def _build_language_body(self) -> Gtk.Widget:
        listing = Gtk.ListBox()
        listing.add_css_class("welcome-list")
        listing.set_selection_mode(Gtk.SelectionMode.NONE)
        listing.connect("row-activated", self._on_language_row)
        for code, native_name, locale_code in i18n.LANGUAGES:
            row = Gtk.ListBoxRow()
            row.add_css_class("welcome-lang-row")
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            box.set_valign(Gtk.Align.CENTER)
            if code == self._lang:
                row.add_css_class("active")
            name = Gtk.Label(label=native_name)
            name.add_css_class("welcome-lang-name")
            name.set_halign(Gtk.Align.START)
            name.set_hexpand(True)
            box.append(name)
            meta = Gtk.Label(label=locale_code)
            meta.add_css_class("welcome-lang-code")
            box.append(meta)
            if code == self._lang:
                check = Gtk.Image.new_from_icon_name("object-select-symbolic")
                check.set_pixel_size(18)
                check.add_css_class("welcome-check")
                box.append(check)
            row.set_child(box)
            self._lang_rows[row] = code
            listing.append(row)
        self._focus_widget = listing
        return listing

    def _build_user_body(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        label = Gtk.Label(label=self._t("welcome_user_label"))
        label.add_css_class("welcome-field-label")
        label.set_halign(Gtk.Align.START)
        box.append(label)

        entry = Gtk.Entry()
        entry.add_css_class("welcome-entry")
        entry.set_placeholder_text(self._t("welcome_user_placeholder"))
        entry.set_max_length(32)
        entry.set_text(self.username)
        entry.connect("changed", self._on_user_changed)
        entry.connect("activate", lambda *_: self._on_next())
        box.append(entry)
        self._entry = entry
        self._focus_widget = entry

        hint = Gtk.Label(label=self._t("welcome_user_hint"))
        hint.add_css_class("welcome-hint")
        hint.set_halign(Gtk.Align.START)
        hint.set_xalign(0.0)
        hint.set_wrap(True)
        box.append(hint)

        self._preview = Gtk.Label(label="")
        self._preview.add_css_class("welcome-preview")
        self._preview.set_halign(Gtk.Align.START)
        self._preview.set_xalign(0.0)
        box.append(self._preview)
        self._update_preview()

        if self.error:
            box.append(self._make_error(self.error))
        return box

    def _build_password_body(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        label = Gtk.Label(label=self._t("welcome_password_label"))
        label.add_css_class("welcome-field-label")
        label.set_halign(Gtk.Align.START)
        box.append(label)
        password = Gtk.PasswordEntry()
        password.add_css_class("welcome-entry")
        password.set_show_peek_icon(True)
        password.set_text(self.password)
        password.connect("changed", self._on_password_changed)
        password.connect("activate", lambda *_: self._on_next())
        box.append(password)
        self._entry = password
        self._focus_widget = password

        repeat_label = Gtk.Label(label=self._t("welcome_password_repeat"))
        repeat_label.add_css_class("welcome-field-label")
        repeat_label.set_halign(Gtk.Align.START)
        box.append(repeat_label)
        repeat = Gtk.PasswordEntry()
        repeat.add_css_class("welcome-entry")
        repeat.set_show_peek_icon(True)
        repeat.set_text(self.password2)
        repeat.connect("changed", self._on_password2_changed)
        repeat.connect("activate", lambda *_: self._on_next())
        box.append(repeat)

        hint = Gtk.Label(label=self._t("welcome_password_hint"))
        hint.add_css_class("welcome-hint")
        hint.set_halign(Gtk.Align.START)
        hint.set_xalign(0.0)
        hint.set_wrap(True)
        box.append(hint)

        if self.error:
            box.append(self._make_error(self.error))
        return box

    def _build_done_body(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        icon = Gtk.Image.new_from_icon_name("object-select-symbolic")
        icon.set_pixel_size(56)
        icon.add_css_class("welcome-done-icon")
        icon.set_halign(Gtk.Align.START)
        box.append(icon)
        note = Gtk.Label(label=self._t("welcome_done_note"))
        note.add_css_class("welcome-hint")
        note.set_halign(Gtk.Align.START)
        note.set_xalign(0.0)
        note.set_wrap(True)
        box.append(note)
        return box

    def _make_error(self, text: str) -> Gtk.Label:
        error = Gtk.Label(label=text)
        error.add_css_class("welcome-error")
        error.set_halign(Gtk.Align.START)
        error.set_xalign(0.0)
        error.set_wrap(True)
        return error

    def _build_footer(self) -> Gtk.Widget:
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        footer.add_css_class("welcome-footer")
        if self.step in ("user", "password"):
            back = Gtk.Button(label=self._t("welcome_back"))
            back.add_css_class("welcome-btn")
            back.connect("clicked", lambda *_: self._on_back())
            footer.append(back)
        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        footer.append(spacer)

        if self.step in ("language", "user", "password"):
            if self.step == "password":
                label = self._t("welcome_finish")
            else:
                label = self._t("welcome_next")
            primary = Gtk.Button(label=label)
            primary.add_css_class("welcome-btn")
            primary.add_css_class("primary")
            primary.set_sensitive(not self.applying)
            primary.connect("clicked", lambda *_: self._on_next())
            footer.append(primary)
            self._primary = primary
        elif self.step == "done":
            enter = Gtk.Button(label=self._t("welcome_enter"))
            enter.add_css_class("welcome-btn")
            enter.add_css_class("primary")
            enter.connect("clicked", lambda *_: self._on_enter())
            footer.append(enter)
            self._primary = enter

        if self.applying:
            status = Gtk.Label(label=self._t("welcome_applying"))
            status.add_css_class("welcome-status")
            footer.append(status)
        return footer

    # -------------------------------------------------------------- callbacks
    def _on_language_row(self, _listing, row: Gtk.ListBoxRow) -> None:
        code = self._lang_rows.get(row)
        if code is None or code == self._lang:
            return
        self._lang = code
        i18n.set_language(code)
        self.error = ""
        self._build()

    def _update_preview(self) -> None:
        name = self.username
        if USER_NAME_RE.match(name):
            self._preview.set_label(self._t("welcome_home_preview", name))
        else:
            self._preview.set_label(self._t("welcome_home_preview", "…"))

    def _on_user_changed(self, entry: Gtk.Entry) -> None:
        self.username = entry.get_text()
        self._update_preview()

    def _on_password_changed(self, entry: Gtk.Widget) -> None:
        self.password = entry.get_text()

    def _on_password2_changed(self, entry: Gtk.Widget) -> None:
        self.password2 = entry.get_text()

    def _on_back(self) -> None:
        if self.applying:
            return
        index = STEPS.index(self.step)
        if index > 0:
            self.step = STEPS[index - 1]
            self.error = ""
            self._build()

    def _on_next(self) -> None:
        if self.applying:
            return
        if self.step == "language":
            self.step = "user"
            self.error = ""
            self._build()
        elif self.step == "user":
            name = self.username.strip()
            self.username = name
            problem = user_name_problem(name)
            if problem is not None:
                self.error = self._t(problem)
                self._build()
                return
            self.step = "password"
            self.error = ""
            self._build()
        elif self.step == "password":
            if len(self.password) < MIN_PASSWORD_LENGTH:
                self.error = self._t("welcome_err_password_short")
                self._build()
                return
            if self.password != self.password2:
                self.error = self._t("welcome_err_password_mismatch")
                self._build()
                return
            self.error = ""
            self._start_apply()

    # ------------------------------------------------------------------ apply
    def _start_apply(self) -> None:
        self.applying = True
        self._build()
        username = self.username
        lang = self._lang
        password = self.password

        def worker() -> None:
            payload = f"{username}\n{lang}\n{password}\n"
            try:
                proc = subprocess.run(
                    ["sudo", "-n", APPLY_HELPER],
                    input=payload,
                    text=True,
                    capture_output=True,
                    timeout=120,
                )
                rc, out, err = proc.returncode, proc.stdout, proc.stderr
            except Exception as exc:  # noqa: BLE001 - show the reason to the user
                rc, out, err = 1, "", str(exc)
            GLib.idle_add(self._on_apply_done, username, rc, out, err)

        threading.Thread(target=worker, daemon=True).start()

    def _on_apply_done(self, username: str, rc: int, out: str, err: str) -> bool:
        self.applying = False
        if rc == 0:
            self.done_username = username
            self.step = "done"
            self.error = ""
            self.password = ""
            self.password2 = ""
            self._build()
            return False
        code = ""
        detail = ""
        for line in (err or "").splitlines():
            line = line.strip()
            if line.startswith("ERR:"):
                code = line.split(":", 1)[1].strip()
            elif line and not line.startswith("sudo:"):
                detail = line
        mapping = {
            "invalid-user": "welcome_err_name",
            "user-exists": "welcome_err_name_taken",
            "weak-password": "welcome_err_password_short",
            "setup-done": "welcome_err_setup_done",
        }
        if code in mapping:
            self.error = self._t(mapping[code])
        else:
            self.error = self._t(
                "welcome_apply_fail",
                detail or self._t("welcome_err_unknown"),
            )
        self._build()
        return False

    # -------------------------------------------------------------- finish
    def _on_enter(self) -> None:
        # Leave the compositor: the getty autologin then starts a fresh Aura
        # session as the new user, and autostart launches the panel.
        spawn(["labwc", "--exit"])
        fallback = (
            "import os, signal, time\n"
            "time.sleep(1.5)\n"
            "uid = os.getuid()\n"
            "for pid in os.listdir('/proc'):\n"
            "    if not pid.isdigit():\n"
            "        continue\n"
            "    try:\n"
            "        if os.stat('/proc/' + pid).st_uid != uid:\n"
            "            continue\n"
            "        with open('/proc/' + pid + '/comm', encoding='utf-8') as f:\n"
            "            name = f.read().strip()\n"
            "        if name == 'labwc':\n"
            "            os.kill(int(pid), signal.SIGTERM)\n"
            "    except OSError:\n"
            "        pass\n"
        )
        try:
            subprocess.Popen(
                [sys.executable, "-c", fallback],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                close_fds=True,
            )
        except OSError:
            pass
        self.close()


class AuraWelcome(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(
            application_id="org.auraos.AuraWelcome",
            flags=Gio.ApplicationFlags.NON_UNIQUE,
        )
        self.window: WelcomeWindow | None = None

    def do_activate(self) -> None:
        settings = Gtk.Settings.get_default()
        if settings is not None:
            settings.set_property("gtk-application-prefer-dark-theme", True)
        configure_icon_theme()
        load_css()
        self.window = WelcomeWindow(self)
        self.window.present()
        GLib.idle_add(self._fullscreen)

    def _fullscreen(self) -> bool:
        if self.window is not None:
            self.window.fullscreen()
        return False


def main() -> int:
    app = AuraWelcome()
    return app.run([sys.argv[0] if sys.argv else "aura-welcome"])


if __name__ == "__main__":
    raise SystemExit(main())
