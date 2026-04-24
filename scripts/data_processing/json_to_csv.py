"""Convert JSON records into a CSV file."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys
from typing import Any

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.file_utils import read_json
from core.logger import get_logger, setup_logging


def _flatten_record(record: dict[str, Any], prefix: str = "", sep: str = ".") -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for key, value in record.items():
        full_key = f"{prefix}{sep}{key}" if prefix else key
        if isinstance(value, dict):
            flat.update(_flatten_record(value, prefix=full_key, sep=sep))
        elif isinstance(value, list):
            if all(not isinstance(item, (dict, list)) for item in value):
                flat[full_key] = "|".join(str(item) for item in value)
            else:
                flat[full_key] = json.dumps(value, ensure_ascii=False)
        else:
            flat[full_key] = value
    return flat


def _normalize_records(payload: Any, records_key: str | None = None) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        records = payload
    elif isinstance(payload, dict):
        if records_key and isinstance(payload.get(records_key), list):
            records = payload[records_key]
        else:
            records = [payload]
    else:
        raise ValueError("Input JSON must be an object or a list of objects.")

    normalized: list[dict[str, Any]] = []
    for item in records:
        if isinstance(item, dict):
            normalized.append(item)
        else:
            normalized.append({"value": item})
    return normalized


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Convert JSON to CSV.")
    parser.add_argument("input", help="Input JSON file.")
    parser.add_argument("--output", default=None, help="Output CSV file path (default: <input>.csv).")
    parser.add_argument(
        "--records-key",
        default=None,
        help="Use this key when the JSON root is an object containing records list.",
    )
    parser.add_argument("--no-flatten", action="store_true", help="Keep nested objects as JSON strings.")
    parser.add_argument("--encoding", default="utf-8", help="File encoding (default: utf-8).")
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    input_path = Path(args.input).expanduser().resolve()
    if not input_path.exists():
        logger.error("Input JSON file does not exist: %s", input_path)
        return 1

    output_path = (
        Path(args.output).expanduser().resolve()
        if args.output
        else input_path.with_name(f"{input_path.stem}.csv")
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    payload = read_json(input_path, encoding=args.encoding)
    records = _normalize_records(payload, records_key=args.records_key)
    if not records:
        logger.error("No records found to convert.")
        return 1

    processed: list[dict[str, Any]] = []
    for record in records:
        if args.no_flatten:
            processed_record = {}
            for key, value in record.items():
                if isinstance(value, (dict, list)):
                    processed_record[key] = json.dumps(value, ensure_ascii=False)
                else:
                    processed_record[key] = value
            processed.append(processed_record)
        else:
            processed.append(_flatten_record(record))

    fieldnames = sorted({key for record in processed for key in record.keys()})
    if not fieldnames:
        logger.error("Records have no fields to write.")
        return 1

    with output_path.open("w", encoding=args.encoding, newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(processed)

    logger.info("Converted %d record(s) from %s to %s", len(processed), input_path, output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
