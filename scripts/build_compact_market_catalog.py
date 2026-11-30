#!/usr/bin/env python3
"""Build a cloud-safe SSI historical REST market catalogue."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

from data.market_catalog import save_summaries


ALLOWED_FIELDS = (
    "symbol", "trading_date", "close", "open", "high", "low", "volume",
    "value", "price_change", "price_change_pct",
)


def build(source: Path, output: Path, manifest_path: Path) -> dict:
    if not source.is_file():
        raise FileNotFoundError(source)
    with sqlite3.connect(f"file:{source}?mode=ro", uri=True) as connection:
        source_rows = [json.loads(raw) for (raw,) in connection.execute(
            "SELECT record_json FROM market_daily ORDER BY trading_date,symbol"
        )]
    verified = []
    for row in source_rows:
        if (row.get("provider"), row.get("source"), row.get("source_mode")) != (
            "SSI", "SSI_FASTCONNECT", "HISTORICAL_REST"
        ):
            continue
        verified.append({field: row.get(field) for field in ALLOWED_FIELDS})
    if not verified:
        raise RuntimeError("no verified SSI HISTORICAL_REST summaries found")
    if output.exists():
        output.unlink()
    inserted = save_summaries(verified, output)
    with sqlite3.connect(output) as connection:
        connection.execute("VACUUM")
        stats = connection.execute(
            "SELECT COUNT(*),COUNT(DISTINCT symbol),MIN(trading_date),MAX(trading_date) FROM market_daily"
        ).fetchone()
    manifest = {
        "schema_version": "1.0",
        "bundle": "COMPACT_SSI_MARKET_CATALOG",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "provider": "SSI", "source": "SSI_FASTCONNECT", "source_mode": "HISTORICAL_REST",
        "row_count": stats[0], "symbol_count": stats[1],
        "first_trading_date": stats[2], "last_trading_date": stats[3],
        "policy": "Only persisted SSI historical REST summaries. No synthetic values and no credentials.",
    }
    if inserted != stats[0]:
        raise RuntimeError(f"insert mismatch: inserted={inserted}, stored={stats[0]}")
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("data/processed/market_catalog.sqlite"))
    parser.add_argument("--output", type=Path, default=Path("data_sample/ssi_market_catalog.sqlite"))
    parser.add_argument("--manifest", type=Path, default=Path("data_sample/ssi_market_catalog_manifest.json"))
    args = parser.parse_args()
    print(json.dumps(build(args.source, args.output, args.manifest), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
