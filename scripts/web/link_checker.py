"""Check HTTP status for URLs from arguments, file, or a page crawl."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
import sys
import urllib.error
import urllib.parse
import urllib.request

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.logger import get_logger, setup_logging


class _LinkExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        href = dict(attrs).get("href")
        if href:
            self.links.append(href)


@dataclass
class LinkResult:
    url: str
    status: int | None
    ok: bool
    error: str | None = None


def _load_urls_from_file(path: Path) -> list[str]:
    urls: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        candidate = line.strip()
        if not candidate or candidate.startswith("#"):
            continue
        urls.append(candidate)
    return urls


def _extract_urls_from_page(page_url: str, timeout: float, user_agent: str) -> list[str]:
    request = urllib.request.Request(page_url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        html = response.read().decode(charset, errors="replace")

    parser = _LinkExtractor()
    parser.feed(html)
    parser.close()
    return [urllib.parse.urljoin(page_url, link) for link in parser.links]


def _check_url(url: str, timeout: float, user_agent: str) -> LinkResult:
    headers = {"User-Agent": user_agent}
    try:
        request = urllib.request.Request(url, headers=headers, method="HEAD")
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
            return LinkResult(url=url, status=status, ok=200 <= status < 400)
    except urllib.error.HTTPError as exc:
        if exc.code == 405:
            try:
                request = urllib.request.Request(url, headers=headers, method="GET")
                with urllib.request.urlopen(request, timeout=timeout) as response:
                    status = response.status
                    return LinkResult(url=url, status=status, ok=200 <= status < 400)
            except Exception as inner_exc:
                return LinkResult(url=url, status=None, ok=False, error=str(inner_exc))
        return LinkResult(url=url, status=exc.code, ok=False, error=exc.reason or "HTTP error")
    except Exception as exc:
        return LinkResult(url=url, status=None, ok=False, error=str(exc))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check links for broken URLs.")
    parser.add_argument("urls", nargs="*", help="URLs to check directly.")
    parser.add_argument("--file", default=None, help="Text file with one URL per line.")
    parser.add_argument("--from-page", default=None, help="Extract links from this page before checking.")
    parser.add_argument("--timeout", type=float, default=8.0, help="HTTP timeout in seconds.")
    parser.add_argument("--workers", type=int, default=20, help="Number of concurrent workers.")
    parser.add_argument("--broken-only", action="store_true", help="Only print failing links.")
    parser.add_argument("--allow-fail", action="store_true", help="Always exit with code 0.")
    parser.add_argument("--user-agent", default="python-toolbox-link-checker/1.0", help="HTTP User-Agent.")
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    all_urls: list[str] = []
    all_urls.extend(args.urls)

    if args.file:
        file_path = Path(args.file).expanduser().resolve()
        if not file_path.exists():
            logger.error("URL file does not exist: %s", file_path)
            return 1
        all_urls.extend(_load_urls_from_file(file_path))

    if args.from_page:
        try:
            extracted = _extract_urls_from_page(args.from_page, args.timeout, args.user_agent)
        except Exception as exc:
            logger.error("Failed to extract links from page: %s", exc)
            return 1
        all_urls.extend(extracted)

    urls = sorted(dict.fromkeys(url for url in all_urls if url))
    if not urls:
        logger.error("No URLs provided. Use direct URLs, --file, or --from-page.")
        return 1

    results: list[LinkResult] = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        futures = {executor.submit(_check_url, url, args.timeout, args.user_agent): url for url in urls}
        for future in as_completed(futures):
            results.append(future.result())

    results.sort(key=lambda item: item.url)
    broken = 0
    for result in results:
        if not result.ok:
            broken += 1
        if args.broken_only and result.ok:
            continue
        if result.ok:
            print(f"[OK] {result.status} {result.url}")
        else:
            status_display = result.status if result.status is not None else "ERR"
            error_suffix = f" ({result.error})" if result.error else ""
            print(f"[FAIL] {status_display} {result.url}{error_suffix}")

    logger.info("Checked %d URL(s). Broken: %d", len(results), broken)
    if broken > 0 and not args.allow_fail:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
