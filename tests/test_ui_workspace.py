"""UI integration and financial honesty tests using clearly synthetic fixtures."""
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import pytest

from app.state import PAGES, init, select_symbol, change_mode
from app.dashboard import resolve_selected_date
from app.view_models import (
    assess,
    coverage_points,
    INSUFFICIENT_REPLAY_DATES,
    is_observable_book,
    make_view,
    observation_history_points,
    product_replay_quotes,
    resolve_quote_database,
    synthetic_quotes,
)


def test_ui_does_not_release_unknown_ssi_book_or_offline_live():
    quote=synthetic_quotes("FPT")[-1]
    # Deliberately simulate a real canonical row while keeping known gates missing.
    quote.update(source_mode="LIVE",unit_evidence_ref=None,market_phase_source=None,complete_book_verified=False)
    view=make_view(quote,"LIVE",{"state":"offline"},"BUY",400)
    assert not view["trust"]["allowed"]
    assert view["metrics"]=={} and view["simulation"] is None
    assert view["trust"]["label"]=="OFFLINE"
    assert len(view["trust"]["reasons"])>=4


def test_verified_but_stale_online_quote_remains_blocked():
    quote=synthetic_quotes("FPT")[-1]
    quote.update(source_mode="LIVE",market_phase_source="SSI_MARKET_FLAG",unit_evidence_ref="SSI-DOC",complete_book_verified=True)
    now=datetime(2026,11,18,tzinfo=timezone.utc)
    gate=assess(quote,"LIVE",{"state":"online","updated_at_utc":now.isoformat()},now=now)
    assert not gate["allowed"]
    assert any("STALE" in reason for reason in gate["reasons"])


def test_phase_unknown_book_is_observable_but_not_simulatable():
    quote = synthetic_quotes("FPT")[-1]
    quote.update(
        source_mode="REPLAY",
        market_phase=None,
        market_phase_source="UNKNOWN",
    )

    assert is_observable_book(quote)
    assert not assess(quote, "REPLAY", {"state": "offline"})["allowed"]
    points = observation_history_points([quote])
    assert len(points) == 1
    assert points[0]["snapshot_id"] == quote["quote_id"]


def test_incomplete_three_level_book_is_not_observable():
    quote = synthetic_quotes("FPT")[-1]
    quote["ask_price_3"] = None
    assert not is_observable_book(quote)
    assert observation_history_points([quote]) == []


def test_ssi_zero_zero_empty_level_remains_observable_only():
    quote = synthetic_quotes("FPT")[-1]
    quote.update(
        source_mode="REPLAY",
        market_phase=None,
        market_phase_source="UNKNOWN",
        ask_price_3=None,
        ask_qty_3=0,
    )
    assert is_observable_book(quote)
    assert len(observation_history_points([quote])) == 1
    assert not assess(quote, "REPLAY", {"state": "offline"})["allowed"]


def test_verified_one_sided_snapshot_can_render_depth_but_not_spread():
    quote = synthetic_quotes("FPT")[-1]
    quote.update(
        source_mode="REPLAY",
        market_phase=None,
        market_phase_source="UNKNOWN",
        bid_price_1=None,
        bid_price_2=None,
        bid_price_3=None,
        bid_qty_1=0,
        bid_qty_2=0,
        bid_qty_3=0,
    )
    assert is_observable_book(quote)
    point = observation_history_points([quote])[0]
    assert point["spread_bps"] is None
    assert point["bid_depth_3"] == 0
    assert point["obi_3"] == -1
    assert not assess(quote, "REPLAY", {"state": "offline"})["allowed"]


