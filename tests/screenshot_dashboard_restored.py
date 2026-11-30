"""Browser evidence for the restored seven-page dashboard."""
from pathlib import Path
import json
import os

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs/ui/dashboard_restored_live_replay.png"
REPORT = ROOT / "outputs/ui/dashboard_restored_checks.json"


def main():
    port = os.environ.get("LIQUIDITYGUARD_TEST_PORT", "8503")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1672, "height": 941}, device_scale_factor=1)
        page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle", timeout=90_000)
        page.locator(".lg-task-hero").wait_for(timeout=60_000)
        # Browser evidence covers responsive rendering. The explicit click,
        # snapshot lock and history mutation are asserted with AppTest because
        # it exposes Streamlit session state deterministically.
        page.locator(".js-plotly-plot").first.wait_for(timeout=60_000)
        page.wait_for_timeout(2_000)
        body = page.locator("body").inner_text()
        report = {
            "page": "Dashboard",
            "mode": "REPLAY",
            "navigation_buttons": page.locator(".st-key-lg_header button").count(),
            "pretrade_conclusion_visible": page.locator(".lg-decision-status").count() == 1,
            "data_trust_gate_visible": page.locator(".lg-trust-label").count() == 1,
            "scenario_hidden_before_explicit_check": page.locator(".st-key-lg_scenarios").count() == 0,
            "mascot_visible": page.locator(".lg-mascot").count() > 0,
            "synthetic_option_visible": "SYNTHETIC_TEST" in body,
            "streamlit_exceptions": page.locator('[data-testid="stException"]').all_inner_texts(),
            "plotly_charts": page.locator(".js-plotly-plot").count(),
            "horizontal_scroll": page.evaluate("document.documentElement.scrollWidth > innerWidth"),
            "decision_text": page.locator(".lg-decision-status").inner_text(),
        }
        page.screenshot(path=str(OUTPUT), full_page=True)
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        assert report["navigation_buttons"] == 7
        assert report["pretrade_conclusion_visible"]
        assert report["data_trust_gate_visible"]
        assert report["scenario_hidden_before_explicit_check"]
        assert report["decision_text"] == "Sẵn sàng kiểm tra"
        assert not report["mascot_visible"]
        assert not report["synthetic_option_visible"]
        assert not report["streamlit_exceptions"]
        assert report["plotly_charts"] >= 1
        assert not report["horizontal_scroll"]
        browser.close()


if __name__ == "__main__":
    main()
