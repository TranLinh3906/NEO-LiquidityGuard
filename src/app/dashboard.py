"""LiquidityGuard seven-page workspace; run with streamlit run this file."""
from __future__ import annotations
import time
from app import components, pages, state
from app.styles import inject
from app.universe import load_universe, restrict_to_latest_capture
from app.view_models import ROOT, assess, is_observable_book, load_quotes, local_time, make_view, read_status, parse_time


def resolve_selected_date(session_state, dates):
    """Keep a durable replay date independent from Streamlit widget cleanup."""
    selected = session_state.get("selected_date")
    if dates and selected not in dates:
        selected = dates[-1]
        session_state["selected_date"] = selected
    return selected


def workspace(st,ss,universe,context):
    # Native fragment controls rerun this workspace. Refresh the outer header
    # and filters only when a navigation/global preference transition needs it.
    current=(ss["page"],ss["mode"],ss["selected_symbol"],ss["density"],ss["number_format"])
    if current!=context or "pending_preferences" in ss:
        st.rerun(scope="app")
    components.NUMBER_FORMAT.set(ss["number_format"])
    status=read_status()
    market_bundle=ROOT/"data_sample/ssi_compact_replay.sqlite"
    quote_database=(market_bundle if ss["page"]=="Market Pulse" and ss["mode"]=="REPLAY" and market_bundle.is_file() else None)
    rows=load_quotes(ss["mode"],ss["selected_symbol"],database=quote_database)
    dates=sorted({parse_time(r.get("quote_time_vn") or r.get("received_at_utc")).date().isoformat() for r in rows if parse_time(r.get("quote_time_vn") or r.get("received_at_utc"))})
    if ss["mode"]=="LIVE" and dates:
        rows=[r for r in rows if parse_time(r.get("quote_time_vn") or r.get("received_at_utc")).date().isoformat()==dates[-1]]
    if ss["mode"]=="REPLAY" or ss["page"]=="Replay":
        if dates:
            selected_date=resolve_selected_date(ss,dates)
            if ss["page"]!="Market Pulse":
                ss["w_selected_date"]=selected_date
                st.selectbox(
                    "Ngày có dữ liệu",dates,key="w_selected_date",
                    on_change=lambda:ss.update(
                        selected_date=ss.get("w_selected_date"),snapshot_id=None,
                        playing=False,simulation_record=None,
                    ),
                )
            rows=[r for r in rows if parse_time(r.get("quote_time_vn") or r.get("received_at_utc")).date().isoformat()==selected_date]
    ids=[r["quote_id"] for r in rows]
    if ss["snapshot_id"] not in ids or (ss["mode"]=="LIVE" and not ss.get("simulation_record")):
        # LIVE must follow the newest event even when it is blocked. REPLAY,
        # however, should open on the newest eligible stored snapshot so a
        # user is not greeted by empty charts merely because the final event
        # of the day arrived after a reconnect without a fresh market.flag.
        eligible = [row for row in rows if assess(row,"REPLAY",status)["allowed"]]
        observable = [row for row in rows if is_observable_book(row)]
        replay_default = eligible[-1] if eligible else observable[-1] if observable else None
        ss["snapshot_id"]=(replay_default["quote_id"] if ss["mode"]=="REPLAY" and replay_default else ids[-1] if ids else None)
    if ss["page"]=="Replay" and len(rows)>1:
        if ss["playing"] and time.monotonic()-ss.get("last_replay_tick",0)>=.8:
            ss["last_replay_tick"]=time.monotonic()
            nxt=min(len(ids)-1,ids.index(ss["snapshot_id"])+ss["replay_speed"])
            ss["snapshot_id"]=ids[nxt]
            if nxt==len(ids)-1: ss["playing"]=False
        ss["snapshot_picker"]=ss["snapshot_id"]
        st.select_slider("Timeline · snapshot",options=ids,key="snapshot_picker",format_func=lambda value:local_time(next(r for r in rows if r["quote_id"]==value).get("quote_time_vn"),True),on_change=lambda:ss.update(snapshot_id=ss["snapshot_picker"],simulation_record=None))
    quote=next((r for r in rows if r["quote_id"]==ss["snapshot_id"]),None)
    vm=make_view(quote,ss["mode"],status,ss["trade_side"],ss["requested_qty"],stale_seconds=ss["stale_seconds"])
    compact_label=" · COMPACT SSI REPLAY" if (quote or {}).get("replay_bundle")=="COMPACT_SSI_REPLAY" else ""
    badge="SYNTHETIC_TEST · Dữ liệu giả lập để thử công thức và giao diện" if ss["mode"]=="SYNTHETIC_TEST" else f"{ss['mode']} · {vm['trust']['label']}{compact_label} · SSI FastConnect · WS {status.get('state','offline').upper()}"
    if ss["page"]=="Market Pulse":badge=f"THỊ TRƯỜNG · SSI REST thực đã lưu · Chế độ mô phỏng L3: {ss['mode']}"
    suffix="" if ss["page"]=="Market Pulse" else f' · {ss["selected_symbol"]}'
    st.markdown(f'<div class="lg-mode-banner">◉ {badge}{suffix}</div>',unsafe_allow_html=True)
    if ss["page"]!="Dashboard": components.mode_control(st,ss)
    page=ss["page"]
    if page=="Market Pulse":
        pages.market_pulse(st,ss,vm,rows,status,universe)
    else:
        main_col,right=st.columns([3.25,1],gap="small")
        with main_col:
            if page=="Dashboard": pages.dashboard(st,ss,vm,rows,status)
            elif page=="Replay": pages.replay(st,ss,vm,rows,status)
            elif page=="Charts": pages.chart_studio(st,ss,vm,rows,status)
            elif page=="So sánh mã": pages.compare_symbols(st,ss,status,universe)
            elif page=="Alerts": pages.alerts(st,ss,vm,rows,status)
            elif page=="Settings": pages.settings(st,ss,status)
        with right: components.right_rail(st,ss,vm,rows,status,universe)
    st.markdown('<div class="lg-footer">LiquidityGuard · Gen Z Liquidity Intelligence · Mô phỏng giả định trong ba mức giá · Chỉ đọc dữ liệu thị trường</div>',unsafe_allow_html=True)


