"""Acceptance checks for a credential-free, reproducible hand-off."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from app.state import change_mode, init, select_symbol
from app.view_models import assess, load_quotes, parse_time
from finance.execution import simulate_sweep


ROOT = Path(__file__).resolve().parents[1]
COMPACT_REPLAY = ROOT / "data_sample/ssi_compact_replay.sqlite"
PRODUCT_DATES = {
    "2026-11-19",
    "2026-11-20",
    "2026-11-23",
    "2026-11-25",
    "2026-11-26",
    "2026-11-27",
}


def _manual_sweep(quote: dict, side: str, requested_qty: int) -> dict:
    """Independent three-level arithmetic used only as an acceptance oracle."""
    book_side = "ask" if side == "BUY" else "bid"
    remaining = requested_qty
    notional = Decimal(0)
    used_levels = 0
    for level in range(1, 4):
        price = Decimal(str(quote[f"{book_side}_price_{level}"]))
        available = int(quote[f"{book_side}_qty_{level}"])
        taken = min(remaining, available)
        if taken:
            used_levels += 1
        notional += price * taken
        remaining -= taken
        if remaining == 0:
            break
    filled = requested_qty - remaining
    best = Decimal(str(quote[f"{book_side}_price_1"]))
    vwap = notional / filled if filled else None
    impact = ((vwap - best) if side == "BUY" else (best - vwap)) / best * 10_000 if filled else None
    return {
        "filled_qty": filled,
        "unfilled_qty": remaining,
        "coverage_ratio": Decimal(filled) / requested_qty,
        "vwap_filled": vwap,
        "slippage_bps": impact,
        "used_levels": used_levels,
    }


def test_required_handoff_files_exist_and_scripts_have_no_personal_path():
    required = [
        "app.py",
        "README.md",
        ".env.example",
        "pyproject.toml",
        ".streamlit/config.toml",
        "data_sample/ssi_compact_replay.sqlite",
        "data_sample/ssi_compact_replay_manifest.json",
        "data_sample/ssi_security_catalog.json",
        "scripts/run_dashboard.sh",
    ]
    assert all((ROOT / name).is_file() for name in required)
    for script in (ROOT / "scripts").glob("*.sh"):
        text = script.read_text(encoding="utf-8")
        assert "/Users/" not in text
        assert "thylnh.iu" not in text


@pytest.mark.parametrize("symbol", ["FPT", "BID"])
def test_compact_replay_reproduces_report_symbols_without_ssi_credentials(monkeypatch, symbol):
    for name in ("SSI_CLIENT_ID", "SSI_API_KEY", "SSI_API_SECRET", "SSI_PRIVATE_KEY"):
        monkeypatch.delenv(name, raising=False)
    rows = load_quotes("REPLAY", symbol, database=COMPACT_REPLAY)
    dates = {
        parse_time(row.get("quote_time_vn") or row.get("received_at_utc")).date().isoformat()
        for row in rows
    }
    assert len(rows) == 72
    assert dates == PRODUCT_DATES
    assert all(row["provider"] == "SSI" for row in rows)
    assert all(row["source"] == "SSI_FASTCONNECT" for row in rows)
    assert all(row["source_mode"] == "REPLAY" for row in rows)
    assert all(row["original_source_mode"] == "LIVE" for row in rows)
    assert all(row.get("raw_event_id") for row in rows)
    assert all(assess(row, "REPLAY", {"state": "offline"})["allowed"] for row in rows)


@pytest.mark.parametrize("symbol", ["FPT", "BID"])
@pytest.mark.parametrize("side", ["BUY", "SELL"])
def test_finance_matches_independent_manual_calculation(symbol, side):
    quote = load_quotes("REPLAY", symbol, database=COMPACT_REPLAY)[-1]
    book_side = "ask" if side == "BUY" else "bid"
    level_one = int(quote[f"{book_side}_qty_1"])
    level_two = int(quote[f"{book_side}_qty_2"])
    total_depth = sum(int(quote[f"{book_side}_qty_{level}"]) for level in range(1, 4))
    quantities = (400, level_one + max(1, level_two // 2), total_depth + 50)
    for quantity in quantities:
        expected = _manual_sweep(quote, side, quantity)
        actual = simulate_sweep(quote, side, quantity)
        for field in ("filled_qty", "unfilled_qty", "coverage_ratio", "vwap_filled", "slippage_bps"):
            assert actual[field] == expected[field]
        assert sum(fill["filled_qty"] > 0 for fill in actual["level_fills"]) == expected["used_levels"]
        assert all(fill["level"] <= 3 for fill in actual["level_fills"])


def test_workspace_state_supports_symbol_mode_side_quantity_and_date_changes():
    state = {}
    init(state)
    select_symbol(state, "BID")
    state["selected_date"] = "2026-11-20"
    state["trade_side"] = state["w_side"] = "SELL"
    state["requested_qty"] = state["w_quantity"] = 5_000
    assert (state["selected_symbol"], state["selected_date"]) == ("BID", "2026-11-20")
    assert (state["trade_side"], state["requested_qty"]) == ("SELL", 5_000)
    change_mode(state, "LIVE")
    assert state["mode"] == state["w_mode"] == "LIVE"
    assert state["selected_date"] is None
    change_mode(state, "REPLAY")
    assert state["mode"] == state["w_mode"] == "REPLAY"
