"""Reusable file system helpers."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any


def ensure_dir(path: str | Path) -> Path:
    """Create a directory if it does not exist and return it."""
    directory = Path(path)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def list_files(
    directory: str | Path,
    pattern: str = "*",
    *,
    recursive: bool = False,
    include_directories: bool = False,
) -> list[Path]:
    """List files in a directory matching a glob pattern."""
    base = Path(directory)
    iterator = base.rglob(pattern) if recursive else base.glob(pattern)
    items: list[Path] = []
    for item in iterator:
        if item.is_dir() and not include_directories:
            continue
        items.append(item)
    return sorted(items)


def read_text(path: str | Path, *, encoding: str = "utf-8") -> str:
    return Path(path).read_text(encoding=encoding)


def write_text(
    path: str | Path,
    content: str,
    *,
    encoding: str = "utf-8",
    create_parent: bool = True,
) -> Path:
    output = Path(path)
    if create_parent and output.parent:
        output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding=encoding)
    return output


def read_json(path: str | Path, *, encoding: str = "utf-8") -> Any:
    return json.loads(read_text(path, encoding=encoding))


def write_json(
    path: str | Path,
    payload: Any,
    *,
    encoding: str = "utf-8",
    indent: int = 2,
    sort_keys: bool = False,
) -> Path:
    body = json.dumps(payload, indent=indent, sort_keys=sort_keys, ensure_ascii=False) + "\n"
    return write_text(path, body, encoding=encoding)


def copy_file(
    source: str | Path,
    destination: str | Path,
    *,
    overwrite: bool = False,
) -> Path:
    src = Path(source)
    dst = Path(destination)

    if dst.is_dir():
        dst = dst / src.name
    if dst.exists() and not overwrite:
        raise FileExistsError(f"Destination already exists: {dst}")

    if dst.parent:
        dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return dst


def move_file(
    source: str | Path,
    destination: str | Path,
    *,
    overwrite: bool = False,
) -> Path:
    src = Path(source)
    dst = Path(destination)

    if dst.is_dir():
        dst = dst / src.name
    if dst.exists() and not overwrite:
        raise FileExistsError(f"Destination already exists: {dst}")

    if dst.parent:
        dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))
    return dst


def delete_path(path: str | Path, *, missing_ok: bool = True) -> None:
    target = Path(path)
    if not target.exists():
        if missing_ok:
            return
        raise FileNotFoundError(target)
    if target.is_dir():
        shutil.rmtree(target)
    else:
        target.unlink()


def file_hash(path: str | Path, algorithm: str = "sha256", chunk_size: int = 65_536) -> str:
    hasher = hashlib.new(algorithm)
    with Path(path).open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()
