"""Audit how well a website is optimised for AI agents and AI search (GEO/AEO)."""

from __future__ import annotations

import json
import re
from html import unescape
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from agent_ready_web_optimizer.models import (
    AuditInput,
    AuditReport,
    Finding,
    Severity,
)
from agent_ready_web_optimizer.scoring import (
    AI_CRAWLERS,
    CATEGORY_WEIGHTS,
    category_score_from_findings,
    grade_for_score,
    prioritize_fixes,
    weighted_total,
)

HEADING_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6")
SCRIPT_STYLE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.I | re.S)
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


def audit_site(payload: AuditInput | dict[str, Any]) -> AuditReport:
    """Run a fully deterministic audit from provided content (no network)."""
    data = payload if isinstance(payload, AuditInput) else AuditInput.model_validate(payload)
    categories = [
        _audit_llms(data),
        _audit_robots(data),
        _audit_structured_data(data),
        _audit_semantic_html(data),
        _audit_text_quality(data),
        _audit_discovery(data),
    ]
    score = weighted_total(categories)
    grade = grade_for_score(score)
    fixes = prioritize_fixes(categories)
    summary = (
        f"Agent-readiness score is {score}/100 ({grade}). "
        f"{len(fixes)} prioritized fix(es) listed below."
    )
    return AuditReport(
        score=score,
        grade=grade,
        summary=summary,
        categories=categories,
        prioritized_fixes=fixes,
        metadata={
            "base_url": data.base_url,
            "url": data.url,
            "crawlers_checked": list(AI_CRAWLERS),
            "weights": CATEGORY_WEIGHTS,
        },
    )


def _finding(
    category: str,
    code: str,
    title: str,
    detail: str,
    severity: Severity,
    possible: int,
    earned: int,
    fix: str = "",
) -> Finding:
    return Finding(
        category=category,
        code=code,
        title=title,
        detail=detail,
        severity=severity,
        points_possible=possible,
        points_earned=earned,
        fix=fix,
    )


def _audit_llms(data: AuditInput):
    findings: list[Finding] = []
    llms = (data.llms_txt or "").strip()
    llms_full = (data.llms_full_txt or "").strip()

    if llms:
        findings.append(
            _finding(
                "llms_txt",
                "llms_present",
                "llms.txt present",
                "An llms.txt body was provided for audit.",
                Severity.info,
                40,
                40,
            )
        )
        has_title = bool(re.search(r"(?m)^#\s+\S+", llms))
        has_link = "http" in llms.lower() or "](" in llms
        has_section = bool(re.search(r"(?m)^##\s+\S+", llms))
        structure_pts = (15 if has_title else 0) + (15 if has_link else 0) + (10 if has_section else 0)
        findings.append(
            _finding(
                "llms_txt",
                "llms_structure",
                "llms.txt structure",
                f"Title={'yes' if has_title else 'no'}, "
                f"links={'yes' if has_link else 'no'}, "
                f"sections={'yes' if has_section else 'no'}.",
                Severity.high if structure_pts < 40 else Severity.info,
                40,
                structure_pts,
                fix="Use a top-level # title, ## sections, and Markdown links to key pages.",
            )
        )
    else:
        findings.append(
            _finding(
                "llms_txt",
                "llms_missing",
                "llms.txt missing",
                "No /llms.txt content was provided.",
                Severity.critical,
                40,
                0,
                fix="Publish /llms.txt with a site title, short summary, and Markdown links.",
            )
        )
        findings.append(
            _finding(
                "llms_txt",
                "llms_structure",
                "llms.txt structure",
                "Cannot score structure without llms.txt.",
                Severity.high,
                40,
                0,
                fix="Add structured Markdown once llms.txt exists.",
            )
        )

    if llms_full:
        findings.append(
            _finding(
                "llms_txt",
                "llms_full_present",
                "llms-full.txt present",
                "An llms-full.txt Markdown digest was provided.",
                Severity.info,
                20,
                20,
            )
        )
    else:
        findings.append(
            _finding(
                "llms_txt",
                "llms_full_missing",
                "llms-full.txt missing",
                "No /llms-full.txt digest was provided.",
                Severity.medium,
                20,
                0,
                fix="Publish /llms-full.txt as a clean Markdown digest of primary pages.",
            )
        )

    return category_score_from_findings("llms_txt", findings)


