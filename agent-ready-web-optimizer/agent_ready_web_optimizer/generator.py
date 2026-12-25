"""Generate llms.txt, llms-full.txt, and Schema.org JSON-LD from page content."""

from __future__ import annotations

import re
from html import unescape
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from agent_ready_web_optimizer.models import GeneratedArtifacts, GenerateRequestMeta

SCRIPT_STYLE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.I | re.S)
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


def generate_artifacts(
    html: str,
    meta: GenerateRequestMeta | dict[str, Any] | None = None,
) -> GeneratedArtifacts:
    """Build agent-discovery files from HTML + optional metadata."""
    info = (
        meta
        if isinstance(meta, GenerateRequestMeta)
        else GenerateRequestMeta.model_validate(meta or {})
    )
    soup = BeautifulSoup(html or "", "lxml")
    title = _page_title(soup) or info.site_name
    description = info.description or _meta_description(soup) or _first_paragraph(soup)
    links = _collect_links(soup, info.site_url)
    sections = _collect_sections(soup)

    llms_txt = _build_llms_txt(title, description, info, links)
    llms_full = _build_llms_full(title, description, info, sections, links)
    json_ld = _build_json_ld(title, description, info)

    notes = [
        "llms.txt follows the common # title / > summary / ## section / - [label](url) pattern.",
        "llms-full.txt is a Markdown digest of headings and paragraphs from the provided HTML.",
        "JSON-LD uses Schema.org Organization + WebSite. Review before deploying.",
        "Example / fixture content only — not a real client site.",
    ]
    if info.optional_sections:
        notes.append(f"Optional sections requested: {', '.join(info.optional_sections)}.")
    return GeneratedArtifacts(
        llms_txt=llms_txt,
        llms_full_txt=llms_full,
        json_ld=json_ld,
        notes=notes,
    )


def _page_title(soup: BeautifulSoup) -> str:
    if soup.title and soup.title.string:
        return WS_RE.sub(" ", soup.title.string).strip()
    h1 = soup.find("h1")
    if h1:
        return h1.get_text(" ", strip=True)
    return ""


def _meta_description(soup: BeautifulSoup) -> str:
    tag = soup.find("meta", attrs={"name": "description"})
    if tag and tag.get("content"):
        return tag["content"].strip()
    og = soup.find("meta", attrs={"property": "og:description"})
    if og and og.get("content"):
        return og["content"].strip()
    return ""


def _first_paragraph(soup: BeautifulSoup) -> str:
    for p in soup.find_all("p"):
        text = p.get_text(" ", strip=True)
        if len(text) >= 40:
            return text
    return "A short description of this site for AI agents."


def _collect_links(soup: BeautifulSoup, base_url: str) -> list[tuple[str, str]]:
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith("#") or href.lower().startswith("javascript:"):
            continue
        label = a.get_text(" ", strip=True) or href
        abs_url = urljoin(base_url.rstrip("/") + "/", href)
        if abs_url in seen:
            continue
        seen.add(abs_url)
        out.append((label, abs_url))
        if len(out) >= 12:
            break
    return out


def _collect_sections(soup: BeautifulSoup) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    for heading in soup.find_all(("h1", "h2", "h3")):
        title = heading.get_text(" ", strip=True)
        bits: list[str] = []
        for sibling in heading.find_next_siblings():
            if sibling.name in ("h1", "h2", "h3"):
                break
            if sibling.name == "p":
                text = sibling.get_text(" ", strip=True)
                if text:
                    bits.append(text)
            if len(bits) >= 3:
                break
        body = " ".join(bits).strip()
        if title:
            sections.append((title, body))
        if len(sections) >= 10:
            break
    return sections


def _build_llms_txt(
    title: str,
    description: str,
    info: GenerateRequestMeta,
    links: list[tuple[str, str]],
) -> str:
    lines = [
        f"# {title}",
        "",
        f"> {description}",
        "",
        "## About",
        "",
        f"- [Home]({info.site_url})",
        f"- Contact: {info.contact_email}",
        "",
        "## Key pages",
        "",
    ]
    if links:
        for label, url in links[:8]:
            lines.append(f"- [{label}]({url})")
    else:
        lines.append(f"- [Home]({info.site_url})")
    for section in info.optional_sections:
        lines.extend(["", f"## {section}", "", f"- See site documentation for {section}."])
    lines.append("")
    return "\n".join(lines)


def _build_llms_full(
    title: str,
    description: str,
    info: GenerateRequestMeta,
    sections: list[tuple[str, str]],
    links: list[tuple[str, str]],
) -> str:
    lines = [
        f"# {title}",
        "",
        description,
        "",
        f"Site: {info.site_url}",
        f"Contact: {info.contact_email}",
        "",
        "## Contents",
        "",
    ]
    if sections:
        for heading, body in sections:
            lines.append(f"### {heading}")
            lines.append("")
            lines.append(body or "_No paragraph text under this heading._")
            lines.append("")
    else:
        lines.append("### Summary")
        lines.append("")
        lines.append(description)
        lines.append("")
    if links:
        lines.extend(["## Links", ""])
        for label, url in links:
            lines.append(f"- [{label}]({url})")
        lines.append("")
    return "\n".join(lines)


def _build_json_ld(title: str, description: str, info: GenerateRequestMeta) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Organization",
                "name": info.site_name or title,
                "url": info.site_url,
                "email": info.contact_email,
                "description": description,
            },
            {
                "@type": "WebSite",
                "name": title,
                "url": info.site_url,
                "description": description,
                "publisher": {"@type": "Organization", "name": info.site_name or title},
            },
        ],
    }


def _html_to_plain(html: str) -> str:
    stripped = SCRIPT_STYLE.sub("", html or "")
    return WS_RE.sub(" ", unescape(TAG_RE.sub(" ", stripped))).strip()