def test_ui_350_share_book_returns_87_5_without_mutating_snapshot():
    quote=synthetic_quotes("SSI")[-1]
    quote.update(ask_qty_1=100,ask_qty_2=100,ask_qty_3=150)
    before=deepcopy(quote)
    view=make_view(quote,"SYNTHETIC_TEST",{"state":"offline"},"BUY",400)
    assert view["simulation"]["coverage_ratio"]==Decimal(".875")
    assert view["simulation"]["unfilled_qty"]==50
    assert all(fill["level"]<=3 for fill in view["simulation"]["level_fills"])
    assert quote==before
    coverage=coverage_points(quote,"BUY",500)
    assert all(a["coverage"]>=b["coverage"] for a,b in zip(coverage,coverage[1:]))


def test_symbol_and_mode_transitions_discard_incompatible_snapshot():
    state={}; init(state)
    state.update(snapshot_id="old",simulation_record={"quote":{}},playing=True)
    select_symbol(state,"SSI")
    assert state["snapshot_id"] is None and not state["playing"]
    assert "simulation_record" not in state
    change_mode(state,"REPLAY")
    assert state["mode"]==state["w_mode"]=="REPLAY"


def test_replay_date_recovers_when_streamlit_widget_cleanup_removes_key():
    session_state={"selected_symbol":"VPB"}
    dates=["2026-11-19","2026-11-20"]
    assert resolve_selected_date(session_state,dates)=="2026-11-20"
    assert session_state["selected_date"]=="2026-11-20"
    session_state["selected_date"]="2026-11-19"
    assert resolve_selected_date(session_state,dates)=="2026-11-19"


def test_diagnostic_only_sessions_are_hidden_from_product_replay():
    rows = []
    for day in ("2026-11-16", "2026-11-18", "2026-11-19", "2026-11-20"):
        rows.append({"quote_time_vn": f"{day} 09:15:00", "quote_id": day})
    visible = product_replay_quotes(rows)
    assert INSUFFICIENT_REPLAY_DATES == {"2026-11-16", "2026-11-18"}
    assert [row["quote_id"] for row in visible] == ["2026-11-19", "2026-11-20"]


def test_compact_replay_never_exposes_diagnostic_only_dates():
    from app.view_models import load_quotes, parse_time

    compact = Path(__file__).resolve().parents[1] / "data_sample/ssi_compact_replay.sqlite"
    rows = load_quotes("REPLAY", "FPT", database=compact)
    visible_dates = {
        parse_time(row.get("quote_time_vn") or row.get("received_at_utc")).date().isoformat()
        for row in rows
    }
    assert rows
    assert visible_dates.isdisjoint(INSUFFICIENT_REPLAY_DATES)


def test_synthetic_execution_lab_supports_any_captured_symbol_and_chart_invariants():
    from app import charts
    from app.components import book_thresholds, scenario_explanation
    quote = synthetic_quotes("HPG")[-1]
    view = make_view(quote,"SYNTHETIC_TEST",{"state":"offline"},"BUY",10_000)
    assert view["trust"]["allowed"]
    simulation = view["simulation"]
    assert sum(charts.sweep(simulation).data[0].values) == simulation["requested_qty"]
    assert all(fill["level"] <= 3 for fill in simulation["level_fills"])
    coverage = coverage_points(quote,"BUY",10_000)
    assert all(a["coverage"] >= b["coverage"] for a,b in zip(coverage,coverage[1:]))
    thresholds = book_thresholds(quote, "BUY")
    assert thresholds["L1"] == quote["ask_qty_1"]
    assert thresholds["L1–L2"] == quote["ask_qty_1"] + quote["ask_qty_2"]
    assert thresholds["Vượt L1–L3"] > thresholds["L1–L3"]
    assert {thresholds["L1"], thresholds["L1–L2"], thresholds["L1–L3"]} <= {point["quantity"] for point in coverage_points(quote,"BUY",10_000)}
    curve = charts.curve(quote, "BUY", 10_000)
    annotations = " ".join(str(item.text) for item in curve.layout.annotations)
    assert "Đủ tại L1" in annotations and "Dùng thêm L2–L3" in annotations and "Thiếu độ sâu" in annotations
    unchanged = {
        "Khối lượng (CP)": 600, "Coverage (%)": 100, "Số mức": 1,
        "VWAP": 30_000.0, "Impact (bps)": 0.0, "Chưa đáp ứng (CP)": 0,
    }
    larger = {**unchanged, "Khối lượng (CP)": 5_000}
    explanation = scenario_explanation(unchanged, larger)
    assert "vẫn được đáp ứng hoàn toàn tại L1" in explanation
    assert "Giá bình quân và mức chênh lệch giá không thay đổi" in explanation


