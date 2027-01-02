#!/usr/bin/env python3
"""Static + optional Playwright checks for the GitHub Pages portfolio under docs/."""

from __future__ import annotations

import argparse
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


class LinkCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []
        self.srcs: list[str] = []
        self.has_favicon = False
        self.has_viewport = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = {k: (v or "") for k, v in attrs}
        if tag == "a" and ad.get("href"):
            self.hrefs.append(ad["href"])
        if tag in {"img", "script", "source"} and ad.get("src"):
            self.srcs.append(ad["src"])
        if tag == "link":
            href = ad.get("href", "")
            rel = ad.get("rel", "")
            if href:
                self.hrefs.append(href)
            if "icon" in rel:
                self.has_favicon = True
        if tag == "meta" and ad.get("name", "").lower() == "viewport":
            self.has_viewport = True


def is_external(url: str) -> bool:
    return bool(re.match(r"^(https?:|mailto:|tel:|data:|#)", url, re.I))


def resolve_local(page: Path, url: str) -> Path | None:
    parsed = urlparse(url)
    if parsed.scheme or parsed.netloc:
        return None
    path = unquote(parsed.path or "")
    if not path or path.startswith("#"):
        return None
    target = (page.parent / path).resolve()
    try:
        target.relative_to(DOCS.resolve())
    except ValueError:
        # Allow project-relative favicon paths from mirrored demos outside docs
        if not target.exists():
            return target
    if target.is_dir():
        index = target / "index.html"
        return index if index.exists() else target
    return target


def check_static() -> list[str]:
    errors: list[str] = []
    pages = sorted(DOCS.rglob("*.html"))
    if not pages:
        return ["No HTML pages found under docs/"]

    absolute_back = re.compile(
        r'href="https://waqas190\.github\.io/ai-automation-portfolio/?("'
        r"|/)"
    )

    for page in pages:
        text = page.read_text(encoding="utf-8")
        rel = page.relative_to(ROOT).as_posix()

        if 'class="back"' in text and absolute_back.search(text):
            errors.append(f"{rel}: absolute GitHub Pages back-link; use a relative path")

        parser = LinkCollector()
        parser.feed(text)
        if not parser.has_viewport:
            errors.append(f"{rel}: missing viewport meta")
        if page.parent == DOCS or "demos" in page.parts:
            if not parser.has_favicon and page.name == "index.html":
                # Every published index should declare a favicon
                errors.append(f"{rel}: missing favicon link")

        for url in parser.hrefs + parser.srcs:
            if is_external(url) or url.startswith("?") or url.startswith("#"):
                continue
            target = resolve_local(page, url)
            if target is None:
                continue
            if not target.exists():
                errors.append(f"{rel}: broken local asset/link -> {url}")

    # Dual-copy sync for flagship demos
    for name in (
        "lead-to-crm-engine",
        "invoice-pdf-extractor",
        "ai-receptionist",
        "bilingual-enquiry-assistant",
        "lead-followup-automation",
    ):
        docs_dir = DOCS / "demos" / name
        proj_dir = ROOT / name / "demo"
        if not docs_dir.exists() or not proj_dir.exists():
            continue
        for fname in ("app.js", "styles.css"):
            a = docs_dir / fname
            b = proj_dir / fname
            if a.exists() and b.exists() and a.read_bytes() != b.read_bytes():
                errors.append(f"demo drift: {a.relative_to(ROOT)} != {b.relative_to(ROOT)}")

    return errors


def check_playwright(base_url: str, widths: list[int]) -> list[str]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ["playwright is not installed (pip install playwright && playwright install chromium)"]

    errors: list[str] = []
    paths = [
        "/",
        "/demos/lead-to-crm-engine/",
        "/demos/invoice-pdf-extractor/",
        "/demos/ai-receptionist/",
        "/demos/bilingual-enquiry-assistant/",
        "/demos/lead-followup-automation/",
        "/demos/agent-ready-web-optimizer/",
        "/demos/multi-agent-lead-researcher/",
        "/demos/whatsapp-ai-booking-agent/",
        "/demos/n8n-lead-workflow/",
        "/demos/docs-rag-chatbot/",
        "/demos/sheets-crm-mcp/",
        "/demos/python-web-scraper/",
    ]

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width in widths:
            page = browser.new_page(viewport={"width": width, "height": 900})
            for path in paths:
                url = base_url.rstrip("/") + path
                response = page.goto(url, wait_until="domcontentloaded", timeout=30000)
                if response is not None and response.status >= 400:
                    errors.append(f"{url} @ {width}px: HTTP {response.status}")
                    continue
                page.wait_for_timeout(250)
                metrics = page.evaluate(
                    """() => {
                      const doc = document.documentElement;
                      const body = document.body;
                      const scrollWidth = Math.max(doc.scrollWidth, body ? body.scrollWidth : 0);
                      const clientWidth = doc.clientWidth;
                      const overflow = scrollWidth - clientWidth;
                      const sticky = document.querySelector('.top, .site-header');
                      const stickyH = sticky ? sticky.getBoundingClientRect().height : 0;
                      return { overflow, stickyH, title: document.title };
                    }"""
                )
                if metrics["overflow"] > 2:
                    errors.append(
                        f"{url} @ {width}px: horizontal overflow {metrics['overflow']}px"
                    )
                if width <= 430 and metrics["stickyH"] > 110:
                    errors.append(
                        f"{url} @ {width}px: sticky header too tall ({metrics['stickyH']:.0f}px)"
                    )
                # Invoice empty panels must stay hidden until extract
                if path.endswith("/invoice-pdf-extractor/"):
                    visible = page.evaluate(
                        """() => {
                          const ws = document.getElementById('workspace');
                          if (!ws) return false;
                          const style = window.getComputedStyle(ws);
                          return style.display !== 'none' && style.visibility !== 'hidden';
                        }"""
                    )
                    if visible:
                        errors.append(
                            f"{url} @ {width}px: invoice workspace visible before extract"
                        )
            page.close()
        browser.close()
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="", help="Serve docs/ and run Playwright checks")
    parser.add_argument(
        "--widths",
        default="360,390,414,1280",
        help="Comma-separated viewport widths for Playwright",
    )
    args = parser.parse_args()

    errors = check_static()
    if args.base_url:
        widths = [int(w.strip()) for w in args.widths.split(",") if w.strip()]
        errors.extend(check_playwright(args.base_url, widths))

    if errors:
        print(f"Portfolio UI check failed ({len(errors)} issue(s)):")
        for err in errors:
            print(f" - {err}")
        return 1

    print("Portfolio UI check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
