"""Save a portfolio screenshot of the chat widget. Optional; not used by the tests.

    pip install playwright
    python run.py
    python scripts/capture_screenshot.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "screenshot.png"


def main() -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Install playwright first: pip install playwright", file=sys.stderr)
        sys.exit(1)
    url = os.environ.get("CHAT_URL", "http://127.0.0.1:8080/")
    chrome = os.environ.get("CHROME_PATH", "/usr/local/bin/google-chrome")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=chrome,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        page = browser.new_page(viewport={"width": 1120, "height": 740}, device_scale_factor=2)
        page.goto(url, wait_until="networkidle")
        page.get_by_role("button", name="Is Hearth Clear food safe?").click()
        page.wait_for_selector(".citations .file")
        page.evaluate("document.activeElement && document.activeElement.blur()")
        page.screenshot(path=str(OUTPUT), full_page=False)
        browser.close()
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
