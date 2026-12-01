"""Market-wide availability and real daily-price views, independent of L3 mode."""
from __future__ import annotations
from collections import Counter
import json
import math
from pathlib import Path
import sqlite3
from data.market_catalog import load_latest,load_symbol
from data.ohlc_history import iter_bars,resolve_history_path
from app.view_models import (
    ROOT, assess, is_observable_book, observation_liquidity_metrics,
    parse_time, resolve_quote_database,
)

PRIMARY_MARKET_DB=ROOT/"data/processed/market_catalog.sqlite"
COMPACT_MARKET_DB=ROOT/"data_sample/ssi_market_catalog.sqlite"


def resolve_market_database(primary=PRIMARY_MARKET_DB, compact=COMPACT_MARKET_DB):
    """Prefer the full local store and use the real-SSI cloud bundle otherwise."""
    primary=Path(primary);compact=Path(compact)
    return primary if primary.is_file() else compact


MARKET_DB=resolve_market_database()


def number(value):
    try:
        result=float(value)
        return result if math.isfinite(result) else None
    except (TypeError,ValueError):return None


def availability(database=None,history_path=None,market_database=None):
    db=Path(database) if database is not None else resolve_quote_database("REPLAY")
    quotes={}
    if db.exists():
        with sqlite3.connect(f"file:{db}?mode=ro",uri=True) as connection:
            quotes=dict(connection.execute("SELECT symbol,COUNT(*) FROM quotes WHERE provider='SSI' AND source='SSI_FASTCONNECT' AND source_mode='LIVE' GROUP BY symbol"))
    daily=Counter();minute=Counter()
    market_path=Path(market_database) if market_database is not None else resolve_market_database()
    if market_path.is_file():
        with sqlite3.connect(f"file:{market_path}?mode=ro",uri=True) as connection:
            daily.update(dict(connection.execute("SELECT symbol,COUNT(*) FROM market_daily GROUP BY symbol")))
    path=Path(history_path) if history_path is not None else resolve_history_path(
        ROOT/"data/processed/ohlc_history.jsonl", ROOT/"data_sample/ssi_ohlc_history.jsonl.gz"
    )
    ohlc_daily=Counter()
    for row in iter_bars(path):
        if row.get("provider")!="SSI" or row.get("source_mode")!="HISTORICAL":continue
        target=ohlc_daily if row.get("timeframe")=="1d" else minute if row.get("timeframe")=="1m" else None
        if target is not None:target[row.get("symbol")]+=1
    for symbol,count in ohlc_daily.items():daily[symbol]=max(daily[symbol],count)
    return {"quotes":quotes,"daily":dict(daily),"minute":dict(minute)}


def market_rows(universe, latest, counts):
    output=[]
    for item in universe:
        symbol=item["symbol"];summary=latest.get(symbol,{})
        output.append({
            "Mã":symbol,"Sàn":item["board"],"Tên doanh nghiệp":item.get("company_name") or "—",
            "Ngành":item["sector"] if item["sector"]!="UNCLASSIFIED" else "Chưa phân loại",
            "Loại":item.get("stock_type","UNKNOWN"),
            "Rổ chỉ số": item.get("index_group") or "—",
            "Giá đóng cửa SSI":number(summary.get("close")),
            "Thay đổi %":number(summary.get("price_change_pct")),
            "KL khớp SSI":number(summary.get("volume")),"GTGD SSI":number(summary.get("value")),
            "Giá tham chiếu SSI":number(item.get("ref_price")),
            "Ngày giao dịch":str(summary.get("trading_date") or item.get("trading_date") or "—"),
            "Dữ liệu": "Có giao dịch tổng hợp" if summary else "Chỉ metadata/tham chiếu",
            "Quote L3 đã thu":counts["quotes"].get(symbol,0),
            "Nến daily":counts["daily"].get(symbol,0),"Nến 1m":counts["minute"].get(symbol,0),
        })
    return sorted(output,key=lambda r:(r["Giá đóng cửa SSI"] is None,r["Mã"]))


