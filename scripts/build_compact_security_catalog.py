#!/usr/bin/env python3
"""Export a metadata-only SSI equity catalogue for Streamlit Cloud."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from app.universe import load_universe, universe_summary


FIELDS = (
    "symbol", "board", "board_label", "sector", "sector_source",
    "company_name", "stock_type", "icb_code", "icb_sector",
    "index_group", "index_as_of", "trading_date", "ref_price",
)


def build(raw_root: Path, overrides: Path, output: Path) -> dict:
    # Disable the cloud fallback here: a rebuild must prove that current RAW
    # SSI metadata exists instead of silently recycling an older export.
    rows = [row for row in load_universe(raw_root, overrides, None) if row.get("stock_type") == "Stock"]
    if not rows:
        raise RuntimeError("no SSI stock metadata found in raw REST captures")
    securities = [{field: row.get(field) for field in FIELDS} for row in rows]
    payload = {
        "schema_version": "1.0",
        "provider": "SSI",
        "source": "SSI_FASTCONNECT_SECURITIES_BY_BOARD",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "security_count": len(securities),
        "summary": universe_summary(securities),
        "policy": "Metadata only: official SSI board, company and ICB fields; no credentials, orders or synthetic prices.",
        "securities": securities,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-root", type=Path, default=Path("data/raw/rest"))
    parser.add_argument("--overrides", type=Path, default=Path("data/universe/sector_overrides.csv"))
    parser.add_argument("--output", type=Path, default=Path("data_sample/ssi_security_catalog.json"))
    args = parser.parse_args()
    payload = build(args.raw_root, args.overrides, args.output)
    print(json.dumps({key: payload[key] for key in ("provider", "source", "security_count", "summary")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
