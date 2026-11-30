#!/usr/bin/env python3
"""Compress verified SSI OHLC history for Streamlit Cloud."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path

from data.ohlc_history import iter_bars


def build(source: Path, output: Path, manifest_path: Path) -> dict:
    if not source.is_file():
        raise FileNotFoundError(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary=output.with_suffix(output.suffix+".tmp")
    counts=Counter();symbols=set();rows=0
    with gzip.open(temporary,"wt",encoding="utf-8",compresslevel=9) as handle:
        for row in iter_bars(source):
            if (row.get("provider"),row.get("source"),row.get("source_mode")) != (
                "SSI","SSI_FASTCONNECT","HISTORICAL"
            ) or row.get("timeframe") not in {"1d","1m"}:
                continue
            handle.write(json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n")
            rows+=1;counts[row["timeframe"]]+=1;symbols.add(str(row.get("symbol") or ""))
    temporary.replace(output)
    manifest={
        "schema_version":"1.0","bundle":"COMPACT_SSI_OHLC_HISTORY",
        "generated_at_utc":datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z"),
        "provider":"SSI","source":"SSI_FASTCONNECT","source_mode":"HISTORICAL",
        "row_count":rows,"symbol_count":len(symbols),"timeframe_counts":dict(counts),
        "symbols":sorted(symbols),
        "policy":"Only persisted SSI historical OHLC bars. No synthetic values and no credentials.",
    }
    manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return manifest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=Path("data/processed/ohlc_history.jsonl"))
    parser.add_argument("--output",type=Path,default=Path("data_sample/ssi_ohlc_history.jsonl.gz"))
    parser.add_argument("--manifest",type=Path,default=Path("data_sample/ssi_ohlc_history_manifest.json"))
    args=parser.parse_args();print(json.dumps(build(args.source,args.output,args.manifest),ensure_ascii=False,indent=2))


if __name__=="__main__":main()
