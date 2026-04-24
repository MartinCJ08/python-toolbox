"""Display top running processes by CPU or memory."""

from __future__ import annotations

import argparse
import csv
import io
import os
import subprocess
import sys
import time
from typing import Any

if __package__ in {None, ""}:
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.logger import get_logger, setup_logging

try:
    import psutil  # type: ignore
except ImportError:  # pragma: no cover
    psutil = None


def _collect_with_psutil(sort_by: str, top: int) -> list[dict[str, Any]]:
    assert psutil is not None

    # Prime CPU counters before reading final values.
    for process in psutil.process_iter(attrs=[]):
        try:
            process.cpu_percent(interval=None)
        except Exception:
            continue
    time.sleep(0.15)

    rows: list[dict[str, Any]] = []
    for process in psutil.process_iter(attrs=["pid", "name", "memory_percent"]):
        try:
            cpu = process.cpu_percent(interval=None)
            memory_percent = process.info.get("memory_percent") or 0.0
            memory_mb = process.memory_info().rss / (1024 * 1024)
            rows.append(
                {
                    "pid": process.info["pid"],
                    "name": process.info["name"] or "<unknown>",
                    "cpu": float(cpu),
                    "memory_percent": float(memory_percent),
                    "memory_mb": float(memory_mb),
                }
            )
        except Exception:
            continue

    key = "cpu" if sort_by == "cpu" else "memory_percent"
    rows.sort(key=lambda item: item[key], reverse=True)
    return rows[:top]


def _collect_with_powershell(sort_by: str, top: int) -> list[dict[str, Any]]:
    sort_key = "CPU" if sort_by == "cpu" else "MemoryMB"
    command = (
        "Get-Process | "
        "Select-Object Name,Id,CPU,@{Name='MemoryMB';Expression={[math]::Round($_.WorkingSet64/1MB,2)}} | "
        f"Sort-Object {sort_key} -Descending | "
        f"Select-Object -First {top} | "
        "ConvertTo-Csv -NoTypeInformation"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", command],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "PowerShell command failed")

    rows: list[dict[str, Any]] = []
    reader = csv.DictReader(io.StringIO(result.stdout))
    for row in reader:
        rows.append(
            {
                "pid": int(row.get("Id", "0") or 0),
                "name": row.get("Name", "<unknown>"),
                "cpu": float(row.get("CPU", "0") or 0),
                "memory_percent": 0.0,
                "memory_mb": float(row.get("MemoryMB", "0") or 0),
            }
        )
    return rows


def _collect_with_ps(sort_by: str, top: int) -> list[dict[str, Any]]:
    sort_token = "-pcpu" if sort_by == "cpu" else "-pmem"
    result = subprocess.run(
        ["ps", "-eo", "pid,pcpu,pmem,comm", f"--sort={sort_token}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "ps command failed")

    rows: list[dict[str, Any]] = []
    for line in result.stdout.splitlines()[1 : top + 1]:
        parts = line.strip().split(maxsplit=3)
        if len(parts) < 4:
            continue
        pid, cpu, mem, name = parts
        rows.append(
            {
                "pid": int(pid),
                "name": name,
                "cpu": float(cpu),
                "memory_percent": float(mem),
                "memory_mb": 0.0,
            }
        )
    return rows


def collect_processes(sort_by: str, top: int) -> list[dict[str, Any]]:
    if psutil is not None:
        return _collect_with_psutil(sort_by, top)
    if os.name == "nt":
        return _collect_with_powershell(sort_by, top)
    return _collect_with_ps(sort_by, top)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Show top running processes.")
    parser.add_argument("--top", type=int, default=10, help="Number of processes to display.")
    parser.add_argument("--sort", choices=("cpu", "memory"), default="cpu", help="Sort criterion.")
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    try:
        rows = collect_processes(sort_by=args.sort, top=max(1, args.top))
    except Exception as exc:
        logger.error("Unable to read process data: %s", exc)
        return 1

    if not rows:
        logger.warning("No process information available.")
        return 0

    print(f"{'PID':>7}  {'CPU%':>8}  {'MEM%':>8}  {'MEM_MB':>10}  NAME")
    for item in rows:
        print(
            f"{item['pid']:>7}  "
            f"{item['cpu']:>8.2f}  "
            f"{item['memory_percent']:>8.2f}  "
            f"{item['memory_mb']:>10.2f}  "
            f"{item['name']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
