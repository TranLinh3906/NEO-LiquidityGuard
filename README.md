# LiquidityGuard

LiquidityGuard is a read-only academic tool for capturing SSI FastConnect Market Data and measuring liquidity from the visible three-level order book. SSI is the only data provider. The project never initializes a Trading client and never sends orders.

## Current capability

- SSI REST: authentication, securities info/summary and master data through the official `ssi-sdk`.
- SSI WebSocket: subscribes only to quote and market-flag topics; a collector stores append-only raw JSONL envelopes.
- Resilience: provider rate-limit awareness, bounded retries, safe error reporting, SDK reconnect, and UI-readable collector health status.
- Public dashboard modes are `LIVE` and `REPLAY`; synthetic fixtures remain development/test-only.
- Current evidence: 3,473,516 SSI LIVE quotes, 230 observed symbols and eight
  session dates. 263,825 snapshots pass the strict W4 simulation gate; phase
  coverage and downtime are reported without backfilling.

## Set up and verify

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[app,dev]'
pytest -q
```

No SSI account, API key or `.env` file is needed for the bundled REPLAY. To
enable authorised LIVE collection, copy `.env.example` to `.env` and put
credentials only there; do not commit this file. Follow [the SSI
runbook](docs/ssi_api_runbook.md) before enabling a real collection session.

The quote collector no longer falls back to only `FPT,VPB`. With
`SSI_SYMBOLS=` blank, `SSI_COLLECTION_SCOPE=VN30` subscribes the 30 HOSE
constituents published for the July 2026 review. `WATCHLIST` accepts an
explicit comma-separated list; `ALL` resolves every SSI-classified Stock from
the saved `securitiesByBoard` catalogue. Full-market streaming can exceed the
provider's permission or capacity, so VN30 is the bounded default.

Current W2 implementation/evidence is tracked in [the SSI W2 delivery report](docs/w2_ssi_delivery.md). The persistence/readback gate is accepted with 3,473,516 real SSI quotes; authentication or subscription acknowledgement alone would still be insufficient.

## Process and replay captures

After the collector writes an authorised raw capture, create or update the local replay database:

```bash
PYTHONPATH=src python -m data.pipeline data/raw/ws/YYYY-MM-DD.jsonl
```

The same command runs safely against `data_sample/synthetic_ssi_quote_envelope.jsonl`. It records canonical quotes in `data/processed/quotes.sqlite`; the replay service relabels returned records as `REPLAY` while preserving `original_source_mode`.

Build the W4-facing mart and W3 QA reports after processing:

```bash
PYTHONPATH=src python -m data.mart
PYTHONPATH=src python -m data.quality_report
PYTHONPATH=src python -m data.coverage_report
PYTHONPATH=src python -m data.replay

# OHLCV daily 5 năm cho watchlist SSI_SYMBOLS
PYTHONPATH=src python -m ssi_api.ohlc_collect --timeframe 1d --years 5

# OHLCV 1 phút cho phân tích nội ngày
PYTHONPATH=src python -m ssi_api.ohlc_collect --timeframe 1m
```

`coverage_report.csv` compares each capture with the declared HOSE session
windows and reports missing edges/downtime. `live_replay_report.json` groups
all stored LIVE captures by date without relabelling them as new LIVE data. See
[the W3 SSI delivery report](docs/w3_ssi_delivery.md) for mapping,
dedup/partial-update policy and the remaining LIVE acceptance gate. OHLC
history is not accepted as a substitute for three-level quote history.

## Dashboard W5

The upgraded Streamlit workspace follows `docs/ui_reference/MASTER_SPEC_LIQUIDITYGUARD.md`
and the pastel/plum reference. Run it from the repository root:

```bash
source .venv/bin/activate
python -m pip install -e '.[app,dev]'
streamlit run app.py --server.port 8503
```

For Streamlit Community Cloud, select this repository, branch `main`, and set
the main file path to `app.py`. Configure SSI credentials only through
Streamlit Secrets or the deployment environment; never commit `.env`.
When the full local SQLite store is unavailable, REPLAY automatically reads
`data_sample/ssi_compact_replay.sqlite`. Rebuild this labelled, real-SSI-only
bundle with `PYTHONPATH=src python scripts/build_compact_replay.py --replace`.

Open the full market table at **http://localhost:8503/?view=market**. It lists
1,517 SSI-classified stocks (410 HOSE, 299 HNX, 808 UPCoM), with company/ICB
industry and real daily REST trading data where available. The current capture
has 1,192 stocks with summaries; 325 returned no rows for 11–18/11/2026 and can
be hidden with the availability toggle. Refresh with:

```bash
PYTHONPATH=src python -m ssi_api.market_catalog_collect
```

Open http://localhost:8503 for the multi-page product workspace. The default
mode is **REPLAY** and the public UI exposes only LIVE/REPLAY. Dashboard is a
pre-trade check rather than a chart gallery: choose a symbol, BUY/SELL and
quantity, then press **Kiểm tra** to freeze one SSI snapshot. The result explains
coverage, filled/unfilled quantity, VWAP, impact and exactly which L1–L3 levels
were used. A second quantity can be compared on the same frozen book; no L4
price is invented. Data Trust is an enforceable gate and offers a direct route
to evidence or a valid REPLAY when LIVE is unavailable.

The seven pages remain Dashboard, Market Pulse, Replay, Charts, So sánh mã,
Alerts and Settings. They share symbol, mode, date/snapshot, BUY/SELL and
quantity. Supporting Spread/OBI/depth timelines are collapsed below the primary
task. The comparison page reports observable execution measures without a
combined “best stock” score or investment recommendation. Simulation history is
browser-session-only, exportable as CSV and explicitly not an order history.

The UI reads canonical SSI quotes and collector status independently of the
collector. LIVE is refreshed every five seconds and stays blocked when offline,
stale, incomplete or lacking SSI unit/phase evidence. The original SSI/data/
finance modules remain in place. OHLC history is accessible in Market Pulse.
See [the universe catalog](docs/universe_catalog.md) for sector provenance.

```bash
python -m pytest -q
# 90 passed; see outputs/qa/reproducibility_report.md
# Optional real-browser acceptance and screenshots; keep Streamlit running.
python -m pip install -e '.[ui-test]'
python -m playwright install chromium
python tests/ui_browser_check.py
```

Automated UI tests set `LIQUIDITYGUARD_QUOTE_DATABASE` to the compact real-SSI
REPLAY bundle so they never scan or mutate the 14 GB production store. Normal
application runs leave this variable unset and continue using
`data/processed/quotes.sqlite`.

Screenshots are in [outputs/ui](outputs/ui/). The implementation inventory,
interaction matrix, verification results and remaining data limitations are in
[the UI delivery report](docs/ui_implementation_report.md).

W6 QA coverage and the distinction between synthetic integration tests and
real SSI acceptance are documented in [docs/w6_qa_delivery.md](docs/w6_qa_delivery.md).

The clean-install, credential-free REPLAY and independent financial
recalculation evidence is recorded in
[outputs/qa/reproducibility_report.md](outputs/qa/reproducibility_report.md).

The consolidated ten-section W7 report is available at
[docs/w7_final_report.md](docs/w7_final_report.md).

## Project map

- `src/ssi_api`: SSI FastConnect V3 read-only adapter and live-access check.
- `src/data`: raw writer, canonical pipeline, mart, replay, coverage and quality reports.
- `data/raw`: local append-only REST/WS capture files (ignored by Git).
- `docs`: API verification evidence, contract and operating runbook.
