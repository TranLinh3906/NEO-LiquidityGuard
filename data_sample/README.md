# Bundled offline data

This directory contains two deliberately separated classes of data:

- `synthetic_ssi_quote_envelope.jsonl` is development-only test data. It must
  remain labelled `SYNTHETIC_TEST` and must never be presented as LIVE or
  REPLAY evidence.
- `ssi_compact_replay.sqlite` is a compact, read-only sample of persisted real
  SSI FastConnect quotes. The UI exposes those rows as `REPLAY` while retaining
  `original_source_mode=LIVE`. Its manifest records dates, counts, provenance,
  and the no-backfill policy.

The compact REPLAY bundle contains no API key, token, account data, order data,
or authentication acknowledgement. It lets an examiner reproduce the FPT and
BID three-level-book scenarios without an SSI account. Do not regenerate or
relabel provider data unless the source raw evidence is available.
