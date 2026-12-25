"""Optional live URL fetch. Tests never call this; CLI/API use it only when asked."""

from __future__ import annotations

from typing import Any
from urllib.parse import urljoin, urlparse

import httpx

from agent_ready_web_optimizer.models import AuditInput

DEFAULT_TIMEOUT = 15.0


def fetch_audit_input(url: str, *, timeout: float = DEFAULT_TIMEOUT) -> AuditInput:
    """Fetch HTML and common agent-discovery files from a live origin."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http(s) URLs are supported.")
    origin = f"{parsed.scheme}://{parsed.netloc}"
    with httpx.Client(follow_redirects=True, timeout=timeout) as client:
        html = _get_text(client, url)
        robots = _get_text(client, urljoin(origin + "/", "robots.txt"), optional=True)
        llms = _get_text(client, urljoin(origin + "/", "llms.txt"), optional=True)
        llms_full = _get_text(client, urljoin(origin + "/", "llms-full.txt"), optional=True)
        sitemap = _get_text(client, urljoin(origin + "/", "sitemap.xml"), optional=True)
    return AuditInput(
        html=html,
        robots_txt=robots,
        llms_txt=llms,
        llms_full_txt=llms_full,
        sitemap_xml=sitemap,
        url=url,
        base_url=origin,
    )


def _get_text(client: httpx.Client, url: str, *, optional: bool = False) -> str:
    try:
        response = client.get(url)
    except httpx.HTTPError:
        if optional:
            return ""
        raise
    if response.status_code >= 400:
        if optional:
            return ""
        raise httpx.HTTPStatusError(
            f"GET {url} failed with {response.status_code}",
            request=response.request,
            response=response,
        )
    return response.text


def fixture_payload(name: str, fixtures_root: Any) -> AuditInput:
    """Load an offline fixture folder into an AuditInput."""
    from pathlib import Path

    root = Path(fixtures_root) / name
    def read(filename: str) -> str:
        path = root / filename
        return path.read_text(encoding="utf-8") if path.is_file() else ""

    return AuditInput(
        html=read("index.html"),
        robots_txt=read("robots.txt"),
        llms_txt=read("llms.txt"),
        llms_full_txt=read("llms-full.txt"),
        sitemap_xml=read("sitemap.xml"),
        url=f"https://example.com/{name}/",
        base_url="https://example.com",
    )
