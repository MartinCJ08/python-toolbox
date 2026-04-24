"""Show filesystem usage and largest entries in a directory."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.logger import get_logger, setup_logging


def human_size(value: int) -> str:
    size = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB", "PB"):
        if size < 1024 or unit == "PB":
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{size:.2f} PB"


def path_size(path: Path) -> int:
    if path.is_file():
        try:
            return path.stat().st_size
        except OSError:
            return 0

    total = 0
    for candidate in path.rglob("*"):
        if not candidate.is_file():
            continue
        try:
            total += candidate.stat().st_size
        except OSError:
            continue
    return total


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Inspect disk usage for a path.")
    parser.add_argument("path", nargs="?", default=".", help="Path to inspect (default: current directory).")
    parser.add_argument("--top", type=int, default=10, help="Show top N largest entries (default: 10).")
    parser.add_argument(
        "--min-mb",
        type=float,
        default=0.0,
        help="Only include entries with at least this size in MB.",
    )
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    base_path = Path(args.path).expanduser().resolve()
    if not base_path.exists():
        logger.error("Path does not exist: %s", base_path)
        return 1

    usage = shutil.disk_usage(base_path)
    print(f"Path: {base_path}")
    print(f"Total: {human_size(usage.total)}")
    print(f"Used:  {human_size(usage.used)}")
    print(f"Free:  {human_size(usage.free)}")
    print("")

    if base_path.is_file():
        print(f"{human_size(base_path.stat().st_size):>12}  {base_path}")
        return 0

    threshold = int(args.min_mb * 1024 * 1024)
    entries: list[tuple[int, Path]] = []
    for child in base_path.iterdir():
        size = path_size(child)
        if size >= threshold:
            entries.append((size, child))

    entries.sort(key=lambda item: item[0], reverse=True)
    print(f"Top {min(args.top, len(entries))} entries:")
    for size, path in entries[: args.top]:
        print(f"{human_size(size):>12}  {path.name}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
