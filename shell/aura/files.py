"""Aura Files: a small GTK4 file manager in the Aura style.

It replaces PCManFM in Aura OS. It shows folders and files, goes into folders
and back, opens text files in Mousepad and images in a built-in viewer, and
does the basic file operations: copy, move, delete, new folder.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from . import files_core, i18n  # noqa: E402
from .apps import _app_env  # noqa: E402
from .common import configure_icon_theme, draw_logo, load_css, spawn  # noqa: E402


def _icon_image(name: str, size: int = 22) -> Gtk.Image:
    display = Gdk.Display.get_default()
    theme = Gtk.IconTheme.get_for_display(display) if display is not None else None
    if theme is None or not name or not theme.has_icon(name):
        name = "text-x-generic-symbolic"
    if theme is not None and not theme.has_icon(name):
        name = "application-x-executable"
    image = Gtk.Image.new_from_icon_name(name)
    image.set_pixel_size(size)
    return image


def _kind_icon(entry: files_core.Entry) -> str:
    if entry.is_dir:
        return "folder-symbolic"
    if entry.kind == "image":
        return "image-x-generic-symbolic"
    if entry.kind == "text":
        return "text-x-generic-symbolic"
    return "text-x-generic-symbolic"


class ImageViewerWindow(Gtk.Window):
    """A small built-in viewer for images opened from Aura Files."""

    def __init__(self, owner: Gtk.Window, path: Path, lang: str) -> None:
        super().__init__(transient_for=owner, modal=False)
        self._lang = lang
        self.set_title(i18n.t("files_image_viewer_title", lang, path.name))
        self.add_css_class("files-window")
        self.add_css_class("files-viewer")
        self.set_default_size(860, 620)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.set_child(root)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        header.add_css_class("files-header")
        image_icon = _icon_image("image-x-generic-symbolic", 20)
        header.append(image_icon)
        title = Gtk.Label(label=path.name)
        title.add_css_class("files-title")
        title.set_ellipsize(Pango.EllipsizeMode.END)
        title.set_hexpand(True)
        title.set_xalign(0.0)
        header.append(title)
        close = Gtk.Button(label=i18n.t("files_close", lang))
        close.add_css_class("files-btn")
        close.connect("clicked", lambda *_: self.close())
        header.append(close)
        root.append(header)

        if path.is_file():
            picture = Gtk.Picture.new_for_filename(str(path))
            picture.set_content_fit(Gtk.ContentFit.CONTAIN)
            picture.set_can_shrink(True)
            picture.set_hexpand(True)
            picture.set_vexpand(True)
            picture.add_css_class("files-viewer-picture")
            root.append(picture)
        else:
            missing = Gtk.Label(label=i18n.t("files_open_fail", lang, path.name))
            missing.add_css_class("files-status")
            missing.set_vexpand(True)
            root.append(missing)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)

    def _on_key(self, _controller, keyval, _keycode, _state) -> bool:
        if keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False


class FilesWindow(Gtk.ApplicationWindow):
    def __init__(self, application: Gtk.Application, start: str | None = None) -> None:
        super().__init__(application=application)
        self._lang = i18n.current_lang()
        self._history: list[Path] = []
        self._history_index = -1
        self._current = Path.home()
        self._entries: list[files_core.Entry] = []
        self._rows: dict[Gtk.ListBoxRow, files_core.Entry] = {}
        self._clipboard: tuple[str, list[Path]] | None = None
        self._dialog: Gtk.Window | None = None
        self._build()

        controller = Gtk.EventControllerKey()
        controller.connect("key-pressed", self._on_key)
        self.add_controller(controller)

        target = Path(start).expanduser() if start else Path.home()
        if not target.is_dir():
            target = Path.home()
        self.navigate(target, add_history=True)
        self.connect("notify::is-active", self._on_active)

    # ---------------------------------------------------------------- helpers
    def _tr(self, key: str, *args) -> str:
        return i18n.t(key, self._lang, *args)

    def _error_text(self, exc: files_core.FileOpError) -> str:
        key = {
            "exists": "files_err_exists",
            "name": "files_err_name",
            "same": "files_err_same",
            "inside": "files_err_inside",
            "missing": "files_err_missing",
            "os": "files_err_os",
        }.get(exc.code, "files_err_os")
        return self._tr(key, exc.detail)

    def _on_active(self, *_args) -> None:
        if self.get_property("is-active") and self._dialog is None:
            self._refresh()

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        self.set_title(self._tr("files_title"))
        self.add_css_class("files-window")
        self.set_default_size(940, 620)
        self.set_size_request(700, 460)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.set_child(root)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        header.add_css_class("files-header")
        logo = Gtk.DrawingArea()
        logo.set_content_width(22)
        logo.set_content_height(22)
        logo.set_valign(Gtk.Align.CENTER)
        logo.set_draw_func(draw_logo)
        header.append(logo)
        heading = Gtk.Label(label=self._tr("files_title"))
        heading.add_css_class("files-title")
        header.append(heading)
        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        header.append(spacer)
        version = i18n.t("files_subtitle", self._lang)
        subtitle = Gtk.Label(label=version)
        subtitle.add_css_class("files-subtitle")
        header.append(subtitle)
        root.append(header)

        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        toolbar.add_css_class("files-toolbar")
        self.back_button = self._icon_button("go-previous-symbolic", "files_back", self._on_back)
        toolbar.append(self.back_button)
        self.up_button = self._icon_button("go-up-symbolic", "files_up", self._on_up)
        toolbar.append(self.up_button)
        self.home_button = self._icon_button("go-home-symbolic", "files_home", self._on_home)
        toolbar.append(self.home_button)

        self.path_entry = Gtk.Entry()
        self.path_entry.add_css_class("files-location")
        self.path_entry.set_hexpand(True)
        self.path_entry.set_placeholder_text(self._tr("files_path_placeholder"))
        self.path_entry.connect("activate", self._on_location_enter)
        toolbar.append(self.path_entry)
        root.append(toolbar)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        actions.add_css_class("files-actions")
        self.new_button = self._text_button("files_new_folder", self._on_new_folder, "files-btn")
        actions.append(self.new_button)
        self.copy_button = self._text_button("files_copy", self._on_copy, "files-btn")
        actions.append(self.copy_button)
        self.move_button = self._text_button("files_move", self._on_move, "files-btn")
        actions.append(self.move_button)
        self.paste_button = self._text_button("files_paste", self._on_paste, "files-btn")
        actions.append(self.paste_button)
        self.delete_button = self._text_button("files_delete", self._on_delete, "files-btn")
        self.delete_button.add_css_class("danger")
        actions.append(self.delete_button)

        self.count_label = Gtk.Label(label="")
        self.count_label.add_css_class("files-muted")
        self.count_label.set_hexpand(True)
        self.count_label.set_halign(Gtk.Align.END)
        actions.append(self.count_label)
        root.append(actions)

        self.listbox = Gtk.ListBox()
        self.listbox.add_css_class("files-list")
        self.listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.listbox.set_activate_on_single_click(False)
        self.listbox.connect("row-activated", self._on_row_activated)
        self.listbox.connect("selected-rows-changed", lambda *_: self._update_actions())

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_vexpand(True)
        scroller.set_child(self.listbox)

        self.empty_label = Gtk.Label(label=self._tr("files_empty"))
        self.empty_label.add_css_class("files-empty")
        self.empty_label.set_halign(Gtk.Align.CENTER)
        self.empty_label.set_valign(Gtk.Align.CENTER)
        self.empty_label.set_can_target(False)
        self.empty_label.set_visible(False)

        overlay = Gtk.Overlay()
        overlay.set_vexpand(True)
        overlay.set_child(scroller)
        overlay.add_overlay(self.empty_label)
        root.append(overlay)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        footer.add_css_class("files-footer")
        self.status_label = Gtk.Label(label="")
        self.status_label.add_css_class("files-status")
        self.status_label.set_xalign(0.0)
        self.status_label.set_hexpand(True)
        self.status_label.set_ellipsize(Pango.EllipsizeMode.END)
        footer.append(self.status_label)
        hint = Gtk.Label(label=self._tr("files_hint"))
        hint.add_css_class("files-muted")
        footer.append(hint)
        root.append(footer)

    def _icon_button(self, icon_name: str, tooltip_key: str, callback) -> Gtk.Button:
        button = Gtk.Button()
        button.add_css_class("files-icon-btn")
        button.set_tooltip_text(self._tr(tooltip_key))
        button.set_child(_icon_image(icon_name, 18))
        button.connect("clicked", lambda *_: callback())
        return button

    def _text_button(self, label_key: str, callback, css_class: str) -> Gtk.Button:
        button = Gtk.Button(label=self._tr(label_key))
        button.add_css_class(css_class)
        button.connect("clicked", lambda *_: callback())
        return button

    # ------------------------------------------------------------- navigation
    def navigate(
        self,
        path: Path,
        *,
        add_history: bool = True,
        select: str | None = None,
        keep_status: bool = False,
    ) -> bool:
        try:
            target = Path(path).expanduser().resolve()
        except OSError:
            target = Path(path).expanduser()
        if not target.is_dir():
            self._set_status(self._tr("files_no_dir", str(path)), error=True)
            return False
        try:
            entries = files_core.list_dir(target)
        except OSError as exc:
            self._set_status(self._tr("files_err_os", str(exc)), error=True)
            return False

        if add_history:
            if 0 <= self._history_index < len(self._history) and self._history[self._history_index] == target:
                pass
            else:
                if self._history_index < len(self._history) - 1:
                    self._history = self._history[: self._history_index + 1]
                self._history.append(target)
                self._history_index = len(self._history) - 1

        self._current = target
        self._entries = entries
        self._fill_list(select)
        self.path_entry.set_text(str(target))
        self.set_title(f"{target.name} — {self._tr('files_title')}")
        if not keep_status:
            self._set_status("")
        self._update_actions()
        return True

    def _refresh(self, select: str | None = None) -> None:
        self.navigate(self._current, add_history=False, select=select, keep_status=True)

    def _go_to_history_index(self, index: int) -> None:
        if 0 <= index < len(self._history):
            self._history_index = index
            self.navigate(self._history[index], add_history=False)

    def _on_back(self) -> None:
        if self._history_index > 0:
            self._go_to_history_index(self._history_index - 1)

    def _on_up(self) -> None:
        parent = self._current.parent
        if parent != self._current:
            self.navigate(parent)

    def _on_home(self) -> None:
        self.navigate(Path.home())

    def _on_location_enter(self, entry: Gtk.Entry) -> None:
        text = entry.get_text().strip()
        if not text:
            return
        self.navigate(Path(text).expanduser())

    # ------------------------------------------------------------------- list
    def _fill_list(self, select: str | None = None) -> None:
        while True:
            child = self.listbox.get_first_child()
            if child is None:
                break
            self.listbox.remove(child)
        self._rows = {}
        selected_row: Gtk.ListBoxRow | None = None
        for item in self._entries:
            row = Gtk.ListBoxRow()
            row.add_css_class("files-row")
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            icon = _icon_image(_kind_icon(item), 22)
            icon.add_css_class("files-row-icon")
            box.append(icon)
            name = Gtk.Label(label=item.name)
            name.add_css_class("files-row-name")
            name.set_xalign(0.0)
            name.set_hexpand(True)
            name.set_ellipsize(Pango.EllipsizeMode.END)
            box.append(name)
            meta = Gtk.Label(label=self._meta_text(item))
            meta.add_css_class("files-row-meta")
            meta.set_halign(Gtk.Align.END)
            meta.set_ellipsize(Pango.EllipsizeMode.END)
            box.append(meta)
            row.set_child(box)
            self.listbox.append(row)
            self._rows[row] = item
            if select is not None and item.name == select:
                selected_row = row
        self.empty_label.set_visible(not self._entries)
        self.count_label.set_label(self._tr("files_items", len(self._entries)))
        if selected_row is not None:
            self.listbox.select_row(selected_row)

    def _meta_text(self, item: files_core.Entry) -> str:
        if item.is_dir:
            return self._tr("files_kind_dir")
        kind_key = {
            "image": "files_kind_image",
            "text": "files_kind_text",
        }.get(item.kind, "files_kind_file")
        return f"{self._tr(kind_key)} · {files_core.format_size(item.size)}"

    def _selected_entry(self) -> files_core.Entry | None:
        row = self.listbox.get_selected_row()
        if row is None:
            return None
        return self._rows.get(row)

    def _update_actions(self) -> None:
        has_selection = self._selected_entry() is not None
        self.copy_button.set_sensitive(has_selection)
        self.move_button.set_sensitive(has_selection)
        self.delete_button.set_sensitive(has_selection)
        self.paste_button.set_sensitive(self._clipboard is not None)
        self.back_button.set_sensitive(self._history_index > 0)
        parent = self._current.parent
        self.up_button.set_sensitive(parent != self._current)

    def _set_status(self, text: str, *, error: bool = False) -> None:
        self.status_label.set_label(text)
        self.status_label.set_tooltip_text(text)
        if error:
            self.status_label.add_css_class("files-error")
        else:
            self.status_label.remove_css_class("files-error")

    # ------------------------------------------------------------------- open
    def _on_row_activated(self, _listbox: Gtk.ListBox, row: Gtk.ListBoxRow) -> None:
        item = self._rows.get(row)
        if item is not None:
            self._open_entry(item)

    def _open_entry(self, item: files_core.Entry) -> None:
        if item.is_dir:
            self.navigate(item.path)
            return
        if item.kind == "image":
            ImageViewerWindow(self, item.path, self._lang).present()
            return
        if item.kind == "text":
            mousepad = shutil.which("mousepad")
            if mousepad is None:
                self._set_status(self._tr("files_open_fail", item.name), error=True)
                return
            if not spawn([mousepad, str(item.path)], env=_app_env()):
                self._set_status(self._tr("files_open_fail", item.name), error=True)
            return
        opener = shutil.which("xdg-open")
        if opener is None or not spawn([opener, str(item.path)], env=_app_env()):
            self._set_status(self._tr("files_open_fail", item.name), error=True)

    # -------------------------------------------------------------- operations
    def _on_copy(self) -> None:
        item = self._selected_entry()
        if item is None:
            self._set_status(self._tr("files_err_select"), error=True)
            return
        self._clipboard = ("copy", [item.path])
        self._set_status(self._tr("files_copy_ready", item.name))
        self._update_actions()

    def _on_move(self) -> None:
        item = self._selected_entry()
        if item is None:
            self._set_status(self._tr("files_err_select"), error=True)
            return
        self._clipboard = ("move", [item.path])
        self._set_status(self._tr("files_move_ready", item.name))
        self._update_actions()

    def _on_paste(self) -> None:
        if self._clipboard is None:
            self._set_status(self._tr("files_err_clipboard"), error=True)
            return
        mode, paths = self._clipboard
        done: list[str] = []
        errors: list[str] = []
        for source in paths:
            try:
                if mode == "copy":
                    target = files_core.copy_path(source, self._current)
                else:
                    target = files_core.move_path(source, self._current)
                done.append(target.name)
            except files_core.FileOpError as exc:
                errors.append(self._error_text(exc))
        if done:
            self._clipboard = None
            self._refresh()
            key = "files_copied" if mode == "copy" else "files_moved"
            text = self._tr(key, ", ".join(done))
            if errors:
                text = f"{text} · {'; '.join(errors)}"
            self._set_status(text, error=bool(errors))
        else:
            self._set_status("; ".join(errors) or self._tr("files_err_clipboard"), error=True)
        self._update_actions()

    def _on_delete(self) -> None:
        item = self._selected_entry()
        if item is None:
            self._set_status(self._tr("files_err_select"), error=True)
            return
        dialog = Gtk.Window(transient_for=self, modal=True, title=self._tr("files_delete"))
        dialog.add_css_class("files-window")
        dialog.add_css_class("files-dialog")
        dialog.set_default_size(460, -1)
        dialog.set_resizable(False)
        self._dialog = dialog

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        body.add_css_class("files-dialog-body")
        title = Gtk.Label(label=self._tr("files_delete_title", item.name))
        title.add_css_class("files-dialog-title")
        title.set_halign(Gtk.Align.START)
        title.set_wrap(True)
        title.set_xalign(0.0)
        body.append(title)
        detail_key = "files_delete_body_dir" if item.is_dir else "files_delete_body_file"
        detail = Gtk.Label(label=self._tr(detail_key))
        detail.add_css_class("files-status")
        detail.set_halign(Gtk.Align.START)
        detail.set_wrap(True)
        detail.set_xalign(0.0)
        body.append(detail)

        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        buttons.set_halign(Gtk.Align.END)
        cancel = Gtk.Button(label=self._tr("files_cancel"))
        cancel.add_css_class("files-btn")
        cancel.connect("clicked", lambda *_: dialog.close())
        buttons.append(cancel)
        confirm = Gtk.Button(label=self._tr("files_delete"))
        confirm.add_css_class("files-btn")
        confirm.add_css_class("danger")
        buttons.append(confirm)
        body.append(buttons)
        dialog.set_child(body)

        def do_delete(*_args) -> None:
            dialog.close()
            try:
                files_core.delete_path(item.path)
            except files_core.FileOpError as exc:
                self._refresh()
                self._set_status(self._error_text(exc), error=True)
                return
            self._refresh()
            self._set_status(self._tr("files_deleted", item.name))

        confirm.connect("clicked", do_delete)
        dialog.connect("close-request", self._on_dialog_close)
        self._add_escape(dialog)
        dialog.present()

    def _on_new_folder(self) -> None:
        def create(name: str) -> str | None:
            try:
                target = files_core.create_folder(self._current, name)
            except files_core.FileOpError as exc:
                return self._error_text(exc)
            self._refresh(select=target.name)
            self._set_status(self._tr("files_created", target.name))
            return None

        self._ask_name(
            title=self._tr("files_create_title"),
            hint=self._tr("files_create_hint"),
            initial=self._tr("files_new_folder_default"),
            confirm_key="files_create_confirm",
            on_confirm=create,
        )

    def _ask_name(self, *, title: str, hint: str, initial: str, confirm_key: str, on_confirm) -> None:
        dialog = Gtk.Window(transient_for=self, modal=True, title=title)
        dialog.add_css_class("files-window")
        dialog.add_css_class("files-dialog")
        dialog.set_default_size(440, -1)
        dialog.set_resizable(False)
        self._dialog = dialog

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.add_css_class("files-dialog-body")
        heading = Gtk.Label(label=title)
        heading.add_css_class("files-dialog-title")
        heading.set_halign(Gtk.Align.START)
        body.append(heading)
        entry = Gtk.Entry()
        entry.set_placeholder_text(hint)
        entry.set_text(initial)
        body.append(entry)
        error = Gtk.Label(label="")
        error.add_css_class("files-error")
        error.set_halign(Gtk.Align.START)
        error.set_wrap(True)
        error.set_xalign(0.0)
        error.set_visible(False)
        body.append(error)

        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        buttons.set_halign(Gtk.Align.END)
        cancel = Gtk.Button(label=self._tr("files_cancel"))
        cancel.add_css_class("files-btn")
        cancel.connect("clicked", lambda *_: dialog.close())
        buttons.append(cancel)
        confirm = Gtk.Button(label=self._tr(confirm_key))
        confirm.add_css_class("files-btn")
        confirm.add_css_class("primary")
        buttons.append(confirm)
        body.append(buttons)
        dialog.set_child(body)

        def submit(*_args) -> None:
            problem = on_confirm(entry.get_text())
            if problem:
                error.set_label(problem)
                error.set_visible(True)
                entry.grab_focus()
                return
            dialog.close()

        confirm.connect("clicked", submit)
        entry.connect("activate", submit)
        dialog.connect("close-request", self._on_dialog_close)
        self._add_escape(dialog)
        dialog.present()

        def focus_entry() -> bool:
            entry.grab_focus()
            entry.select_region(0, -1)
            return False

        GLib.idle_add(focus_entry)

    def _on_dialog_close(self, _dialog) -> bool:
        self._dialog = None
        return False

    @staticmethod
    def _add_escape(dialog: Gtk.Window) -> None:
        controller = Gtk.EventControllerKey()
        controller.connect(
            "key-pressed",
            lambda _c, keyval, _code, _state: (dialog.close(), True)[1] if keyval == Gdk.KEY_Escape else False,
        )
        dialog.add_controller(controller)

    # --------------------------------------------------------------- keyboard
    def _on_key(self, _controller, keyval, _keycode, state) -> bool:
        if self._dialog is not None:
            return False
        control = bool(state & Gdk.ModifierType.CONTROL_MASK)
        shift = bool(state & Gdk.ModifierType.SHIFT_MASK)
        alt = bool(state & Gdk.ModifierType.ALT_MASK)
        if control and keyval in (Gdk.KEY_c, Gdk.KEY_C):
            self._on_copy()
            return True
        if control and keyval in (Gdk.KEY_x, Gdk.KEY_X):
            self._on_move()
            return True
        if control and keyval in (Gdk.KEY_v, Gdk.KEY_V):
            self._on_paste()
            return True
        if control and shift and keyval in (Gdk.KEY_n, Gdk.KEY_N):
            self._on_new_folder()
            return True
        if keyval == Gdk.KEY_Delete:
            self._on_delete()
            return True
        if alt and keyval == Gdk.KEY_Left:
            self._on_back()
            return True
        focus = self.get_focus()
        in_entry = focus is self.path_entry or isinstance(focus, Gtk.Entry)
        if keyval == Gdk.KEY_BackSpace and not in_entry:
            self._on_back()
            return True
        return False


class AuraFiles(Gtk.Application):
    def __init__(self, start: str | None = None) -> None:
        super().__init__(
            application_id="org.auraos.AuraFiles",
            flags=Gio.ApplicationFlags.NON_UNIQUE,
        )
        self.initial_path = start
        self.window: FilesWindow | None = None

    def do_activate(self) -> None:
        settings = Gtk.Settings.get_default()
        if settings is not None:
            settings.set_property("gtk-application-prefer-dark-theme", True)
        configure_icon_theme()
        load_css()
        self.window = FilesWindow(self, self.initial_path)
        self.window.present()


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    start = next((arg for arg in args if not arg.startswith("-")), None)
    app = AuraFiles(start)
    return app.run([sys.argv[0] if sys.argv else "aura-files"])


if __name__ == "__main__":
    raise SystemExit(main())
