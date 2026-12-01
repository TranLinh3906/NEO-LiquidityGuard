"""Browser evidence for the restored seven-page dashboard."""
from pathlib import Path
import json
import os

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs/ui/dashboard_restored_live_replay.png"
RESULT_OUTPUT = ROOT / "outputs/ui/dashboard_pretrade_result.png"
CHART_OUTPUT = ROOT / "outputs/ui/dashboard_threshold_charts.png"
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
        page.locator(".st-key-run_simulation button").click()
        page.locator(".st-key-lg_scenarios").wait_for(timeout=60_000)
        page.wait_for_timeout(1_500)
        result_body = page.locator("body").inner_text()
        report.update({
            "result_state": page.locator(".lg-decision-status").inner_text(),
            "dynamic_threshold_control_visible": "Ngưỡng động theo sổ lệnh" in result_body,
            "sweep_legend_visible": page.locator(".lg-sweep-legend").count() == 1,
            "coverage_zones_visible": all(label in result_body for label in ("Đủ tại L1", "Dùng thêm L2–L3", "Thiếu độ sâu")),
            "scenario_comparison_visible": page.locator(".st-key-lg_scenarios").count() == 1,
        })
        page.screenshot(path=str(RESULT_OUTPUT), full_page=True)
        page.locator(".st-key-lg_chart_coverage").scroll_into_view_if_needed()
        page.wait_for_timeout(500)
        page.screenshot(path=str(CHART_OUTPUT))
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        assert report["result_state"] in {
            "Đủ trong L1", "Đủ nhưng phải sử dụng nhiều mức giá", "Không đủ độ sâu L1–L3",
        }
        assert report["dynamic_threshold_control_visible"]
        assert report["sweep_legend_visible"]
        assert report["coverage_zones_visible"]
        assert report["scenario_comparison_visible"]
        browser.close()


if __name__ == "__main__":
    main()
