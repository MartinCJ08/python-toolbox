"""Validate environment setup for the project."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.config import load_dotenv
from core.logger import get_logger, setup_logging


def _parse_env_keys(path: Path) -> set[str]:
    keys: set[str] = set()
    if not path.exists():
        return keys

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key = line.split("=", 1)[0].strip()
        if key:
            keys.add(key)
    return keys


def _parse_version(value: str) -> tuple[int, ...]:
    return tuple(int(part) for part in value.strip().split(".") if part.strip())


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check environment variables and tooling.")
    parser.add_argument("--env-file", default=".env", help="Optional .env file to load.")
    parser.add_argument("--example-file", default=".env.example", help="File used to discover required variables.")
    parser.add_argument(
        "--required",
        nargs="*",
        default=[],
        help="Extra required environment variables (space or comma separated).",
    )
    parser.add_argument("--command", action="append", default=[], help="Command that must exist in PATH.")
    parser.add_argument("--min-python", default="3.10", help="Minimum Python version (default: 3.10).")
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def _split_fields(values: list[str]) -> set[str]:
    output: set[str] = set()
    for value in values:
        for item in value.split(","):
            cleaned = item.strip()
            if cleaned:
                output.add(cleaned)
    return output


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    env_path = Path(args.env_file).expanduser().resolve()
    example_path = Path(args.example_file).expanduser().resolve()

    if env_path.exists():
        load_dotenv(env_path, override=False)
        logger.info("Loaded environment variables from %s", env_path)
    else:
        logger.info("Env file not found (skipping load): %s", env_path)

    required_from_example = _parse_env_keys(example_path)
    required_from_args = _split_fields(args.required)
    required_vars = sorted(required_from_example | required_from_args)

    missing_vars: list[str] = []
    for key in required_vars:
        value = os.getenv(key)
        if value is None or str(value).strip() == "":
            missing_vars.append(key)

    missing_commands: list[str] = []
    for command in args.command:
        if shutil.which(command) is None:
            missing_commands.append(command)

    current_python = sys.version_info[:3]
    min_python = _parse_version(args.min_python)
    python_ok = current_python >= min_python

    print(f"Python version: {current_python[0]}.{current_python[1]}.{current_python[2]}")
    print(f"Minimum required: {args.min_python}")
    print(f"Python check: {'OK' if python_ok else 'FAIL'}")
    print("")
    print(f"Required variables checked: {len(required_vars)}")
    print(f"Missing variables: {len(missing_vars)}")
    for name in missing_vars:
        print(f"  - {name}")
    print("")
    print(f"Required commands checked: {len(args.command)}")
    print(f"Missing commands: {len(missing_commands)}")
    for name in missing_commands:
        print(f"  - {name}")

    failed = (not python_ok) or bool(missing_vars) or bool(missing_commands)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
