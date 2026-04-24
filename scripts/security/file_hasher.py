"""Generate and verify file checksums."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.file_utils import file_hash, list_files, write_text
from core.logger import get_logger, setup_logging


def _parse_checksum_file(path: Path) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(maxsplit=1)
        if len(parts) != 2:
            continue
        digest, filename = parts
        entries.append((digest.strip(), filename.strip()))
    return entries


def _hash_path(path: Path, algorithm: str, recursive: bool) -> list[tuple[Path, str]]:
    if path.is_file():
        return [(path, file_hash(path, algorithm=algorithm))]

    files = [candidate for candidate in list_files(path, "*", recursive=recursive) if candidate.is_file()]
    results = [(candidate, file_hash(candidate, algorithm=algorithm)) for candidate in files]
    return results


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Hash files or verify checksum manifests.")
    parser.add_argument("path", help="File or directory path.")
    parser.add_argument("--algorithm", default="sha256", help="Hash algorithm (default: sha256).")
    parser.add_argument("--recursive", action="store_true", help="Recursively hash files in directories.")
    parser.add_argument("--output", default=None, help="Optional output file for generated checksums.")
    parser.add_argument("--verify", default=None, help="Checksum manifest file to verify.")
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

    if args.verify:
        checksum_path = Path(args.verify).expanduser().resolve()
        if not checksum_path.exists():
            logger.error("Checksum file not found: %s", checksum_path)
            return 1

        failed = 0
        checked = 0
        for expected_digest, file_name in _parse_checksum_file(checksum_path):
            target = Path(file_name)
            if not target.is_absolute():
                target = base_path / target
            target = target.resolve()

            if not target.exists():
                print(f"[MISSING] {target}")
                failed += 1
                continue

            actual = file_hash(target, algorithm=args.algorithm)
            checked += 1
            if actual.lower() == expected_digest.lower():
                print(f"[OK] {target}")
            else:
                print(f"[FAIL] {target}")
                print(f"  expected: {expected_digest}")
                print(f"  actual:   {actual}")
                failed += 1

        logger.info("Checked %d file(s). Failures: %d", checked, failed)
        return 1 if failed else 0

    results = _hash_path(base_path, algorithm=args.algorithm, recursive=args.recursive)
    if not results:
        logger.warning("No files found to hash.")
        return 0

    lines: list[str] = []
    for path, digest in results:
        line = f"{digest}  {path}"
        lines.append(line)
        print(line)

    if args.output:
        output_path = Path(args.output).expanduser().resolve()
        write_text(output_path, "\n".join(lines) + "\n")
        logger.info("Checksums written to %s", output_path)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
