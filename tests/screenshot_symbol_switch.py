"""Browser regression for changing the selected stock without losing replay date."""
from pathlib import Path
import json
import os

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs/ui/symbol_switch_vpb.png"
REPORT = ROOT / "outputs/ui/symbol_switch_checks.json"


def main():
    port = os.environ.get("LIQUIDITYGUARD_TEST_PORT", "8505")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1672, "height": 941})
        page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle", timeout=90_000)
        page.locator(".lg-task-hero").wait_for(timeout=60_000)
        page.locator(".st-key-lg_card_watchlist").wait_for(timeout=90_000)
        page.locator(".st-key-watch_VPB button").click(timeout=90_000)
        page.locator(".lg-mode-banner").filter(has_text="VPB").wait_for(timeout=90_000)
        page.wait_for_timeout(1_000)
        exceptions = page.locator('[data-testid="stException"]').all_inner_texts()
        body = page.locator("body").inner_text()
        report = {
            "selected_symbol": "VPB",
            "symbol_context_visible": "VPB · REPLAY" in body,
            "quote_context_visible": "SSI FastConnect · WS OFFLINE · VPB" in body,
            "key_error_visible": "KeyError" in body,
            "streamlit_exceptions": exceptions,
        }
        page.screenshot(path=str(OUTPUT), full_page=True)
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        assert report["symbol_context_visible"]
        assert report["quote_context_visible"]
        assert not report["key_error_visible"]
        assert not exceptions
        browser.close()


if __name__ == "__main__":
    main()
