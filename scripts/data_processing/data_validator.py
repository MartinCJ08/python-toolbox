"""Validate JSON/CSV records with required, non-empty, and numeric checks."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys
from typing import Any

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.file_utils import read_json, write_json
from core.logger import get_logger, setup_logging


def _load_records(path: Path, fmt: str | None = None, encoding: str = "utf-8") -> list[dict[str, Any]]:
    guessed = fmt or path.suffix.lstrip(".").lower()
    if guessed == "csv":
        with path.open("r", encoding=encoding, newline="") as handle:
            reader = csv.DictReader(handle)
            return list(reader)

    if guessed == "json":
        payload = read_json(path, encoding=encoding)
        if isinstance(payload, list):
            return [item if isinstance(item, dict) else {"value": item} for item in payload]
        if isinstance(payload, dict):
            if isinstance(payload.get("data"), list):
                return [item if isinstance(item, dict) else {"value": item} for item in payload["data"]]
            return [payload]
        return [{"value": payload}]

    raise ValueError(f"Unsupported format: {guessed}")


def _parse_fields(values: list[str]) -> list[str]:
    fields: list[str] = []
    for raw in values:
        for field in raw.split(","):
            candidate = field.strip()
            if candidate:
                fields.append(candidate)
    return sorted(set(fields))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate records from CSV or JSON files.")
    parser.add_argument("input", help="Input data file.")
    parser.add_argument("--format", choices=("csv", "json"), default=None, help="Force input format.")
    parser.add_argument("--encoding", default="utf-8", help="File encoding (default: utf-8).")
    parser.add_argument("--required", nargs="*", default=[], help="Required fields (space or comma separated).")
    parser.add_argument("--non-empty", nargs="*", default=[], help="Fields that must contain values.")
    parser.add_argument("--numeric", nargs="*", default=[], help="Fields that must be numeric.")
    parser.add_argument("--report", default=None, help="Write validation report JSON to this path.")
    parser.add_argument("--allow-errors", action="store_true", help="Always exit with code 0.")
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

    required_fields = _parse_fields(args.required)
    non_empty_fields = _parse_fields(args.non_empty)
    numeric_fields = _parse_fields(args.numeric)

    records = _load_records(input_path, fmt=args.format, encoding=args.encoding)
    errors: list[dict[str, Any]] = []
    valid_count = 0

    for row_index, record in enumerate(records, start=1):
        row_errors: list[str] = []

        for field in required_fields:
            if field not in record:
                row_errors.append(f"Missing required field: {field}")

        for field in non_empty_fields:
            value = record.get(field, "")
            if value is None or str(value).strip() == "":
                row_errors.append(f"Empty field: {field}")

        for field in numeric_fields:
            value = record.get(field, "")
            if value is None or str(value).strip() == "":
                row_errors.append(f"Missing numeric field value: {field}")
                continue
            try:
                float(str(value))
            except (TypeError, ValueError):
                row_errors.append(f"Non-numeric value for field {field}: {value}")

        if row_errors:
            errors.append({"row": row_index, "errors": row_errors})
        else:
            valid_count += 1

    report = {
        "file": str(input_path),
        "total_records": len(records),
        "valid_records": valid_count,
        "invalid_records": len(errors),
        "errors": errors,
    }

    logger.info("Total records: %d", report["total_records"])
    logger.info("Valid records: %d", report["valid_records"])
    logger.info("Invalid records: %d", report["invalid_records"])

    for issue in errors[:20]:
        logger.warning("Row %d: %s", issue["row"], "; ".join(issue["errors"]))
    if len(errors) > 20:
        logger.warning("...and %d more row error(s).", len(errors) - 20)

    if args.report:
        report_path = Path(args.report).expanduser().resolve()
        write_json(report_path, report)
        logger.info("Validation report saved to %s", report_path)

    if errors and not args.allow_errors:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
