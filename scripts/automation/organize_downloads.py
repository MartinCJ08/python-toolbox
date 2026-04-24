"""Organize files into category folders based on extension."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.file_utils import ensure_dir, move_file
from core.logger import get_logger, setup_logging

CATEGORIES: dict[str, set[str]] = {
    "images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg"},
    "documents": {".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".md"},
    "spreadsheets": {".csv", ".xls", ".xlsx"},
    "presentations": {".ppt", ".pptx", ".key"},
    "archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2"},
    "audio": {".mp3", ".wav", ".flac", ".aac", ".ogg"},
    "video": {".mp4", ".mov", ".mkv", ".avi", ".webm"},
    "executables": {".exe", ".msi", ".bat", ".sh", ".apk"},
    "code": {".py", ".js", ".ts", ".java", ".c", ".cpp", ".go", ".rs"},
}


def _resolve_category(file_path: Path, unknown_folder: str) -> str:
    ext = file_path.suffix.lower()
    for category, extensions in CATEGORIES.items():
        if ext in extensions:
            return category
    return unknown_folder


def _available_target(target_dir: Path, original_name: str) -> Path:
    candidate = target_dir / original_name
    if not candidate.exists():
        return candidate

    stem = Path(original_name).stem
    suffix = Path(original_name).suffix
    index = 1
    while True:
        candidate = target_dir / f"{stem}_{index}{suffix}"
        if not candidate.exists():
            return candidate
        index += 1


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Organize files by extension into category folders.")
    parser.add_argument(
        "directory",
        nargs="?",
        default=str(Path.home() / "Downloads"),
        help="Directory to organize (default: user Downloads).",
    )
    parser.add_argument("--recursive", action="store_true", help="Include files in subfolders.")
    parser.add_argument("--dry-run", action="store_true", help="Show changes without moving files.")
    parser.add_argument(
        "--unknown-folder",
        default="others",
        help="Folder name for unknown file types (default: others).",
    )
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    base_dir = Path(args.directory).expanduser().resolve()
    if not base_dir.exists() or not base_dir.is_dir():
        logger.error("Directory does not exist or is not a folder: %s", base_dir)
        return 1

    iterator = base_dir.rglob("*") if args.recursive else base_dir.iterdir()
    files = [path for path in iterator if path.is_file()]
    if not files:
        logger.info("No files found in %s.", base_dir)
        return 0

    categories = set(CATEGORIES) | {args.unknown_folder}
    moved_count = 0
    for file_path in files:
        # Avoid re-processing files already in a category folder.
        if file_path.parent != base_dir and file_path.parent.name in categories:
            continue

        category = _resolve_category(file_path, args.unknown_folder)
        target_dir = ensure_dir(base_dir / category)
        target_path = _available_target(target_dir, file_path.name)
        if file_path.resolve() == target_path.resolve():
            continue

        logger.info("%s -> %s", file_path, target_path)
        if not args.dry_run:
            move_file(file_path, target_path, overwrite=False)
            moved_count += 1

    if args.dry_run:
        logger.info("Dry-run complete.")
    else:
        logger.info("Moved %d file(s).", moved_count)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
