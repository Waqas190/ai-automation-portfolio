#!/usr/bin/env python3
"""Capture portfolio README screenshots from the two interactive FastAPI apps.

Requires both apps running locally:
  - agent-ready-web-optimizer on http://127.0.0.1:8100/
  - multi-agent-lead-researcher on http://127.0.0.1:8110/

  pip install playwright
  playwright install chromium
  python scripts/capture_portfolio_screenshots.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "screenshots"
VIEWPORT = {"width": 1280, "height": 800}


def main() -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Install playwright first: pip install playwright", file=sys.stderr)
        sys.exit(1)

    OUT.mkdir(parents=True, exist_ok=True)
    chrome = os.environ.get("CHROME_PATH", "/usr/local/bin/google-chrome")
    launch_kwargs: dict = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
    if Path(chrome).exists():
        launch_kwargs["executable_path"] = chrome

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(**launch_kwargs)
        page = browser.new_page(viewport=VIEWPORT, device_scale_factor=2)

        # --- 1) Website readiness: dental score + generated files ---
        page.goto("http://127.0.0.1:8100/", wait_until="networkidle")
        page.get_by_role("button", name="1-click: Dental clinic").click()
        page.wait_for_timeout(400)
        page.get_by_role("button", name="Run readiness audit").click()
        page.wait_for_function(
            "() => { const el = document.getElementById('score-value'); return el && el.textContent && el.textContent !== '—'; }"
        )
        page.get_by_role("button", name="Generate artifacts").click()
        page.get_by_role("button", name="Use dental sample").click()
        page.wait_for_function(
            "() => (document.getElementById('out-llms')?.textContent || '').length > 20"
        )
        # Stack the real Audit (score) and Generate (files) panels for one
        # clean portfolio frame — no invented UI, just both results visible.
        page.set_viewport_size({"width": 1280, "height": 1400})
        page.evaluate(
            """() => {
              document.querySelectorAll('.tabs').forEach((el) => { el.style.display = 'none'; });
              const audit = document.getElementById('tab-audit');
              const gen = document.getElementById('tab-generate');
              audit.classList.add('active');
              gen.classList.add('active');
              audit.style.display = 'block';
              gen.style.display = 'block';
              gen.style.marginTop = '1rem';
              // Collapse the long paste fields so the score stays in frame.
              ['html', 'robots', 'llms', 'llms-full', 'sitemap'].forEach((id) => {
                const el = document.getElementById(id);
                if (el) el.style.display = 'none';
                const label = document.querySelector('label[for="' + id + '"]');
                if (label) label.style.display = 'none';
              });
              // Keep artifact previews short enough to read in 1280×800 crop.
              document.querySelectorAll('pre.out').forEach((pre) => {
                pre.style.maxHeight = '120px';
              });
              window.scrollTo(0, 0);
            }"""
        )
        page.wait_for_timeout(400)
        page.evaluate("document.activeElement && document.activeElement.blur()")
        # Crop to the standard 1280×800 portfolio size from the top of the page.
        page.set_viewport_size(VIEWPORT)
        page.wait_for_timeout(150)
        page.screenshot(
            path=str(OUT / "website-readiness-checker.png"),
            full_page=False,
        )

        # --- 2) Permission safety: allow booking, block cancel/refund ---
        page.goto("http://127.0.0.1:8100/", wait_until="networkidle")
        page.get_by_role("button", name="Agent Dual Interface").click()
        page.wait_for_timeout(200)
        page.select_option("#agent-token", "agent_booking_writer")
        page.select_option("#agent-action", "create_booking")
        page.fill(
            "#agent-params",
            '{\n  "slot_id": "slot_tue_0900",\n  "guest_name": "Alex Example",\n  "guest_email": "alex@example.com"\n}',
        )
        page.get_by_role("button", name="Execute as agent").click()
        page.wait_for_function(
            "() => (document.getElementById('agent-status')?.textContent || '').includes('200')"
        )
        page.select_option("#agent-action", "cancel_booking")
        page.fill("#agent-params", '{\n  "booking_id": "bk_demo"\n}')
        page.get_by_role("button", name="Execute as agent").click()
        page.wait_for_function(
            "() => (document.getElementById('agent-status')?.textContent || '').includes('403')"
        )
        page.select_option("#agent-action", "issue_refund")
        page.fill(
            "#agent-params",
            '{\n  "booking_id": "bk_demo",\n  "amount": 40\n}',
        )
        page.get_by_role("button", name="Execute as agent").click()
        page.wait_for_function(
            "() => (document.getElementById('prov-body')?.innerText || '').includes('forbidden')"
        )
        page.wait_for_timeout(250)
        page.evaluate("document.activeElement && document.activeElement.blur()")
        page.screenshot(
            path=str(OUT / "website-permission-safety.png"),
            full_page=False,
        )

        # --- 3) Lead research: draft awaiting human review ---
        page.goto("http://127.0.0.1:8110/", wait_until="networkidle")
        page.wait_for_function(
            "() => document.querySelectorAll('#lead option').length > 0"
        )
        options = page.eval_on_selector_all(
            "#lead option",
            "els => els.map(e => ({value: e.value, text: e.textContent}))",
        )
        dental = next(
            (
                o
                for o in options
                if "dental" in (o["text"] or "").lower() or "dental" in (o["value"] or "").lower()
            ),
            options[0] if options else None,
        )
        if dental:
            page.select_option("#lead", dental["value"])
        page.get_by_role("button", name="Run Research → Qualify → Draft").click()
        page.wait_for_function(
            "() => (document.getElementById('draft')?.value || '').length > 20"
        )
        page.wait_for_function(
            "() => (document.getElementById('b-status')?.textContent || '').includes('pending')"
        )
        page.wait_for_timeout(300)
        page.evaluate("document.activeElement && document.activeElement.blur()")
        page.screenshot(
            path=str(OUT / "lead-research-draft.png"),
            full_page=False,
        )

        # --- 4) Lead research: human approved, no auto-send ---
        page.get_by_role("button", name="Approve (no auto-send)").click()
        page.wait_for_function(
            "() => (document.getElementById('b-status')?.textContent || '').includes('approved')"
        )
        page.wait_for_timeout(300)
        page.evaluate("document.activeElement && document.activeElement.blur()")
        page.screenshot(
            path=str(OUT / "lead-research-approved.png"),
            full_page=False,
        )

        browser.close()

    for name in (
        "website-readiness-checker.png",
        "website-permission-safety.png",
        "lead-research-draft.png",
        "lead-research-approved.png",
    ):
        path = OUT / name
        print(f"Wrote {path} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