def _audit_robots(data: AuditInput):
    findings: list[Finding] = []
    robots = data.robots_txt or ""
    if not robots.strip():
        findings.append(
            _finding(
                "robots_ai",
                "robots_missing",
                "robots.txt missing",
                "No robots.txt content was provided.",
                Severity.high,
                20,
                0,
                fix="Publish /robots.txt with explicit AI crawler policy.",
            )
        )
        for bot in AI_CRAWLERS:
            findings.append(
                _finding(
                    "robots_ai",
                    f"robots_{bot.lower().replace('-', '_')}",
                    f"{bot} not addressed",
                    f"No User-agent rule for {bot}.",
                    Severity.medium,
                    16,
                    0,
                    fix=f"Add a User-agent: {bot} block that Allow: or Disallow: intentionally.",
                )
            )
        return category_score_from_findings("robots_ai", findings)

    findings.append(
        _finding(
            "robots_ai",
            "robots_present",
            "robots.txt present",
            "robots.txt content was provided.",
            Severity.info,
            20,
            20,
        )
    )
    for bot in AI_CRAWLERS:
        mentioned = bool(re.search(rf"(?im)^\s*User-agent:\s*{re.escape(bot)}\s*$", robots))
        findings.append(
            _finding(
                "robots_ai",
                f"robots_{bot.lower().replace('-', '_')}",
                f"{bot} {'addressed' if mentioned else 'not addressed'}",
                f"{'Found' if mentioned else 'Missing'} User-agent rule for {bot}.",
                Severity.info if mentioned else Severity.medium,
                16,
                16 if mentioned else 0,
                fix=""
                if mentioned
                else f"Add an explicit User-agent: {bot} policy (Allow or Disallow).",
            )
        )
    return category_score_from_findings("robots_ai", findings)


def _audit_structured_data(data: AuditInput):
    findings: list[Finding] = []
    soup = BeautifulSoup(data.html or "", "lxml")
    blocks = soup.find_all("script", attrs={"type": "application/ld+json"})
    if not blocks:
        findings.append(
            _finding(
                "structured_data",
                "jsonld_missing",
                "JSON-LD missing",
                "No application/ld+json script tags found.",
                Severity.high,
                60,
                0,
                fix="Add Schema.org JSON-LD (Organization, WebSite, or Article) in <head>.",
            )
        )
        findings.append(
            _finding(
                "structured_data",
                "jsonld_valid",
                "JSON-LD validity",
                "No JSON-LD to validate.",
                Severity.medium,
                40,
                0,
                fix="Ensure JSON-LD parses and includes @context and @type.",
            )
        )
        return category_score_from_findings("structured_data", findings)

    findings.append(
        _finding(
            "structured_data",
            "jsonld_present",
            "JSON-LD present",
            f"Found {len(blocks)} JSON-LD block(s).",
            Severity.info,
            60,
            60,
        )
    )
    valid = 0
    for block in blocks:
        raw = block.string or block.get_text() or ""
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            continue
        nodes = parsed if isinstance(parsed, list) else [parsed]
        for node in nodes:
            if isinstance(node, dict) and node.get("@context") and node.get("@type"):
                valid += 1
    findings.append(
        _finding(
            "structured_data",
            "jsonld_valid",
            "JSON-LD validity",
            f"{valid} valid Schema.org node(s) with @context and @type.",
            Severity.info if valid else Severity.high,
            40,
            40 if valid else 0,
            fix="" if valid else "Fix JSON-LD so each node has @context and @type.",
        )
    )
    return category_score_from_findings("structured_data", findings)


