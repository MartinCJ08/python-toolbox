"""Simple TCP port scanner."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import socket
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.logger import get_logger, setup_logging


def _scan_port(host: str, port: int, timeout: float) -> tuple[int, bool]:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
    return port, result == 0


def _service_name(port: int) -> str:
    try:
        return socket.getservbyport(port, "tcp")
    except OSError:
        return "unknown"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scan TCP ports on a host.")
    parser.add_argument("host", help="Target host or IP.")
    parser.add_argument("--start", type=int, default=1, help="Start port (default: 1).")
    parser.add_argument("--end", type=int, default=1024, help="End port (default: 1024).")
    parser.add_argument("--timeout", type=float, default=0.4, help="Socket timeout in seconds.")
    parser.add_argument("--workers", type=int, default=100, help="Concurrent workers.")
    parser.add_argument("--show-closed", action="store_true", help="Print closed ports too.")
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    if args.start < 1 or args.end > 65535 or args.start > args.end:
        logger.error("Invalid port range. Expected 1 <= start <= end <= 65535.")
        return 1

    ports = list(range(args.start, args.end + 1))
    open_ports: list[int] = []
    closed_ports: list[int] = []

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        futures = [executor.submit(_scan_port, args.host, port, args.timeout) for port in ports]
        for future in as_completed(futures):
            port, is_open = future.result()
            if is_open:
                open_ports.append(port)
            else:
                closed_ports.append(port)

    open_ports.sort()
    closed_ports.sort()

    for port in open_ports:
        print(f"[OPEN]   {port:>5} ({_service_name(port)})")
    if args.show_closed:
        for port in closed_ports:
            print(f"[CLOSED] {port:>5}")

    logger.info("Scan finished for %s", args.host)
    logger.info("Open ports: %d", len(open_ports))
    logger.info("Closed ports: %d", len(closed_ports))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
