"""Small helper CLI for common git operations."""

from __future__ import annotations

import argparse
import subprocess
import sys
from typing import Sequence

from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.logger import get_logger, setup_logging


def run_git(args: Sequence[str], *, capture: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        capture_output=capture,
        text=True,
        check=False,
    )


def require_repo(logger) -> bool:
    result = run_git(["rev-parse", "--is-inside-work-tree"])
    if result.returncode != 0:
        logger.error("Current directory is not inside a git repository.")
        return False
    return True


def current_branch() -> str | None:
    result = run_git(["rev-parse", "--abbrev-ref", "HEAD"])
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run common git tasks.")
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("status", help="Show git status.")
    subparsers.add_parser("branches", help="List local branches.")
    subparsers.add_parser("root", help="Show repository root.")

    last = subparsers.add_parser("last", help="Show recent commits.")
    last.add_argument("--count", type=int, default=5, help="Number of commits.")

    changed = subparsers.add_parser("changed", help="List changed files.")
    changed.add_argument("--staged", action="store_true", help="Show staged files instead of unstaged.")

    commit = subparsers.add_parser("commit", help="Create commit with message.")
    commit.add_argument("-m", "--message", required=True, help="Commit message.")
    commit.add_argument("--all", action="store_true", help="Use git commit -a.")

    pull = subparsers.add_parser("pull", help="Run git pull.")
    pull.add_argument("--remote", default="origin", help="Remote name (default: origin).")
    pull.add_argument("--branch", default=None, help="Branch name (default: current branch).")

    push = subparsers.add_parser("push", help="Run git push.")
    push.add_argument("--remote", default="origin", help="Remote name (default: origin).")
    push.add_argument("--branch", default=None, help="Branch name (default: current branch).")

    return parser.parse_args(argv)


def _print_result(result: subprocess.CompletedProcess[str]) -> int:
    if result.stdout.strip():
        print(result.stdout.strip())
    if result.stderr.strip():
        print(result.stderr.strip(), file=sys.stderr)
    return result.returncode


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    if not require_repo(logger):
        return 1

    if args.command == "status":
        return _print_result(run_git(["status", "--short", "--branch"]))

    if args.command == "branches":
        return _print_result(run_git(["branch"]))

    if args.command == "root":
        return _print_result(run_git(["rev-parse", "--show-toplevel"]))

    if args.command == "last":
        return _print_result(run_git(["log", f"-{max(1, args.count)}", "--oneline"]))

    if args.command == "changed":
        command = ["diff", "--name-only", "--cached" if args.staged else ""]
        command = [part for part in command if part]
        return _print_result(run_git(command))

    if args.command == "commit":
        command = ["commit", "-m", args.message]
        if args.all:
            command.insert(1, "-a")
        return _print_result(run_git(command))

    if args.command in {"pull", "push"}:
        branch = args.branch or current_branch()
        if not branch:
            logger.error("Unable to determine current branch. Set --branch explicitly.")
            return 1
        return _print_result(run_git([args.command, args.remote, branch], capture=True))

    logger.error("Unsupported command: %s", args.command)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
