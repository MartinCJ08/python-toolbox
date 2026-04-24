"""Clean CSV files by trimming, filtering, and optional deduplication."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.logger import get_logger, setup_logging


def _clean_row(row: dict[str, str], trim: bool) -> dict[str, str]:
    if not trim:
        return row
    cleaned: dict[str, str] = {}
    for key, value in row.items():
        if isinstance(value, str):
            cleaned[key] = value.strip()
        else:
            cleaned[key] = value
    return cleaned


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Clean CSV file contents.")
    parser.add_argument("input", help="Input CSV file path.")
    parser.add_argument("--output", default=None, help="Output CSV file path (default: <input>_cleaned.csv).")
    parser.add_argument("--delimiter", default=",", help="CSV delimiter (default: ,).")
    parser.add_argument("--encoding", default="utf-8", help="File encoding (default: utf-8).")
    parser.add_argument("--no-trim", action="store_true", help="Disable whitespace trimming.")
    parser.add_argument("--drop-empty-rows", action="store_true", help="Drop rows where all values are empty.")
    parser.add_argument("--deduplicate", action="store_true", help="Remove duplicated rows.")
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    input_path = Path(args.input).expanduser().resolve()
    if not input_path.exists():
        logger.error("Input file does not exist: %s", input_path)
        return 1

    output_path = (
        Path(args.output).expanduser().resolve()
        if args.output
        else input_path.with_name(f"{input_path.stem}_cleaned{input_path.suffix}")
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    trim = not args.no_trim
    total_rows = 0
    kept_rows = 0
    deduped_rows = 0
    dropped_rows = 0
    seen: set[tuple[str, ...]] = set()

    with input_path.open("r", encoding=args.encoding, newline="") as src:
        reader = csv.DictReader(src, delimiter=args.delimiter)
        if not reader.fieldnames:
            logger.error("CSV header not found in input file.")
            return 1

        with output_path.open("w", encoding=args.encoding, newline="") as dst:
            writer = csv.DictWriter(dst, fieldnames=reader.fieldnames, delimiter=args.delimiter)
            writer.writeheader()

            for row in reader:
                total_rows += 1
                cleaned = _clean_row(row, trim=trim)

                if args.drop_empty_rows and all(not str(value or "").strip() for value in cleaned.values()):
                    dropped_rows += 1
                    continue

                if args.deduplicate:
                    key = tuple(str(cleaned.get(field, "")) for field in reader.fieldnames)
                    if key in seen:
                        deduped_rows += 1
                        continue
                    seen.add(key)

                writer.writerow(cleaned)
                kept_rows += 1

    logger.info("Input rows: %d", total_rows)
    logger.info("Output rows: %d", kept_rows)
    if args.drop_empty_rows:
        logger.info("Dropped empty rows: %d", dropped_rows)
    if args.deduplicate:
        logger.info("Removed duplicates: %d", deduped_rows)
    logger.info("Saved cleaned CSV to %s", output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