def _audit_semantic_html(data: AuditInput):
    findings: list[Finding] = []
    soup = BeautifulSoup(data.html or "", "lxml")
    if not (data.html or "").strip():
        for code, title, pts in (
            ("main", "<main> landmark", 20),
            ("article", "<article> landmark", 15),
            ("h1", "Single clear <h1>", 20),
            ("hierarchy", "Heading hierarchy", 15),
            ("canonical", "Canonical link", 15),
            ("og", "Open Graph metadata", 15),
        ):
            findings.append(
                _finding(
                    "semantic_html",
                    f"sem_{code}",
                    title,
                    "No HTML provided.",
                    Severity.high,
                    pts,
                    0,
                    fix=f"Provide HTML that includes {title.lower()}.",
                )
            )
        return category_score_from_findings("semantic_html", findings)

    has_main = soup.find("main") is not None
    findings.append(
        _finding(
            "semantic_html",
            "sem_main",
            "<main> landmark",
            "Found <main>." if has_main else "Missing <main>.",
            Severity.info if has_main else Severity.high,
            20,
            20 if has_main else 0,
            fix="" if has_main else "Wrap primary content in a single <main> element.",
        )
    )

    has_article = soup.find("article") is not None
    findings.append(
        _finding(
            "semantic_html",
            "sem_article",
            "<article> landmark",
            "Found <article>." if has_article else "No <article> (optional but helpful).",
            Severity.info if has_article else Severity.low,
            15,
            15 if has_article else 5,
            fix="" if has_article else "Use <article> for self-contained page content.",
        )
    )

    h1s = soup.find_all("h1")
    h1_ok = len(h1s) == 1 and bool(h1s[0].get_text(strip=True))
    findings.append(
        _finding(
            "semantic_html",
            "sem_h1",
            "Single clear <h1>",
            f"Found {len(h1s)} <h1> element(s).",
            Severity.info if h1_ok else Severity.high,
            20,
            20 if h1_ok else (10 if h1s else 0),
            fix="" if h1_ok else "Use exactly one descriptive <h1> per page.",
        )
    )

    hierarchy_ok = _heading_hierarchy_ok(soup)
    findings.append(
        _finding(
            "semantic_html",
            "sem_hierarchy",
            "Heading hierarchy",
            "h1–h3 levels do not skip." if hierarchy_ok else "Heading levels skip or are disordered.",
            Severity.info if hierarchy_ok else Severity.medium,
            15,
            15 if hierarchy_ok else 5,
            fix="" if hierarchy_ok else "Keep heading levels sequential (h1 → h2 → h3).",
        )
    )

    canonical = soup.find("link", attrs={"rel": lambda v: v and "canonical" in v.lower()})
    findings.append(
        _finding(
            "semantic_html",
            "sem_canonical",
            "Canonical link",
            "Canonical present." if canonical else "Canonical link missing.",
            Severity.info if canonical else Severity.medium,
            15,
            15 if canonical else 0,
            fix="" if canonical else 'Add <link rel="canonical" href="...">.',
        )
    )

    og_title = soup.find("meta", attrs={"property": "og:title"})
    og_desc = soup.find("meta", attrs={"property": "og:description"})
    og_ok = bool(og_title and og_desc)
    findings.append(
        _finding(
            "semantic_html",
            "sem_og",
            "Open Graph metadata",
            "og:title and og:description present." if og_ok else "Open Graph incomplete.",
            Severity.info if og_ok else Severity.medium,
            15,
            15 if og_ok else (8 if og_title or og_desc else 0),
            fix="" if og_ok else "Add og:title and og:description meta tags.",
        )
    )
    return category_score_from_findings("semantic_html", findings)


def _heading_hierarchy_ok(soup: BeautifulSoup) -> bool:
    levels: list[int] = []
    for tag in soup.find_all(HEADING_TAGS):
        try:
            levels.append(int(tag.name[1]))
        except ValueError:
            continue
    if not levels:
        return False
    prev = levels[0]
    for level in levels[1:]:
        if level > prev + 1:
            return False
        prev = level
    return True


