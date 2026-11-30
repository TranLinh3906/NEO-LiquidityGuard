"""Missing, stale, partial, provenance and gap summaries for SSI canonical quotes."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path

from .quote_store import QuoteStore
from .coverage_report import session_metrics, _masterdata_board_map


BOOK_FIELDS = tuple(
    f"{side}_{kind}_{level}"
    for side in ("bid", "ask") for kind in ("price", "qty") for level in range(1, 4)
)


def _parse_time(value: str) -> datetime:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return datetime.strptime(value, "%Y/%m/%d %H:%M:%S").replace(tzinfo=timezone(timedelta(hours=7)))


def write_quality_report(
    store: QuoteStore, output: str | Path, *, gap_threshold_seconds: float = 60,
) -> dict:
    # Stream the canonical JSON in symbol/time order. The production store can
    # exceed 10 GB, so materialising every quote here would make routine QA
    # depend on workstation RAM and caused the eight-session refresh to stall.
    total = missing = valid_count = simulatable_count = provenance_errors = stale_count = 0
    complete_count = partial_count = 0
    gaps: list[float] = []
    flag_counts: Counter[str] = Counter()
    mode_counts: Counter[str] = Counter()
    update_counts: Counter[str] = Counter()
    simulatable_modes: Counter[str] = Counter()
    symbols: set[str] = set()
    session_days: set[str] = set()
    full_session_days: set[str] = set()
    session_summaries: list[dict] = []
    board_map = _masterdata_board_map()
    current_key: tuple[str, str] | None = None
    current_times: list[datetime] = []
    previous_symbol: str | None = None
    previous_received: datetime | None = None
    first_received: str | None = None
    last_received: str | None = None

    def finish_session() -> None:
        if current_key is None:
            return
        trade_date, symbol = current_key
        summary = session_metrics(current_times, board=board_map.get(symbol, "UNKNOWN"))
        session_summaries.append(summary)
        session_days.add(trade_date)
        if summary["session_status"] == "FULL_SESSION":
            full_session_days.add(trade_date)

    query = (
        "SELECT quote_json FROM quotes "
        "WHERE provider='SSI' AND source='SSI_FASTCONNECT' "
        "ORDER BY symbol, received_at_utc, quote_id"
    )
    for (encoded,) in store.connection.execute(query):
        row = json.loads(encoded)
        total += 1
        missing += sum(row.get(field) is None for field in BOOK_FIELDS)
        flag_counts.update(row.get("quality_flags", []))
        mode_counts.update([row.get("source_mode") or "UNKNOWN"])
        update_counts.update([row.get("update_type") or "UNKNOWN"])
        if row.get("is_simulatable"):
            simulatable_count += 1
            simulatable_modes.update([row.get("source_mode") or "UNKNOWN"])
        valid_count += bool(row.get("is_valid_book"))
        complete_count += row.get("snapshot_completeness") == "COMPLETE"
        partial_count += row.get("update_type") == "PARTIAL_BOOK"
        provenance_errors += row.get("provider") != "SSI" or row.get("source") != "SSI_FASTCONNECT"
        stale_count += bool(row.get("is_stale"))
        symbol = str(row.get("symbol") or "UNKNOWN")
        if symbol != "UNKNOWN":
            symbols.add(symbol)

        received_raw = row.get("received_at_utc")
        received = _parse_time(received_raw) if received_raw else None
        if received_raw:
            first_received = min(first_received, received_raw) if first_received else received_raw
            last_received = max(last_received, received_raw) if last_received else received_raw
        if symbol == previous_symbol and received and previous_received:
            seconds = (received - previous_received).total_seconds()
            if seconds > gap_threshold_seconds:
                gaps.append(seconds)
        previous_symbol, previous_received = symbol, received

        observed = row.get("quote_time_vn") or row.get("received_at_utc")
        if observed:
            key = (str(observed)[:10], symbol)
            if key != current_key:
                finish_session()
                current_key, current_times = key, []
            current_times.append(_parse_time(observed))
    finish_session()

    hash_total, hash_unique = store.connection.execute(
        "SELECT count(payload_hash), count(DISTINCT payload_hash) FROM quotes "
        "WHERE provider='SSI' AND source='SSI_FASTCONNECT' AND payload_hash IS NOT NULL"
    ).fetchone()
    report = {
        "provider": "SSI", "source": "SSI_FASTCONNECT", "report_mode": "STORED_ORIGINAL",
        "quote_count": total,
        "symbol_count": len(symbols),
        "mode_counts": dict(mode_counts), "update_type_counts": dict(update_counts),
        "valid_book_count": valid_count,
        "valid_book_ratio": valid_count / total if total else None,
        "simulatable_count": simulatable_count,
        "simulatable_ratio": simulatable_count / total if total else None,
        "simulatable_count_by_mode": dict(simulatable_modes),
        "w4_live_gate": {
            "status": "OPEN" if simulatable_count else "CLOSED_LIVE",
            "blocking_flags": {
                "unknown_price_unit": flag_counts.get("UNKNOWN_PRICE_UNIT", 0),
                "unknown_quantity_unit": flag_counts.get("UNKNOWN_QTY_UNIT", 0),
                "missing_market_phase": flag_counts.get("MISSING_MARKET_PHASE", 0),
            },
            "note": "LIVE eligibility is not promoted without SSI unit evidence and a same-board market.flag join.",
        },
        "complete_snapshot_count": complete_count,
        "partial_update_count": partial_count,
        "missing_book_field_count": missing,
        "missing_book_field_ratio": missing / (total * len(BOOK_FIELDS)) if total else None,
        "repeated_payload_hash_count": hash_total - hash_unique,
        "note_on_hashes": "Repeated payload hashes are QA signals, not automatic duplicates.",
        "provenance_error_count": provenance_errors,
        "stale_count": stale_count,
        "gap_threshold_seconds": gap_threshold_seconds,
        "gap_count": len(gaps), "max_gap_seconds": max(gaps, default=None),
        "first_received_at_utc": first_received,
        "last_received_at_utc": last_received,
        "flag_counts": dict(flag_counts),
        "session_days_observed": len(session_days),
        "required_live_session_days": 5,
        "missing_live_session_days_to_target": max(0, 5 - len(session_days)),
        "session_symbol_windows": len(session_summaries),
        "full_session_symbol_windows": sum(item["session_status"] == "FULL_SESSION" for item in session_summaries),
        "full_session_days_observed": len(full_session_days),
        "missing_full_session_days_to_target": max(0, 5 - len(full_session_days)),
        "session_downtime_gap_count": sum(item["downtime_gap_count"] for item in session_summaries),
        "max_session_downtime_seconds": max((item["max_downtime_seconds"] for item in session_summaries), default=0),
        "sample_label_integrity": {
            "synthetic_count": mode_counts.get("SYNTHETIC_TEST", 0),
            "live_count": mode_counts.get("LIVE", 0),
            "replay_is_view_only": True,
        },
    }
    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="Report SSI canonical quote quality using original evidence labels.")
    parser.add_argument("--database", default="data/processed/quotes.sqlite")
    parser.add_argument("--output", default="outputs/qa/data_quality.json")
    parser.add_argument("--gap-threshold-seconds", type=float, default=60)
    args = parser.parse_args()
    store = QuoteStore(args.database)
    try:
        report = write_quality_report(store, args.output, gap_threshold_seconds=args.gap_threshold_seconds)
        print({"quote_count": report["quote_count"], "output": args.output})
    finally:
        store.close()


if __name__ == "__main__":
    main()
