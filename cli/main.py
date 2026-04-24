"""CLI entrypoint for python-toolbox shared helpers."""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path
import sys

if __package__ in {None, ""}:
    # Allow running directly via: python cli/main.py ...
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import file_hash, list_files, load_settings, read_text
from core.logger import get_logger, setup_logging


def cmd_env(args: argparse.Namespace, settings) -> int:
    payload = settings.to_dict()
    if args.as_json:
        print(json.dumps(payload, indent=2))
        return 0

    for key, value in payload.items():
        print(f"{key}={value}")
    return 0


def cmd_hash(args: argparse.Namespace, _settings) -> int:
    digest = file_hash(args.path, algorithm=args.algorithm)
    print(f"{digest}  {args.path}")
    return 0


def cmd_ls(args: argparse.Namespace, _settings) -> int:
    base_dir = Path(args.directory)
    for file_path in list_files(base_dir, args.pattern, recursive=args.recursive):
        print(file_path.resolve())
    return 0


def cmd_cat(args: argparse.Namespace, _settings) -> int:
    print(read_text(args.path), end="")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python-toolbox",
        description="Utility CLI for the python-toolbox project.",
    )
    parser.add_argument(
        "--env-file",
        default=".env",
        help="Path to .env file (default: .env, relative to project root).",
    )
    parser.add_argument(
        "--log-level",
        default=None,
        help="Override LOG_LEVEL from env (e.g. DEBUG, INFO, WARNING).",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    env_parser = subparsers.add_parser("env", help="Show loaded runtime settings.")
    env_parser.add_argument("--json", dest="as_json", action="store_true", help="Print settings as JSON.")
    env_parser.set_defaults(handler=cmd_env)

    hash_parser = subparsers.add_parser("hash", help="Calculate hash for a file.")
    hash_parser.add_argument("path", help="File path to hash.")
    hash_parser.add_argument("--algorithm", default="sha256", help="Hash algorithm (default: sha256).")
    hash_parser.set_defaults(handler=cmd_hash)

    ls_parser = subparsers.add_parser("ls", help="List files matching a glob pattern.")
    ls_parser.add_argument("directory", nargs="?", default=".", help="Base directory (default: current).")
    ls_parser.add_argument("--pattern", default="*", help="Glob pattern (default: *).")
    ls_parser.add_argument("--recursive", action="store_true", help="Traverse directories recursively.")
    ls_parser.set_defaults(handler=cmd_ls)

    cat_parser = subparsers.add_parser("cat", help="Print file contents.")
    cat_parser.add_argument("path", help="Path to text file.")
    cat_parser.set_defaults(handler=cmd_cat)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    settings = load_settings(args.env_file)
    if args.log_level:
        settings = replace(settings, log_level=str(args.log_level).upper())

    setup_logging(level=settings.log_level, log_file=settings.log_file)
    logger = get_logger(__name__)
    logger.debug("Running command: %s", args.command)

    try:
        return int(args.handler(args, settings))
    except Exception as exc:  # pragma: no cover
        logger.exception("Command failed: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
