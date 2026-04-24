"""Create a timestamped backup archive for a folder."""

from __future__ import annotations

import argparse
from datetime import datetime
import fnmatch
from pathlib import Path
import sys
import tarfile
import zipfile

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.file_utils import ensure_dir
from core.logger import get_logger, setup_logging


def _is_excluded(relative_path: Path, patterns: list[str]) -> bool:
    rel = relative_path.as_posix()
    name = relative_path.name
    return any(fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(name, pattern) for pattern in patterns)


def create_zip_backup(source: Path, output_path: Path, excludes: list[str]) -> int:
    count = 0
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for file_path in source.rglob("*"):
            if not file_path.is_file():
                continue
            relative = file_path.relative_to(source)
            if _is_excluded(relative, excludes):
                continue
            archive.write(file_path, arcname=relative.as_posix())
            count += 1
    return count


def create_tar_backup(source: Path, output_path: Path, excludes: list[str]) -> int:
    count = 0
    with tarfile.open(output_path, "w:gz") as archive:
        for file_path in source.rglob("*"):
            if not file_path.is_file():
                continue
            relative = file_path.relative_to(source)
            if _is_excluded(relative, excludes):
                continue
            archive.add(file_path, arcname=relative.as_posix())
            count += 1
    return count


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create a timestamped folder backup.")
    parser.add_argument("source", help="Folder to backup.")
    parser.add_argument("--output-dir", default="backups", help="Destination directory for archives.")
    parser.add_argument("--name", default=None, help="Base backup filename (default: source folder name).")
    parser.add_argument(
        "--format",
        choices=("zip", "tar"),
        default="zip",
        help="Archive format: zip or tar (tar.gz).",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Glob pattern to exclude (can be repeated).",
    )
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    source = Path(args.source).expanduser().resolve()
    if not source.exists() or not source.is_dir():
        logger.error("Source folder does not exist or is not a directory: %s", source)
        return 1

    output_dir = ensure_dir(Path(args.output_dir).expanduser().resolve())
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = args.name or source.name
    suffix = ".zip" if args.format == "zip" else ".tar.gz"
    output_path = output_dir / f"{base_name}_{timestamp}{suffix}"

    logger.info("Creating %s backup for %s", args.format, source)
    if args.format == "zip":
        added = create_zip_backup(source, output_path, args.exclude)
    else:
        added = create_tar_backup(source, output_path, args.exclude)

    logger.info("Backup created: %s (%d file(s))", output_path, added)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