def liquidity_context(*, database=None, trading_date=None, mode="REPLAY", status=None):
    """Return one comparable SSI quote context, never a mix of arbitrary times.

    REPLAY selects the minute with the widest symbol coverage on the chosen
    date. LIVE selects the newest minute. One latest snapshot per symbol is
    retained inside that minute and each row carries its own Data Trust gate.
    """
    path = Path(database) if database is not None else resolve_quote_database(mode)
    if not path.is_file():
        return {"date": trading_date, "minute": None, "rows": {}, "valid": {}}
    base="provider='SSI' AND source='SSI_FASTCONNECT' AND source_mode='LIVE'"
    with sqlite3.connect(f"file:{path}?mode=ro",uri=True) as connection:
        day=(str(trading_date).replace("-","/") if trading_date else connection.execute(
            f"SELECT MAX(substr(quote_time_vn,1,10)) FROM quotes WHERE {base}"
        ).fetchone()[0])
        if not day:
            return {"date": trading_date, "minute": None, "rows": {}, "valid": {}}
        if mode=="LIVE":
            minute_raw=connection.execute(
                f"SELECT MAX(substr(quote_time_vn,1,16)) FROM quotes WHERE {base} AND substr(quote_time_vn,1,10)=?",
                (day,),
            ).fetchone()[0]
        else:
            result=connection.execute(
                f"SELECT substr(quote_time_vn,1,16) AS minute,COUNT(DISTINCT symbol) AS coverage "
                f"FROM quotes WHERE {base} AND substr(quote_time_vn,1,10)=? "
                "GROUP BY minute ORDER BY coverage DESC,minute DESC LIMIT 1",
                (day,),
            ).fetchone()
            minute_raw=result[0] if result else None
        if not minute_raw:
            return {"date": str(day).replace("/","-"), "minute": None, "rows": {}, "valid": {}}
        records=connection.execute(
            f"SELECT quote_json FROM quotes WHERE {base} AND substr(quote_time_vn,1,16)=? "
            "ORDER BY quote_time_vn,received_at_utc,quote_id",
            (minute_raw,),
        ).fetchall()
    parsed=[json.loads(raw) for (raw,) in records]
    parsed=[row for row in parsed if parse_time(row.get("quote_time_vn") or row.get("received_at_utc"))]
    if not parsed:
        return {"date": trading_date, "minute": None, "rows": {}, "valid": {}}
    minute=parse_time(parsed[0].get("quote_time_vn") or parsed[0].get("received_at_utc")).strftime("%Y-%m-%d %H:%M")
    selected={}
    for row in parsed:
        if row.get("symbol"):selected[row["symbol"]]=row
    enriched={};valid={}
    for symbol,row in selected.items():
        replay_row={**row,"source_mode":"REPLAY","original_source_mode":"LIVE"} if mode=="REPLAY" else row
        gate=assess(replay_row,mode,status or {"state":"offline"})
        metric=observation_liquidity_metrics(replay_row) if is_observable_book(replay_row) else {}
        item={**replay_row,**metric,"data_trust":gate["label"],"trust_allowed":gate["allowed"],"trust_reasons":gate["reasons"]}
        enriched[symbol]=item
        if gate["allowed"]:valid[symbol]=item
    return {"date":minute[:10],"minute":minute,"rows":enriched,"valid":valid}


def compact_money(value):
    value=number(value)
    if value is None:return None
    absolute=abs(value)
    if absolute>=1_000_000_000:return f"{value/1_000_000_000:,.1f} tỷ"
    if absolute>=1_000_000:return f"{value/1_000_000:,.1f} triệu"
    return f"{value:,.0f}"


def render_selected(st,ss,*,key="selected_market"):
    """Show real history even when there is no three-level simulation fixture."""
    import plotly.graph_objects as go
    from app import charts
    from app.components import fmt
    path=MARKET_DB
    @st.cache_data(show_spinner=False)
    def cached(symbol,mtime):return load_symbol(symbol,path)
    rows=cached(ss["selected_symbol"],path.stat().st_mtime_ns if path.exists() else 0)
    if not rows:return
    row=rows[-1]
    with st.container(key="lg_card_"+key):
        st.markdown(f"""
        <div class="lg-market-section-head compact">
          <div><small>SELECTED SYMBOL</small><h2>Dữ liệu giao dịch SSI · {ss['selected_symbol']}</h2></div>
          <p>REST đã lưu · phiên {row['trading_date']} · SSI FastConnect</p>
        </div>
        """,unsafe_allow_html=True)
        cols=st.columns(4)
        cols[0].metric(f"Giá đóng cửa · {row['trading_date']}",fmt(number(row.get("close")),0),delta=(f"{number(row.get('price_change_pct')):.2f}%" if number(row.get("price_change_pct")) is not None else None))
        cols[1].metric("Khối lượng khớp · CP",fmt(number(row.get("volume")),0))
        cols[2].metric("Giá trị giao dịch",compact_money(row.get("value")) or "—",help=f"Giá trị đầy đủ: {fmt(number(row.get('value')),0)} VND")
        cols[3].metric("Số phiên REST đã lưu",fmt(len(rows),0))
        if len(rows)>1:
            fig=go.Figure(go.Scatter(x=[r["trading_date"] for r in rows],y=[number(r.get("close")) for r in rows],mode="lines+markers",name="Đóng cửa",line_color=charts.PURPLE))
            st.plotly_chart(charts.style(fig,210),width="stretch",key=key+"_close")
            first,last=rows[0]["trading_date"],rows[-1]["trading_date"]
            st.caption(f"Đường giá gồm {len(rows)} điểm SSI thực, từ {first} đến {last}; không nội suy thành nến khi thiếu OHLC.")
            traded=go.Figure()
            traded.add_trace(go.Bar(x=[r["trading_date"] for r in rows],y=[number(r.get("volume")) for r in rows],name="Khối lượng · CP",marker_color=charts.PURPLE))
            traded.add_trace(go.Scatter(x=[r["trading_date"] for r in rows],y=[number(r.get("value")) for r in rows],name="GTGD · VND",line=dict(color=charts.SAND,width=2),yaxis="y2"))
            traded.update_layout(yaxis2=dict(overlaying="y",side="right",showgrid=False,title="GTGD · VND"),showlegend=True)
            traded.update_yaxes(title_text="Khối lượng · CP")
            st.plotly_chart(charts.style(traded,230),width="stretch",key=key+"_liquidity")
        st.caption(f"Giá/khối lượng/giá trị giữ theo phản hồi SSI · độc lập với chế độ mô phỏng {ss['mode']} · mô phỏng L3 vẫn theo kiểm chứng riêng.")
