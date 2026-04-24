"""Random utility helpers exposed as subcommands."""

from __future__ import annotations

import argparse
import random
import secrets
from pathlib import Path
import sys
import uuid

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.logger import get_logger, setup_logging


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Misc random generators.")
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    int_parser = subparsers.add_parser("int", help="Generate random integers.")
    int_parser.add_argument("--min", dest="min_value", type=int, default=0, help="Minimum value.")
    int_parser.add_argument("--max", dest="max_value", type=int, default=100, help="Maximum value.")
    int_parser.add_argument("--count", type=int, default=1, help="How many numbers to generate.")

    float_parser = subparsers.add_parser("float", help="Generate random float numbers.")
    float_parser.add_argument("--min", dest="min_value", type=float, default=0.0, help="Minimum value.")
    float_parser.add_argument("--max", dest="max_value", type=float, default=1.0, help="Maximum value.")
    float_parser.add_argument("--count", type=int, default=1, help="How many numbers to generate.")
    float_parser.add_argument("--precision", type=int, default=4, help="Decimal places.")

    choice_parser = subparsers.add_parser("choice", help="Pick one random item.")
    choice_parser.add_argument("items", nargs="+", help="Items to choose from.")

    sample_parser = subparsers.add_parser("sample", help="Pick k unique random items.")
    sample_parser.add_argument("items", nargs="+", help="Source items.")
    sample_parser.add_argument("-k", type=int, required=True, help="Sample size.")

    shuffle_parser = subparsers.add_parser("shuffle", help="Shuffle a list of items.")
    shuffle_parser.add_argument("items", nargs="+", help="Items to shuffle.")

    uuid_parser = subparsers.add_parser("uuid", help="Generate UUID4 values.")
    uuid_parser.add_argument("--count", type=int, default=1, help="Number of UUID values.")

    token_parser = subparsers.add_parser("token", help="Generate secure random tokens.")
    token_parser.add_argument("--bytes", dest="num_bytes", type=int, default=16, help="Token byte size.")
    token_parser.add_argument("--count", type=int, default=1, help="Number of tokens.")
    token_parser.add_argument("--urlsafe", action="store_true", help="Generate URL-safe tokens.")

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)
    rng = random.SystemRandom()

    if args.command == "int":
        if args.min_value > args.max_value:
            logger.error("Invalid bounds: min cannot be greater than max.")
            return 1
        for _ in range(max(1, args.count)):
            print(rng.randint(args.min_value, args.max_value))
        return 0

    if args.command == "float":
        if args.min_value > args.max_value:
            logger.error("Invalid bounds: min cannot be greater than max.")
            return 1
        for _ in range(max(1, args.count)):
            value = rng.uniform(args.min_value, args.max_value)
            print(f"{value:.{max(0, args.precision)}f}")
        return 0

    if args.command == "choice":
        print(rng.choice(args.items))
        return 0

    if args.command == "sample":
        if args.k < 1 or args.k > len(args.items):
            logger.error("k must be between 1 and number of items.")
            return 1
        for item in rng.sample(args.items, args.k):
            print(item)
        return 0

    if args.command == "shuffle":
        items = list(args.items)
        rng.shuffle(items)
        for item in items:
            print(item)
        return 0

    if args.command == "uuid":
        for _ in range(max(1, args.count)):
            print(uuid.uuid4())
        return 0

    if args.command == "token":
        for _ in range(max(1, args.count)):
            if args.urlsafe:
                print(secrets.token_urlsafe(args.num_bytes))
            else:
                print(secrets.token_hex(args.num_bytes))
        return 0

    logger.error("Unknown command: %s", args.command)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