def main():
    import streamlit as st
    st.set_page_config(page_title="LiquidityGuard · Liquidity Intelligence",page_icon="🦝",layout="wide",initial_sidebar_state="collapsed")
    ss=st.session_state; state.init(ss)
    if ss.get("page") not in state.PAGES:
        ss["page"]="Dashboard"
    if ss.get("mode") not in {"LIVE","REPLAY"}:
        state.change_mode(ss,"REPLAY")
    if not ss.get("view_applied"):
        requested=st.query_params.get("view","")
        if requested=="market":ss["page"]="Market Pulse"
        if requested=="simulator":ss["page"]="Dashboard"
        ss["view_applied"]=True
    if "pending_preferences" in ss: ss.update(ss.pop("pending_preferences"))
    components.NUMBER_FORMAT.set(ss["number_format"])
    inject(st,ss["density"])
    @st.cache_data(show_spinner=False)
    def cached_universe(signature):
        full = load_universe(
            ROOT/"data/raw/rest",
            ROOT/"data/universe/sector_overrides.csv",
            ROOT/"data_sample/ssi_security_catalog.json",
        )
        return restrict_to_latest_capture(full, ROOT/"outputs/qa")
    source_paths=list((ROOT/"data/raw/rest").glob("*.jsonl"))+list((ROOT/"outputs/qa").glob("ssi_capture_*.json"))
    compact_catalog=ROOT/"data_sample/ssi_security_catalog.json"
    if compact_catalog.is_file():source_paths.append(compact_catalog)
    signature=tuple((str(p),p.stat().st_mtime_ns,p.stat().st_size) for p in source_paths)
    universe=cached_universe(signature)
    if not universe:
        st.error("Không tìm thấy báo cáo capture SSI hợp lệ; Dashboard không mở rộng sang catalog chưa thu.")
        st.stop()
    context=(ss["page"],ss["mode"],ss["selected_symbol"],ss["density"],ss["number_format"])
    interval="1s" if ss["page"]=="Replay" else "5s" if ss["mode"]=="LIVE" else None
    components.header(st,ss); components.controls(st,ss,universe)
    st.fragment(run_every=interval)(workspace)(st,ss,universe,context)


if __name__=="__main__": main()
