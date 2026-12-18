"""File manager logic for Aura Files.

Only the Python standard library is used here (no GTK), so the logic can be
checked on a normal computer without a desktop session.
"""

from __future__ import annotations

import mimetypes
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

TEXT_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".rst", ".log", ".csv", ".tsv",
    ".conf", ".cfg", ".ini", ".toml", ".yaml", ".yml", ".json", ".xml",
    ".html", ".htm", ".css", ".js", ".py", ".sh", ".bash", ".c", ".h",
    ".desktop", ".service", ".sources", ".list", ".env", ".cmake", ".mk",
}
IMAGE_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg", ".ico",
    ".tif", ".tiff", ".ppm", ".pgm", ".pbm", ".xpm",
}


class FileOpError(Exception):
    """A file operation failed. `code` is a stable key for translations."""

    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}" if detail else code)


@dataclass
class Entry:
    name: str
    path: Path
    is_dir: bool
    kind: str
    size: int = 0


def _looks_like_text(path: Path) -> bool:
    try:
        with path.open("rb") as handle:
            chunk = handle.read(4096)
    except OSError:
        return False
    if b"\0" in chunk:
        return False
    try:
        chunk.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def kind_for(path: Path) -> str:
    """Return 'dir', 'image', 'text' or 'other' for a path."""
    path = Path(path)
    if path.is_dir():
        return "dir"
    suffix = path.suffix.lower()
    mime, _encoding = mimetypes.guess_type(path.name)
    if suffix in IMAGE_EXTENSIONS or (mime and mime.startswith("image/")):
        return "image"
    if suffix in TEXT_EXTENSIONS or (mime and mime.startswith("text/")):
        return "text"
    try:
        if path.is_file() and path.stat().st_size <= 2 * 1024 * 1024 and _looks_like_text(path):
            return "text"
    except OSError:
        pass
    return "other"


def list_dir(path: str | os.PathLike) -> list[Entry]:
    """List visible entries: folders first, then files, both by name."""
    directory = Path(path)
    entries: list[Entry] = []
    for child in directory.iterdir():
        if child.name.startswith("."):
            continue
        try:
            is_dir = child.is_dir()
            kind = "dir" if is_dir else kind_for(child)
            size = 0 if is_dir else child.stat().st_size
        except OSError:
            is_dir, kind, size = False, "other", 0
        entries.append(Entry(child.name, child, is_dir, kind, size))
    entries.sort(key=lambda item: (not item.is_dir, item.name.casefold()))
    return entries


def format_size(size: int) -> str:
    value = float(max(0, int(size)))
    units = ("B", "KB", "MB", "GB", "TB")
    unit = units[0]
    for candidate in units:
        unit = candidate
        if value < 1024 or candidate == units[-1]:
            break
        value /= 1024.0
    if unit == "B":
        return f"{int(value)} {unit}"
    return f"{value:.1f} {unit}"


def _unique_target(dest_dir: Path, src: Path) -> Path:
    target = dest_dir / src.name
    if not target.exists() and not target.is_symlink():
        return target
    if src.is_dir():
        stem, suffix = src.name, ""
    else:
        stem, suffix = src.stem or src.name, src.suffix
    for index in range(2, 10000):
        candidate = dest_dir / f"{stem} ({index}){suffix}"
        if not candidate.exists() and not candidate.is_symlink():
            return candidate
    raise FileOpError("exists", str(target))


def _require_source(src: Path) -> None:
    if not src.exists() and not src.is_symlink():
        raise FileOpError("missing", str(src))


def _require_dir(dest_dir: Path) -> None:
    if not dest_dir.is_dir():
        raise FileOpError("missing", str(dest_dir))


def _is_inside(child: Path, parent: Path) -> bool:
    try:
        child_res = child.resolve()
        parent_res = parent.resolve()
    except OSError:
        return False
    return child_res == parent_res or parent_res in child_res.parents


def copy_path(src: str | os.PathLike, dest_dir: str | os.PathLike) -> Path:
    """Copy a file or folder into dest_dir. Returns the new path."""
    src_path, dest_path = Path(src), Path(dest_dir)
    _require_source(src_path)
    _require_dir(dest_path)
    if src_path.is_dir() and _is_inside(dest_path, src_path):
        raise FileOpError("inside", src_path.name)
    target = _unique_target(dest_path, src_path)
    try:
        if src_path.is_symlink():
            os.symlink(os.readlink(src_path), target)
        elif src_path.is_dir():
            shutil.copytree(src_path, target, symlinks=True)
        else:
            shutil.copy2(src_path, target)
    except OSError as exc:
        raise FileOpError("os", str(exc)) from exc
    return target


def move_path(src: str | os.PathLike, dest_dir: str | os.PathLike) -> Path:
    """Move a file or folder into dest_dir. Returns the new path."""
    src_path, dest_path = Path(src), Path(dest_dir)
    _require_source(src_path)
    _require_dir(dest_path)
    try:
        if src_path.parent.resolve() == dest_path.resolve():
            raise FileOpError("same", src_path.name)
    except OSError:
        pass
    if src_path.is_dir() and not src_path.is_symlink() and _is_inside(dest_path, src_path):
        raise FileOpError("inside", src_path.name)
    target = _unique_target(dest_path, src_path)
    try:
        shutil.move(str(src_path), str(target))
    except OSError as exc:
        raise FileOpError("os", str(exc)) from exc
    return target


def delete_path(path: str | os.PathLike) -> None:
    """Delete a file, symlink or folder (with all its contents)."""
    target = Path(path)
    if not target.exists() and not target.is_symlink():
        raise FileOpError("missing", str(target))
    try:
        if target.is_symlink() or target.is_file():
            target.unlink()
        else:
            shutil.rmtree(target)
    except OSError as exc:
        raise FileOpError("os", str(exc)) from exc


def create_folder(parent: str | os.PathLike, name: str) -> Path:
    """Create a new folder inside parent. Returns the new path."""
    clean = name.strip()
    if not clean or clean in (".", "..") or "/" in clean or "\0" in clean:
        raise FileOpError("name", name)
    parent_path = Path(parent)
    _require_dir(parent_path)
    target = parent_path / clean
    if target.exists() or target.is_symlink():
        raise FileOpError("exists", clean)
    try:
        target.mkdir()
    except OSError as exc:
        raise FileOpError("os", str(exc)) from exc
    return target
