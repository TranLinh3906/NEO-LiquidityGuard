import gzip
import json
import sqlite3

from data.market_catalog import normalize_summary,save_summaries,load_latest
from data.ohlc_history import normalize_bar
from app.market_data import availability,compact_money,liquidity_context,market_rows,resolve_market_database


def test_sdk_summary_aliases_and_missing_values_preserved(tmp_path):
    source={"symbol":"HPG","trading_date":"2026/11/18","close_price":20450,"total_match":21967200,"total_match_value":454061075000,"price_change_percent":-2.62}
    parsed=normalize_summary(source)
    assert parsed["price_change_pct"]==-2.62 and parsed["close"]==20450
    path=tmp_path/"market.sqlite"
    save_summaries([source],path,raw_event_id="e1");save_summaries([source],path,raw_event_id="e1")
    latest=load_latest(path)
    assert len(latest)==1 and latest["HPG"]["volume"]==21967200
    assert latest["HPG"]["source_mode"]=="HISTORICAL_REST"
    assert normalize_summary({"symbol":"EMPTY","trading_date":"2026/11/18"})["volume"] is None
    assert normalize_summary({"symbol":"HPG","trading_date":"2026/11/18","price_change_pct":-2.62})["price_change_pct"]==-2.62


def test_market_table_keeps_all_symbols_without_synthetic_fallback(tmp_path):
    from app.view_models import synthetic_quotes
    universe=[{"symbol":symbol,"board":"HOSE","sector":"UNCLASSIFIED","stock_type":"Stock","ref_price":None} for symbol in ("HPG","EMPTY")]
    rows=market_rows(universe,{"HPG":{"close":20450,"volume":0,"value":0,"trading_date":"2026/11/18"}},{"quotes":{},"daily":{},"minute":{}})
    assert len(rows)==2
    empty=next(r for r in rows if r["Mã"]=="EMPTY")
    valid=next(r for r in rows if r["Mã"]=="HPG")
    assert empty["Giá đóng cửa SSI"] is None and empty["KL khớp SSI"] is None
    assert valid["KL khớp SSI"]==0  # reported zero and missing remain distinct
    assert empty["Quote L3 đã thu"]==0
    assert compact_money(764_594_000_000)=="764.6 tỷ"

    database=tmp_path/"context.sqlite"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE quotes(quote_id,symbol,provider,source,source_mode,quote_time_vn,received_at_utc,quote_json)")
        for symbol,second in (("FPT",1),("HPG",2)):
            quote=synthetic_quotes(symbol)[-1]
            quote.update(quote_id=f"{symbol}-dense",symbol=symbol,provider="SSI",source="SSI_FASTCONNECT",source_mode="LIVE",quote_time_vn=f"2026/11/18 09:15:0{second}",received_at_utc=f"2026-11-18T02:15:0{second}Z",raw_event_id=f"raw-{symbol}",time_source="PROVIDER",market_phase="LO",market_phase_source="SSI_MARKET_FLAG",unit_evidence_ref="SSI-CS",complete_book_verified=True)
            connection.execute("INSERT INTO quotes VALUES (?,?,?,?,?,?,?,?)",(quote["quote_id"],symbol,"SSI","SSI_FASTCONNECT","LIVE",quote["quote_time_vn"],quote["received_at_utc"],json.dumps(quote,default=str)))
        sparse={**quote,"quote_id":"FPT-sparse","symbol":"FPT","quote_time_vn":"2026/11/18 09:16:01","received_at_utc":"2026-11-18T02:16:01Z"}
        connection.execute("INSERT INTO quotes VALUES (?,?,?,?,?,?,?,?)",(sparse["quote_id"],"FPT","SSI","SSI_FASTCONNECT","LIVE",sparse["quote_time_vn"],sparse["received_at_utc"],json.dumps(sparse,default=str)))
    context=liquidity_context(database=database,trading_date="2026-11-18",mode="REPLAY")
    assert context["minute"]=="2026-11-18 09:15"
    assert set(context["valid"])=={"FPT","HPG"}


def test_cloud_market_database_falls_back_to_compact_bundle(tmp_path):
    primary=tmp_path/"data/processed/market_catalog.sqlite"
    compact=tmp_path/"data_sample/ssi_market_catalog.sqlite"
    compact.parent.mkdir(parents=True);compact.touch()

    assert resolve_market_database(primary,compact)==compact

    primary.parent.mkdir(parents=True);primary.touch()
    assert resolve_market_database(primary,compact)==primary


def test_cloud_availability_counts_compact_l3_daily_and_minute(tmp_path):
    quotes=tmp_path/"quotes.sqlite"
    with sqlite3.connect(quotes) as connection:
        connection.execute("CREATE TABLE quotes(symbol,provider,source,source_mode)")
        connection.execute("INSERT INTO quotes VALUES ('FPT','SSI','SSI_FASTCONNECT','LIVE')")
    market=tmp_path/"market.sqlite"
    save_summaries([{"symbol":"FPT","trading_date":"2026/11/18","close":100}],market)
    history=tmp_path/"history.jsonl.gz"
    bar=normalize_bar({"tradingDate":"2026/11/18 09:01:00","close":100},symbol="FPT",timeframe="1m")
    with gzip.open(history,"wt",encoding="utf-8") as handle:handle.write(json.dumps(bar)+"\n")

    counts=availability(quotes,history,market)

    assert counts=={"quotes":{"FPT":1},"daily":{"FPT":1},"minute":{"FPT":1}}