def test_all_seven_pages_preserve_shared_state_and_live_blocks_simulator(monkeypatch):
    pytest.importorskip("streamlit")
    pytest.importorskip("plotly")
    from streamlit.testing.v1 import AppTest
    compact = Path(__file__).resolve().parents[1]/"data_sample/ssi_compact_replay.sqlite"
    monkeypatch.setenv("LIQUIDITYGUARD_QUOTE_DATABASE", str(compact))
    app=AppTest.from_file(Path(__file__).resolve().parents[1]/"src/app/dashboard.py").run(timeout=45)
    assert not app.exception
    assert app.session_state["mode"]=="REPLAY"
    assert "SYNTHETIC_TEST" not in str(app.button_group)
    assert all(button.key != "open_market_universe" for button in app.button)
    assert all(button.key != "watchlist_all_market" for button in app.button)
    # The result must be created only after an explicit check. Its audit row
    # points to the exact same frozen snapshot.
    app.button(key="run_simulation").click().run(timeout=45)
    record=app.session_state["simulation_record"]
    history=app.session_state["simulation_history"]
    assert record["snapshot_id"]==app.session_state["snapshot_id"]
    assert record["symbol"]==app.session_state["selected_symbol"]
    assert record["quantity"]==app.session_state["requested_qty"]
    assert len(history)==1 and history[0]["Snapshot ID"]==record["snapshot_id"]
    # The real local replay store can exceed one million quote rows; allow
    # enough time for the symbol switch in full-suite CI without weakening
    # the state and navigation assertions below.
    app.button(key="watch_VPB").click().run(timeout=60)
    selected_id=app.session_state["snapshot_id"]
    for page in PAGES:
        # Rendering chart-heavy pages can exceed 30 seconds when the full
        # suite is sharing CPU; keep this browser-style integration check
        # deterministic without weakening its assertions.
        app.button(key="nav_"+page).click().run(timeout=60)
        assert not app.exception, page
        assert app.session_state["selected_symbol"]=="VPB"
        assert app.session_state["requested_qty"]==400
        assert app.session_state["snapshot_id"]==selected_id
    app.button(key="nav_Dashboard").click().run(timeout=60)
    # AppTest exposes segmented controls as button_group.
    app.session_state["mode"]="LIVE";app.session_state["w_mode"]="LIVE"
    app.run(timeout=60)
    assert app.button(key="run_simulation").disabled
    assert not app.exception


def test_observable_replay_book_is_not_hidden_when_simulation_gate_is_blocked():
    quote = synthetic_quotes("FPT")[-1]
    quote.update(source_mode="REPLAY", market_phase=None, market_phase_source="UNKNOWN")
    assert is_observable_book(quote)
    view = make_view(quote, "REPLAY", {"state": "offline"}, "BUY", 400)
    assert not view["trust"]["allowed"]
    assert view["simulation"] is None


def test_replay_uses_compact_cloud_bundle_only_when_primary_store_is_missing(tmp_path, monkeypatch):
    import app.view_models as view_models

    monkeypatch.setattr(view_models, "ROOT", tmp_path)
    compact = tmp_path / "data_sample/ssi_compact_replay.sqlite"
    compact.parent.mkdir(parents=True)
    compact.touch()

    assert resolve_quote_database("REPLAY") == compact
    assert resolve_quote_database("LIVE") == tmp_path / "data/processed/quotes.sqlite"
