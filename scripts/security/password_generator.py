"""Generate strong passwords with configurable character sets."""

from __future__ import annotations

import argparse
import random
import secrets
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.logger import get_logger, setup_logging

LOWER = "abcdefghijklmnopqrstuvwxyz"
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DIGITS = "0123456789"
SYMBOLS = "!@#$%^&*()-_=+[]{};:,.?/|~"


def _filter_charset(charset: str, excluded: set[str]) -> str:
    return "".join(ch for ch in charset if ch not in excluded)


def generate_password(
    length: int,
    pools: dict[str, str],
    *,
    require_each: bool = True,
) -> str:
    if length <= 0:
        raise ValueError("Password length must be positive.")
    if not pools:
        raise ValueError("At least one character pool must be enabled.")

    all_chars = "".join(pools.values())
    if not all_chars:
        raise ValueError("No characters available after exclusions.")

    chars: list[str] = []
    if require_each:
        if length < len(pools):
            raise ValueError("Length is too short to include one character from each selected pool.")
        for pool in pools.values():
            chars.append(secrets.choice(pool))

    while len(chars) < length:
        chars.append(secrets.choice(all_chars))

    random.SystemRandom().shuffle(chars)
    return "".join(chars)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate random passwords.")
    parser.add_argument("--length", type=int, default=16, help="Password length (default: 16).")
    parser.add_argument("--count", type=int, default=1, help="Number of passwords to generate.")
    parser.add_argument("--no-lower", action="store_true", help="Disable lowercase letters.")
    parser.add_argument("--no-upper", action="store_true", help="Disable uppercase letters.")
    parser.add_argument("--no-digits", action="store_true", help="Disable digits.")
    parser.add_argument("--no-symbols", action="store_true", help="Disable symbols.")
    parser.add_argument("--exclude", default="", help="Characters to exclude from all sets.")
    parser.add_argument(
        "--no-require-each",
        action="store_true",
        help="Do not force at least one character from each selected set.",
    )
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    excluded = set(args.exclude)
    pools: dict[str, str] = {}
    if not args.no_lower:
        pools["lower"] = _filter_charset(LOWER, excluded)
    if not args.no_upper:
        pools["upper"] = _filter_charset(UPPER, excluded)
    if not args.no_digits:
        pools["digits"] = _filter_charset(DIGITS, excluded)
    if not args.no_symbols:
        pools["symbols"] = _filter_charset(SYMBOLS, excluded)

    empty_pools = [name for name, chars in pools.items() if not chars]
    if empty_pools:
        logger.error("Selected character set(s) are empty after exclusions: %s", ", ".join(empty_pools))
        return 1

    try:
        for _ in range(max(1, args.count)):
            password = generate_password(
                length=args.length,
                pools=pools,
                require_each=not args.no_require_each,
            )
            print(password)
    except ValueError as exc:
        logger.error(str(exc))
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
