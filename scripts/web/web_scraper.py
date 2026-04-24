"""Fetch a web page and extract title, text, and links."""

from __future__ import annotations

import argparse
from html.parser import HTMLParser
from pathlib import Path
import sys
from typing import Any
import urllib.parse
import urllib.request

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.file_utils import write_json
from core.logger import get_logger, setup_logging


class HTMLContentExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_title = False
        self.skip_text = False
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_name = tag.lower()
        if tag_name == "title":
            self.in_title = True
        elif tag_name in {"script", "style", "noscript"}:
            self.skip_text = True
        elif tag_name == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)

    def handle_endtag(self, tag: str) -> None:
        tag_name = tag.lower()
        if tag_name == "title":
            self.in_title = False
        elif tag_name in {"script", "style", "noscript"}:
            self.skip_text = False

    def handle_data(self, data: str) -> None:
        cleaned = data.strip()
        if not cleaned:
            return
        if self.in_title:
            self.title_parts.append(cleaned)
        elif not self.skip_text:
            self.text_parts.append(cleaned)

    @property
    def title(self) -> str:
        return " ".join(self.title_parts).strip()

    @property
    def text(self) -> str:
        return " ".join(self.text_parts).strip()


def _fetch_url(url: str, timeout: float, user_agent: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        content = response.read()
    return content.decode(charset, errors="replace")


def scrape_page(url: str, timeout: float, user_agent: str, max_links: int) -> dict[str, Any]:
    html = _fetch_url(url, timeout=timeout, user_agent=user_agent)
    parser = HTMLContentExtractor()
    parser.feed(html)
    parser.close()

    links = [urllib.parse.urljoin(url, link) for link in parser.links]
    deduped_links = list(dict.fromkeys(links))

    return {
        "url": url,
        "title": parser.title or None,
        "text_excerpt": parser.text[:2000],
        "link_count": len(deduped_links),
        "links": deduped_links[:max_links],
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape a web page and extract text/links.")
    parser.add_argument("url", help="Target URL.")
    parser.add_argument("--output", default=None, help="Optional JSON output path.")
    parser.add_argument("--timeout", type=float, default=10.0, help="HTTP timeout in seconds (default: 10).")
    parser.add_argument("--max-links", type=int, default=100, help="Maximum links to include in output.")
    parser.add_argument(
        "--user-agent",
        default="python-toolbox-web-scraper/1.0",
        help="User-Agent header.",
    )
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    try:
        data = scrape_page(args.url, timeout=args.timeout, user_agent=args.user_agent, max_links=args.max_links)
    except Exception as exc:
        logger.error("Failed to scrape %s: %s", args.url, exc)
        return 1

    logger.info("Title: %s", data["title"] or "<none>")
    logger.info("Links found: %d", data["link_count"])
    if data["text_excerpt"]:
        logger.info("Text excerpt: %s", data["text_excerpt"][:200])

    if args.output:
        output_path = Path(args.output).expanduser().resolve()
        write_json(output_path, data)
        logger.info("Saved output to %s", output_path)
    else:
        for key in ("url", "title", "link_count"):
            print(f"{key}: {data[key]}")
        if data["links"]:
            print("links:")
            for link in data["links"][:10]:
                print(f"  - {link}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
