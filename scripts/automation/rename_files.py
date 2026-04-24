"""Bulk rename files with prefix/suffix/replace rules."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from uuid import uuid4

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.file_utils import list_files
from core.logger import get_logger, setup_logging


def _build_target_name(path: Path, args: argparse.Namespace, index: int) -> Path:
    stem = path.stem
    for old, new in args.replace:
        stem = stem.replace(old, new)

    if args.prefix:
        stem = f"{args.prefix}{stem}"
    if args.suffix:
        stem = f"{stem}{args.suffix}"
    if args.numbered:
        number = f"{index:0{args.zero_pad}d}" if args.zero_pad > 0 else str(index)
        stem = f"{number}_{stem}"

    return path.with_name(f"{stem}{path.suffix}")


def _available_temp_name(path: Path) -> Path:
    return path.with_name(f".__tmp__{path.name}.{uuid4().hex}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Rename files in bulk.")
    parser.add_argument("directory", nargs="?", default=".", help="Base directory (default: current).")
    parser.add_argument("--pattern", default="*", help="Glob pattern (default: *).")
    parser.add_argument("--recursive", action="store_true", help="Include files from subdirectories.")
    parser.add_argument("--prefix", default="", help="Text added before file stem.")
    parser.add_argument("--suffix", default="", help="Text added after file stem.")
    parser.add_argument(
        "--replace",
        nargs=2,
        action="append",
        default=[],
        metavar=("OLD", "NEW"),
        help="Replace OLD with NEW in file stem. Can be repeated.",
    )
    parser.add_argument("--numbered", action="store_true", help="Prefix names with a sequence number.")
    parser.add_argument("--start", type=int, default=1, help="Start value for numbering (default: 1).")
    parser.add_argument("--zero-pad", type=int, default=0, help="Zero padding width for numbering.")
    parser.add_argument("--dry-run", action="store_true", help="Show planned changes without renaming.")
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    base_dir = Path(args.directory).expanduser().resolve()
    files = [path for path in list_files(base_dir, args.pattern, recursive=args.recursive) if path.is_file()]
    if not files:
        logger.warning("No files found in %s with pattern '%s'.", base_dir, args.pattern)
        return 0

    plan: list[tuple[Path, Path]] = []
    for index, source in enumerate(files, start=args.start):
        target = _build_target_name(source, args, index)
        plan.append((source, target))

    source_set = {source for source, _ in plan}
    target_set: set[Path] = set()
    for source, target in plan:
        if source == target:
            continue
        if target in target_set:
            logger.error("Naming collision detected for target: %s", target)
            return 1
        if target.exists() and target not in source_set:
            logger.error("Target already exists and is not part of rename set: %s", target)
            return 1
        target_set.add(target)

    for source, target in plan:
        if source == target:
            logger.info("Skip (unchanged): %s", source.name)
            continue
        logger.info("%s -> %s", source.name, target.name)

    if args.dry_run:
        logger.info("Dry-run complete. No files changed.")
        return 0

    staged: list[tuple[Path, Path]] = []
    for source, target in plan:
        if source == target:
            continue
        temp = _available_temp_name(source)
        source.rename(temp)
        staged.append((temp, target))

    for temp, target in staged:
        temp.rename(target)

    logger.info("Renamed %d file(s).", len(staged))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
