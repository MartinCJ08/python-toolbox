"""Minimal API client for quick HTTP requests."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.file_utils import write_text
from core.logger import get_logger, setup_logging


def _parse_headers(header_values: list[str]) -> dict[str, str]:
    headers: dict[str, str] = {}
    for value in header_values:
        if ":" not in value:
            raise ValueError(f"Invalid header '{value}'. Expected format: Key:Value")
        key, raw = value.split(":", 1)
        headers[key.strip()] = raw.strip()
    return headers


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Send an HTTP request and print response.")
    parser.add_argument("url", help="Target URL.")
    parser.add_argument(
        "--method",
        default="GET",
        choices=("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"),
        help="HTTP method (default: GET).",
    )
    parser.add_argument("--header", action="append", default=[], help="Request header, e.g. 'Authorization: Bearer X'.")
    parser.add_argument("--data", default=None, help="Raw request body text.")
    parser.add_argument("--json", dest="json_body", default=None, help="JSON request body string.")
    parser.add_argument("--timeout", type=float, default=10.0, help="Timeout in seconds (default: 10).")
    parser.add_argument("--output", default=None, help="Save response body to file.")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON responses.")
    parser.add_argument("--show-headers", action="store_true", help="Print response headers.")
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    if args.data is not None and args.json_body is not None:
        logger.error("Use either --data or --json, not both.")
        return 1

    try:
        headers = _parse_headers(args.header)
    except ValueError as exc:
        logger.error(str(exc))
        return 1

    payload: bytes | None = None
    if args.json_body is not None:
        try:
            parsed = json.loads(args.json_body)
        except json.JSONDecodeError as exc:
            logger.error("Invalid JSON body: %s", exc)
            return 1
        payload = json.dumps(parsed).encode("utf-8")
        headers.setdefault("Content-Type", "application/json")
    elif args.data is not None:
        payload = args.data.encode("utf-8")

    request = urllib.request.Request(
        args.url,
        data=payload,
        method=args.method,
        headers=headers,
    )

    status_code = 0
    response_headers: dict[str, str] = {}
    response_body = ""

    try:
        with urllib.request.urlopen(request, timeout=args.timeout) as response:
            status_code = response.status
            response_headers = dict(response.headers.items())
            charset = response.headers.get_content_charset() or "utf-8"
            response_body = response.read().decode(charset, errors="replace")
    except urllib.error.HTTPError as exc:
        status_code = exc.code
        response_headers = dict(exc.headers.items()) if exc.headers else {}
        charset = exc.headers.get_content_charset() if exc.headers else None
        response_body = exc.read().decode(charset or "utf-8", errors="replace")
    except Exception as exc:
        logger.error("Request failed: %s", exc)
        return 1

    print(f"Status: {status_code}")
    if args.show_headers and response_headers:
        print("Headers:")
        for key, value in response_headers.items():
            print(f"  {key}: {value}")

    body_to_print = response_body
    if args.pretty:
        try:
            body_to_print = json.dumps(json.loads(response_body), indent=2, ensure_ascii=False)
        except json.JSONDecodeError:
            pass

    if args.output:
        output_path = Path(args.output).expanduser().resolve()
        write_text(output_path, body_to_print)
        logger.info("Saved response body to %s", output_path)
    else:
        if body_to_print:
            print(body_to_print)

    return 0 if 200 <= status_code < 400 else 1


if __name__ == "__main__":
    raise SystemExit(main())
