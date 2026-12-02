import json

from app.universe import load_universe, restrict_to_latest_capture, universe_summary


def test_universe_loads_all_equity_listings_and_keeps_sector_provenance():
    # Use the committed metadata-only SSI catalogue so this acceptance check
    # has the same result in a fresh GitHub clone without the large local RAW
    # archive.  The dashboard still prefers RAW when it is available.
    rows = load_universe(
        "data/raw/rest-not-required-for-this-test",
        "data/universe/sector_overrides.csv",
        "data_sample/ssi_security_catalog.json",
    )
    summary = universe_summary(rows)
    assert summary["symbols"] == 1517
    assert {row["board"] for row in rows} == {"HOSE", "HNX", "UPCOM"}
    assert next(row for row in rows if row["symbol"] == "FPT")["sector"] == "Công nghệ"
    assert next(row for row in rows if row["symbol"] == "FPT")["sector_source"] == "REVIEWED_OVERRIDE"
    # Newly collected SSI securities metadata now supplies official ICB names.
    # Missing taxonomy must remain explicit rather than assuming 2,000+ missing.
    assert summary["unclassified_sector"] == sum(row["sector"]=="UNCLASSIFIED" for row in rows)
    assert all(row["sector_source"] in {"REVIEWED_OVERRIDE","SSI_ICB","NOT_IN_SSI_MASTERDATA"} for row in rows)


def test_dashboard_universe_is_limited_to_latest_capture(tmp_path):
    rows = [
        {"symbol": "FPT", "board": "HOSE"},
        {"symbol": "AAA", "board": "HOSE"},
        {"symbol": "OUT", "board": "HNX"},
    ]
    old = {"provider": "SSI", "checked_at_utc": "2026-11-18T03:00:00Z", "symbols": ["OUT"]}
    latest = {"provider": "SSI", "checked_at_utc": "2026-11-19T03:00:00Z", "symbols": ["AAA", "FPT"]}
    (tmp_path / "ssi_capture_old.json").write_text(json.dumps(old))
    (tmp_path / "ssi_capture_latest.json").write_text(json.dumps(latest))
    scoped = restrict_to_latest_capture(rows, tmp_path)
    assert [row["symbol"] for row in scoped] == ["AAA", "FPT"]
    assert all(row["capture_scope_size"] == 2 for row in scoped)
    assert all(row["capture_date"] == "2026-11-19" for row in scoped)


def test_cloud_universe_falls_back_to_capture_and_coverage_without_raw(tmp_path):
    capture = {"provider": "SSI", "checked_at_utc": "2026-11-20T05:53:24Z", "symbols": ["FPT", "ACV"]}
    (tmp_path / "ssi_capture_afternoon.json").write_text(json.dumps(capture))
    (tmp_path / "coverage_report.csv").write_text(
        "trade_date,symbol,board\n2026/11/20,FPT,HOSE\n2026/11/20,ACV,UPCOM\n"
    )

    scoped = restrict_to_latest_capture([], tmp_path)

    assert [row["symbol"] for row in scoped] == ["FPT", "ACV"]
    assert [row["board"] for row in scoped] == ["HOSE", "UPCOM"]
    assert all(row["sector"] == "UNCLASSIFIED" for row in scoped)
    assert all(row["sector_source"] == "CAPTURE_REPORT_ONLY" for row in scoped)


def test_cloud_universe_uses_compact_ssi_board_company_and_sector(tmp_path):
    compact = tmp_path / "ssi_security_catalog.json"
    compact.write_text(json.dumps({
        "provider": "SSI",
        "securities": [{
            "symbol": "AAA", "board": "HOSE", "sector": "Nhựa, cao su & sợi",
            "sector_source": "SSI_ICB", "company_name": "Công ty Cổ phần Nhựa An Phát Xanh",
            "stock_type": "Stock", "index_group": None,
        }],
    }))

    rows = load_universe(tmp_path / "missing-raw", tmp_path / "missing-overrides.csv", compact)

    assert rows == [{
        "symbol": "AAA", "board": "HOSE", "sector": "Nhựa, cao su & sợi",
        "sector_source": "SSI_ICB", "company_name": "Công ty Cổ phần Nhựa An Phát Xanh",
        "stock_type": "Stock", "index_group": None,
        "board_label": "HOSE — Sở GDCK TP.HCM",
    }]
