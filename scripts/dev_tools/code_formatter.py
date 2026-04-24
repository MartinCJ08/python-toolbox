"""Run common Python formatters from a single command."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.logger import get_logger, setup_logging


def _build_commands(tool: str, target: str, check: bool) -> list[list[str]]:
    if tool == "ruff":
        if check:
            return [["ruff", "format", "--check", target], ["ruff", "check", target]]
        return [["ruff", "format", target], ["ruff", "check", "--fix", target]]
    if tool == "black":
        if check:
            return [["black", "--check", target]]
        return [["black", target]]
    if tool == "isort":
        if check:
            return [["isort", "--check-only", target]]
        return [["isort", target]]
    raise ValueError(f"Unsupported tool: {tool}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Format Python code with selected tools.")
    parser.add_argument("path", nargs="?", default=".", help="Target path to format (default: current dir).")
    parser.add_argument(
        "--tools",
        default="ruff,black,isort",
        help="Comma-separated list of tools (supported: ruff, black, isort).",
    )
    parser.add_argument("--check", action="store_true", help="Run in check mode without modifying files.")
    parser.add_argument(
        "--fail-missing",
        action="store_true",
        help="Exit non-zero when a selected formatter is not installed.",
    )
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    target = str(Path(args.path).expanduser().resolve())
    tools = [tool.strip().lower() for tool in args.tools.split(",") if tool.strip()]
    if not tools:
        logger.error("No tools selected.")
        return 1

    failed = False
    for tool in tools:
        executable = shutil.which(tool)
        if executable is None:
            message = f"Formatter not found in PATH: {tool}"
            if args.fail_missing:
                logger.error(message)
                failed = True
            else:
                logger.warning("%s (skipping)", message)
            continue

        for command in _build_commands(tool, target, args.check):
            logger.info("Running: %s", " ".join(command))
            result = subprocess.run(command, capture_output=True, text=True, check=False)
            if result.stdout.strip():
                print(result.stdout.strip())
            if result.stderr.strip():
                print(result.stderr.strip(), file=sys.stderr)
            if result.returncode != 0:
                failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
