"""Browser evidence for the time-compatible Market Pulse workspace."""
from pathlib import Path
import json
import os

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/"outputs/ui/market_pulse_liquidity.png"
DETAIL=ROOT/"outputs/ui/market_pulse_order_book.png"
REPORT=ROOT/"outputs/ui/market_pulse_checks.json"


def main():
    port=os.environ.get("LIQUIDITYGUARD_TEST_PORT","8505")
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(headless=True)
        page=browser.new_page(viewport={"width":1672,"height":941},device_scale_factor=1)
        page.goto(f"http://127.0.0.1:{port}/",wait_until="networkidle",timeout=90_000)
        page.get_by_role("button",name="Market Pulse").click()
        try:
            page.locator(".lg-market-hero").wait_for(timeout=30_000)
        except Exception:
            page.screenshot(path=str(ROOT/"outputs/ui/market_pulse_failure.png"),full_page=True)
            print(page.locator("body").inner_text()[-4_000:])
            raise
        page.locator(".st-key-lg_market_map .js-plotly-plot").wait_for(timeout=120_000)
        page.wait_for_timeout(1_000)
        body=page.locator("body").inner_text()
        banner_height=page.locator(".lg-market-hero").evaluate("node => node.getBoundingClientRect().height")
        report={
            "compact_banner":banner_height <= 130,
            "banner_height_px":banner_height,
            "one_filter_surface":page.locator(".st-key-lg_market_filters").count()==1 and page.locator(".st-key-lg_filters").count()==0,
            "simulation_context_removed":"BUY 400 CP" not in body,
            "full_width_without_dashboard_rail":page.locator(".st-key-lg_card_quick").count()==0,
            "liquidity_map_visible":page.locator(".st-key-lg_market_map .js-plotly-plot").count()==1,
            "table_modes_visible":"Thanh khoản L3" in body and "Tổng quan giao dịch" in body,
            "order_book_precedes_history":body.find("Sổ lệnh trực quan L1–L3") < body.find("Dữ liệu giao dịch SSI"),
            "streamlit_exceptions":page.locator('[data-testid="stException"]').all_inner_texts(),
            "horizontal_scroll":page.evaluate("document.documentElement.scrollWidth > innerWidth"),
        }
        page.screenshot(path=str(OUTPUT),full_page=True)
        page.locator(".st-key-lg_market_book").scroll_into_view_if_needed()
        page.wait_for_timeout(400)
        page.screenshot(path=str(DETAIL))
        REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
        assert all(value for key,value in report.items() if key not in {"streamlit_exceptions","horizontal_scroll"}),report
        assert not report["streamlit_exceptions"]
        assert not report["horizontal_scroll"]
        browser.close()


if __name__=="__main__":main()