def _audit_text_quality(data: AuditInput):
    findings: list[Finding] = []
    html = data.html or ""
    if not html.strip():
        findings.extend(
            [
                _finding(
                    "text_quality",
                    "text_ratio",
                    "Text-to-HTML ratio",
                    "No HTML provided.",
                    Severity.high,
                    50,
                    0,
                    fix="Serve readable content with a healthy text-to-markup ratio.",
                ),
                _finding(
                    "text_quality",
                    "markdown_readability",
                    "Markdown readability",
                    "No HTML provided.",
                    Severity.medium,
                    50,
                    0,
                    fix="Prefer clear headings and paragraphs that convert cleanly to Markdown.",
                ),
            ]
        )
        return category_score_from_findings("text_quality", findings)

    stripped = SCRIPT_STYLE.sub("", html)
    text = WS_RE.sub(" ", unescape(TAG_RE.sub(" ", stripped))).strip()
    html_len = max(len(html), 1)
    ratio = len(text) / html_len
    # Reward roughly 0.25–0.75 text ratio; penalise extreme markup or empty pages.
    if ratio >= 0.25:
        ratio_pts = 50
    elif ratio >= 0.15:
        ratio_pts = 35
    elif ratio >= 0.08:
        ratio_pts = 20
    else:
        ratio_pts = 5
    findings.append(
        _finding(
            "text_quality",
            "text_ratio",
            "Text-to-HTML ratio",
            f"Visible text ratio ≈ {ratio:.2%} ({len(text)} chars text / {html_len} chars HTML).",
            Severity.info if ratio_pts >= 35 else Severity.medium,
            50,
            ratio_pts,
            fix=""
            if ratio_pts >= 35
            else "Reduce boilerplate markup and expose primary copy as readable text.",
        )
    )

    soup = BeautifulSoup(html, "lxml")
    paras = [p.get_text(" ", strip=True) for p in soup.find_all("p") if p.get_text(strip=True)]
    headings = [h.get_text(" ", strip=True) for h in soup.find_all(("h1", "h2", "h3"))]
    readable = len(paras) >= 2 and len(headings) >= 1 and len(text) >= 200
    findings.append(
        _finding(
            "text_quality",
            "markdown_readability",
            "Markdown readability",
            f"{len(headings)} heading(s), {len(paras)} paragraph(s), {len(text)} text chars.",
            Severity.info if readable else Severity.medium,
            50,
            50 if readable else (25 if headings or paras else 0),
            fix=""
            if readable
            else "Use clear h1–h3 headings and short paragraphs that convert to Markdown.",
        )
    )
    return category_score_from_findings("text_quality", findings)


def _audit_discovery(data: AuditInput):
    findings: list[Finding] = []
    soup = BeautifulSoup(data.html or "", "lxml")
    html_lower = (data.html or "").lower()
    base = data.base_url.rstrip("/") + "/"

    sitemap = (data.sitemap_xml or "").strip()
    sitemap_hint = "sitemap" in html_lower or bool(sitemap)
    findings.append(
        _finding(
            "discovery",
            "sitemap",
            "Sitemap discovery",
            "Sitemap signal found." if sitemap_hint else "No sitemap.xml or sitemap hint.",
            Severity.info if sitemap_hint else Severity.medium,
            30,
            30 if sitemap_hint else 0,
            fix="" if sitemap_hint else "Publish /sitemap.xml and reference it from robots.txt.",
        )
    )

    openapi_or_mcp = any(
        token in html_lower
        for token in ("openapi", "swagger", "/mcp", "mcp.json", "application/openapi")
    )
    findings.append(
        _finding(
            "discovery",
            "api_mcp",
            "OpenAPI / MCP links",
            "Machine API/MCP hint found." if openapi_or_mcp else "No OpenAPI or MCP discovery hint.",
            Severity.info if openapi_or_mcp else Severity.low,
            35,
            35 if openapi_or_mcp else 10,
            fix=""
            if openapi_or_mcp
            else "Expose OpenAPI, MCP endpoint, or link relation for agent tooling.",
        )
    )

    contact = False
    for a in soup.find_all("a", href=True):
        href = a["href"].lower()
        text = a.get_text(" ", strip=True).lower()
        if href.startswith("mailto:") or "contact" in href or "contact" in text:
            contact = True
            break
    if not contact:
        contact = bool(soup.find("form")) or "contact@" in html_lower or "mailto:" in html_lower
    findings.append(
        _finding(
            "discovery",
            "contact_action",
            "Contact / action endpoint",
            "Contact or form action found." if contact else "No clear contact/action endpoint.",
            Severity.info if contact else Severity.medium,
            35,
            35 if contact else 0,
            fix=""
            if contact
            else "Add a mailto link, /contact page, or form agents can cite as an action.",
        )
    )

    # Touch base_url so metadata stays coherent for URL-relative reports.
    _ = urljoin(base, "sitemap.xml")
    return category_score_from_findings("discovery", findings)
