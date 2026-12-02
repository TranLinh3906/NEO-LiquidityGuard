"""Reusable native widgets and presentational cards for the workspace."""
from __future__ import annotations
from html import escape
from datetime import datetime
from contextvars import ContextVar
from app import state
from app.view_models import VN, local_time, load_quotes, make_view, history_points
from finance.execution import simulate_sweep
from ssi_api.symbol_groups import VN30_SYMBOLS

ICON_PATHS = {
    "house": '<path d="m3 10 9-7 9 7v10H3Z"/><path d="M9 20v-7h6v7"/>',
    "activity": '<path d="M2 12h5l3-9 4 18 3-9h5"/>',
    "play": '<path d="m7 3 15 9-15 9Z"/>',
    "history": '<path d="M3 11a9 9 0 1 1 2 7M3 4v7h7M12 7v6l4 2"/>',
    "chart-no-axes-column-increasing": '<path d="M4 20V13M10 20V8M16 20V3M22 20V10"/>',
    "bell": '<path d="M5 16V9a7 7 0 0 1 14 0v7l2 3H3ZM10 22h4"/>',
    "settings": '<path d="m10 2 4 0 1 4 4-1 2 4-3 3 3 3-2 4-4-1-1 4h-4l-1-4-4 1-2-4 3-3-3-3 2-4 4 1Z"/><circle cx="12" cy="12" r="3"/>',
    "spread": '<path d="M4 7h16l-4-4M20 17H4l4 4M20 7l-4 4M4 17l4-4"/>',
    "depth": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v12c0 4 16 4 16 0V5M4 11c0 4 16 4 16 0"/>',
    "obi": '<path d="M12 3v18M5 7h14M5 7l-4 9h8ZM19 7l-4 9h8ZM7 21h10"/>',
    "layers": '<path d="m12 2 10 6-10 6L2 8ZM2 13l10 6 10-6M2 18l10 6 10-6"/>',
    "shield": '<path d="m12 2 9 4v7c0 5-9 9-9 9s-9-4-9-9V6Z"/><path d="m7 12 3 3 6-6"/>',
    "bolt": '<path d="m14 2-11 13h8l-1 9 11-13h-8Z"/>',
}
NUMBER_FORMAT=ContextVar("lg_number_format",default="1.234,56")


def icon(name):
    return '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ICON_PATHS.get(name, ICON_PATHS["layers"]) + '</svg>'


def fmt(value, decimals=0, style=None):
    if value is None:
        return "—"
    style=style or NUMBER_FORMAT.get()
    text = f"{float(value):,.{decimals}f}"
    return text.translate(str.maketrans({",": ".", ".": ","})) if style == "1.234,56" else text


def header(st, ss):
    with st.container(key="lg_header"):
        cols = st.columns([2.3, 8.8, 1.9], gap="small")
        cols[0].markdown('<div class="lg-brand">LiquidityGuard</div>', unsafe_allow_html=True)
        with cols[1]:
            tabs = st.columns([1.15,1.3,.85,.75,1.1,.75,.9], gap="small")
            for col, page, ico in zip(tabs, state.PAGES, state.ICONS):
                col.button(page, key=f"nav_{page}", type="primary" if ss["page"] == page else "tertiary", on_click=state.navigate, args=(ss,page), width="stretch")
        cols[2].markdown(f'<div class="lg-greeting">Xin chào, nhà đầu tư 👋<br><small>{datetime.now(VN):%d/%m · %H:%M} UTC+7 · SSI</small></div>', unsafe_allow_html=True)
    with st.container(key="lg_mobile_nav"):
        ss["mobile_page"]=ss["page"]
        st.selectbox("Điều hướng",state.PAGES,key="mobile_page",on_change=lambda:state.navigate(ss,ss["mobile_page"]),label_visibility="collapsed")


def controls(st, ss, universe):
    # Market Pulse owns one consolidated discovery/filter surface immediately
    # above its catalogue. Do not repeat the simulation-oriented control bar.
    if ss["page"]=="Market Pulse":
        return
    all_symbols = list(dict.fromkeys(row["symbol"] for row in universe)) or list(VN30_SYMBOLS)
    capture_date = universe[0].get("capture_date", "—") if universe else "—"
    with st.container(key="lg_filters"):
        with st.expander(f"⌕  {ss['selected_symbol']} · {ss['mode']} · {ss['trade_side']} {fmt(ss['requested_qty'])} CP   |   Tìm mã & bộ lọc", expanded=ss["page"]=="Market Pulse"):
            cols = st.columns([1.0,.9,1.0,1.4,2.0,1.2])
            kinds=["Stock","ALL"]+sorted({r.get("stock_type","UNKNOWN") for r in universe}-{"Stock"})
            kind=cols[0].selectbox("Loại mã",kinds,format_func=lambda x:"Cổ phiếu" if x=="Stock" else "Tất cả loại" if x=="ALL" else x,key="w_type")
            board = cols[1].selectbox("Sàn", ["Tất cả","HOSE","HNX","UPCOM"], key="w_board")
            group = cols[2].selectbox("Rổ chỉ số", ["Tất cả","VN30"], key="w_group")
            base=[r for r in universe if (kind=="ALL" or r.get("stock_type")==kind) and (board=="Tất cả" or r["board"]==board) and (group=="Tất cả" or r.get("index_group")==group)]
            sectors = sorted({r["sector"] for r in base})
            if ss.get("w_sector") not in ["Tất cả"]+sectors:ss["w_sector"]="Tất cả"
            sector = cols[3].selectbox("Ngành",["Tất cả"]+sectors, format_func=lambda x:"Chưa phân loại" if x=="UNCLASSIFIED" else x,key="w_sector")
            options = [r["symbol"] for r in base if sector=="Tất cả" or r["sector"]==sector]
            options = list(dict.fromkeys(options))
            if not options:
                options = all_symbols
            # Keep the selection coherent when an exchange/sector filter changes.
            if ss["selected_symbol"] not in options:
                state.select_symbol(ss,options[0])
            ss["w_symbol"] = ss["selected_symbol"]
            cols[4].selectbox("Tìm mã chứng khoán",options,key="w_symbol",on_change=lambda:state.select_symbol(ss,ss["w_symbol"]),help="Gõ ticker để tìm trong universe SSI")
            cols[5].button("☆ Thêm watchlist",width="stretch",on_click=lambda:ss.update(watchlist=list(dict.fromkeys(ss["watchlist"]+[ss["selected_symbol"]]))))
            st.caption(f"{len(options):,} mã trong bộ lọc · phạm vi capture {len(all_symbols):,} mã ngày {capture_date} · ngành thiếu dữ liệu được ghi Chưa phân loại.")
    count=sum(r.get("stock_type")=="Stock" for r in universe)
    if ss["page"] not in {"Market Pulse", "Dashboard"}:
        st.button(f"▥ Mở danh mục đã capture · {count:,} cổ phiếu",key="open_market_universe",width="stretch",on_click=state.navigate,args=(ss,"Market Pulse"))


def kpis(st, vm, ss):
    metric, sim = vm["metrics"], vm["simulation"]
    obi = metric.get("obi_3")
    tilt = "Trung tính" if obi is None or abs(obi)<.05 else "Nghiêng về mua" if obi>0 else "Nghiêng về bán"
    items = [
        ("spread","Spread",fmt(metric.get("spread_bps"),1,ss["number_format"])+" bps",f"{fmt(metric.get('spread_abs'))} VND/CP"),
        ("depth","Bid Depth",fmt(metric.get("bid_depth_3")),"CP · ba mức chờ mua"),
        ("depth","Ask Depth",fmt(metric.get("ask_depth_3")),"CP · ba mức chờ bán"),
        ("obi","OBI",fmt(obi,3,ss["number_format"]),tilt if obi is not None else "Chưa xác minh"),
        ("layers","Coverage",fmt(sim["coverage_ratio"]*100,1)+"%" if sim else "—",f"Giả định {fmt(ss['requested_qty'])} CP"),
        ("shield","Data Trust","Verified" if vm["trust"]["allowed"] else "Blocked","Fixture" if vm["mode"]=="SYNTHETIC_TEST" else vm["trust"]["label"]),
    ]
    with st.container(key="lg_kpis"):
        cols = st.columns(6,gap="small")
    for i,(col,item) in enumerate(zip(cols,items)):
        ico,title,value,desc=item
        col.markdown(f'<div class="lg-kpi k{i+1}"><div class="lg-kpi-label">{icon(ico)}{title}</div><div class="lg-kpi-value">{escape(value)}</div><small>{escape(desc)}</small></div>',unsafe_allow_html=True)


def hero(st, vm, ss):
    trust = vm["trust"]
    status = "Sẵn sàng kiểm tra" if trust["allowed"] else "Dữ liệu chưa đạt điều kiện"
    st.markdown(f'''<section class="lg-task-hero">
      <div><small>SSI · KIỂM TRA TRƯỚC LỆNH · CHỈ ĐỌC</small><h1>Kiểm tra thanh khoản trước lệnh</h1>
      <p>Mô phỏng khả năng đáp ứng, giá bình quân và rủi ro thực hiện lệnh trong ba mức giá gần nhất.</p></div>
      <aside><span>{escape(ss['selected_symbol'])} · {escape(vm['mode'])}</span><b>{escape(status)}</b>
      <small>Snapshot {escape(str(vm['snapshot_id'] or 'NO_DATA'))}</small></aside>
    </section>''',unsafe_allow_html=True)
    mode_control(st,ss)


def mode_control(st,ss):
    with st.container(key="lg_mode"):
        ss.setdefault("w_mode",ss["mode"])
        st.segmented_control("Chế độ dữ liệu",["LIVE","REPLAY"],key="w_mode",selection_mode="single",on_change=lambda:state.change_mode(ss,ss["w_mode"] or "REPLAY"), label_visibility="collapsed")


def trade_strip(st, vm, ss):
    with st.container(key="lg_trade"):
        cols=st.columns([1.7,1.5,1.7,1.2,1.4,1.5,1.4],gap="small")
        cols[0].markdown('<div class="lg-section-title" style="font-size:15px;padding-top:12px">◎ Trade Simulation</div>',unsafe_allow_html=True)
        ss.setdefault("w_side",ss["trade_side"])
        def change_side():
            ss["trade_side"]=ss["w_side"] or "BUY"
            ss.pop("simulation_record",None)
        cols[1].segmented_control("Chiều",["BUY","SELL"],key="w_side",on_change=change_side,label_visibility="collapsed")
        ss.setdefault("w_quantity",ss["requested_qty"])
        def change_quantity():
            ss["requested_qty"]=int(ss["w_quantity"])
            ss.pop("simulation_record",None)
        cols[2].number_input("Số lượng CP",min_value=1,step=100,key="w_quantity",on_change=change_quantity,label_visibility="collapsed")
        def run():
            simulation = vm.get("simulation")
            record={"snapshot_id":vm["snapshot_id"],"quote":dict(vm["quote"]),"mode":vm["mode"],"symbol":ss["selected_symbol"],"side":ss["trade_side"],"quantity":ss["requested_qty"]}
            ss["simulation_record"]=record
            if simulation:
                event={
                    "Thời điểm":local_time((vm.get("quote") or {}).get("quote_time_vn")),
                    "Mã":ss["selected_symbol"],"Mode":vm["mode"],"BUY/SELL":ss["trade_side"],
                    "Yêu cầu (CP)":ss["requested_qty"],"Đáp ứng (CP)":simulation["filled_qty"],
                    "Chưa đáp ứng (CP)":simulation["unfilled_qty"],
                    "Coverage (%)":round(float(simulation["coverage_ratio"]*100),2),
                    "VWAP":float(simulation["vwap_filled"]) if simulation["vwap_filled"] is not None else None,
                    "Impact (bps)":round(float(simulation["slippage_bps"]),3) if simulation.get("slippage_bps") is not None else None,
                    "Snapshot ID":vm["snapshot_id"],
                }
                history=list(ss.get("simulation_history",[]))
                if not history or history[-1] != event:
                    history.append(event)
                ss["simulation_history"]=history[-20:]
        cols[3].button("Kiểm tra",key="run_simulation",type="primary",disabled=not vm["trust"]["allowed"],on_click=run,width="stretch")
        frozen=ss.get("simulation_record")
        sim=vm["simulation"] if frozen and frozen.get("snapshot_id")==vm["snapshot_id"] and frozen.get("quantity")==ss["requested_qty"] else None
        cols[4].metric("VWAP · VND/CP",fmt(sim.get("vwap_filled"),1) if sim else "—")
        cols[5].metric("Đáp ứng · CP",fmt(sim["filled_qty"]) if sim else "—")
        cols[6].metric("Chưa đáp ứng · CP",fmt(sim["unfilled_qty"]) if sim else "—")
        if sim and sim["unfilled_qty"]:
            st.caption(f"⚠ Chỉ đáp ứng {fmt(sim['coverage_ratio']*100,1)}% trong ba mức; còn {fmt(sim['unfilled_qty'])} CP chưa có giá mô phỏng.")


def decision_panel(st, vm, ss, *, has_run=False):
    """Put the pre-trade conclusion and the data gate before supporting analytics."""
    simulation = vm.get("simulation") if has_run else None
    trust = vm["trust"]
    left, right = st.columns([2.15, 1], gap="small")
    with left:
        with st.container(key="lg_decision"):
            st.markdown('<div class="lg-eyebrow">KẾT LUẬN KIỂM TRA LỆNH</div>', unsafe_allow_html=True)
            if not trust["allowed"]:
                st.markdown('<div class="lg-decision-status blocked">Không thể mô phỏng trên snapshot này</div>', unsafe_allow_html=True)
                st.write("Dữ liệu vẫn có thể được quan sát, nhưng chưa đủ điều kiện để tạo kết quả tài chính.")
            elif not simulation:
                st.markdown('<div class="lg-decision-status ready">Sẵn sàng kiểm tra</div>', unsafe_allow_html=True)
                st.write("Chọn BUY/SELL, nhập khối lượng rồi nhấn **Kiểm tra**. Kết quả sẽ được cố định theo snapshot đang hiển thị.")
            else:
                levels=sum(fill["filled_qty"]>0 for fill in simulation["level_fills"])
                coverage=float(simulation["coverage_ratio"]*100)
                state_text=("Đủ trong L1" if levels==1 and not simulation["unfilled_qty"] else
                            "Đủ nhưng phải sử dụng nhiều mức giá" if not simulation["unfilled_qty"] else
                            "Không đủ độ sâu L1–L3")
                tone="ok" if not simulation["unfilled_qty"] else "warning"
                st.markdown(f'<div class="lg-decision-status {tone}">{escape(state_text)}</div>',unsafe_allow_html=True)
                st.markdown(
                    f"Lệnh **{escape(simulation['side'])} {fmt(simulation['requested_qty'])} CP {escape(ss['selected_symbol'])}** "
                    f"được đáp ứng **{fmt(simulation['filled_qty'])} CP ({fmt(coverage,1)}%)** trong {levels} mức giá. "
                    + (f"Còn **{fmt(simulation['unfilled_qty'])} CP** không được định giá; hệ thống không dự đoán L4."
                       if simulation["unfilled_qty"] else "Toàn bộ khối lượng nằm trong phạm vi quan sát L1–L3."),
                )
                metrics=st.columns(4)
                metrics[0].metric("Coverage",fmt(coverage,1)+"%")
                metrics[1].metric("VWAP",fmt(simulation.get("vwap_filled"),1))
                metrics[2].metric("Impact",fmt(simulation.get("slippage_bps"),2)+" bps")
                metrics[3].metric("Mức đã dùng",str(levels))
                st.caption("Màu xanh chỉ biểu thị lệnh được đáp ứng trong mô hình ba mức; không có nghĩa cổ phiếu an toàn hoặc nên mua.")
    with right:
        with st.container(key="lg_trust_gate"):
            st.markdown('<div class="lg-eyebrow">DATA TRUST GATE</div>',unsafe_allow_html=True)
            st.markdown(f'<div class="lg-trust-label {"pass" if trust["allowed"] else "fail"}">{escape(trust["label"])}</div>',unsafe_allow_html=True)
            if trust["allowed"]:
                st.success("Đơn vị, book, market phase và lineage đạt điều kiện mô phỏng.")
            else:
                reasons=trust.get("reasons") or ["Snapshot chưa vượt qua Data Trust"]
                st.error(reasons[0])
                if len(reasons)>1:
                    st.caption(f"Còn {len(reasons)-1} điều kiện chưa đạt. Mở Data Trust để xem bằng chứng.")
            st.button("Xem bằng chứng Data Trust",key="decision_open_trust",on_click=state.navigate,args=(ss,"Alerts"),width="stretch")
            if ss["mode"]=="LIVE" and not trust["allowed"]:
                st.button("Chuyển sang REPLAY hợp lệ",key="decision_to_replay",on_click=state.change_mode,args=(ss,"REPLAY"),width="stretch")


def allocation_table(st, vm):
    simulation=vm.get("simulation")
    if not simulation:
        return
    rows=[]
    remaining=simulation["requested_qty"]
    for fill in simulation["level_fills"]:
        remaining-=fill["filled_qty"]
        rows.append({"Mức":f"L{fill['level']}","Giá (VND/CP)":float(fill["price"]),"Có sẵn (CP)":fill["available_qty"],"Đã dùng (CP)":fill["filled_qty"],"Còn yêu cầu (CP)":remaining})
    with st.container(key="lg_allocation"):
        st.markdown('<div class="lg-section-title">Phân bổ lệnh theo từng mức giá</div>',unsafe_allow_html=True)
        st.dataframe(rows,hide_index=True,width="stretch")
        if simulation["unfilled_qty"]:
            st.caption(f"{fmt(simulation['unfilled_qty'])} CP còn lại không được gán giá vì mô hình dừng sau L3.")


def book_thresholds(quote, side):
    book_side="ask" if side=="BUY" else "bid"
    quantities=[int(quote.get(f"{book_side}_qty_{level}") or 0) for level in range(1,4)]
    l1=quantities[0]; l12=sum(quantities[:2]); l123=sum(quantities)
    overflow=l123+max(1,int(max(l123,1)*.1))
    return {"L1":l1,"L1–L2":l12,"L1–L3":l123,"Vượt L1–L3":overflow}


def scenario_explanation(first, second):
    start,end=first["Khối lượng (CP)"],second["Khối lượng (CP)"]
    prefix=(f"Khi tăng khối lượng từ {fmt(start)} lên {fmt(end)} CP" if end>start else
            f"Khi giảm khối lượng từ {fmt(start)} xuống {fmt(end)} CP" if end<start else
            f"Với cùng khối lượng {fmt(start)} CP")
    same_price=(first["VWAP"]==second["VWAP"] and first["Impact (bps)"]==second["Impact (bps)"])
    if first["Coverage (%)"]==second["Coverage (%)"]==100 and first["Số mức"]==second["Số mức"]==1 and same_price:
        return prefix+", lệnh vẫn được đáp ứng hoàn toàn tại L1. Giá bình quân và mức chênh lệch giá không thay đổi."
    if second["Coverage (%)"]==100:
        price_note=("Giá bình quân không thay đổi." if same_price else
                    f"VWAP thay đổi từ {fmt(first['VWAP'],1)} lên {fmt(second['VWAP'],1)} VND/CP và impact đạt {fmt(second['Impact (bps)'],2)} bps.")
        return prefix+f", lệnh vẫn được đáp ứng hoàn toàn nhưng sử dụng {second['Số mức']} mức giá. "+price_note
    direction="xuống" if second["Coverage (%)"]<first["Coverage (%)"] else "lên"
    return prefix+f", coverage thay đổi từ {fmt(first['Coverage (%)'],1)}% {direction} {fmt(second['Coverage (%)'],1)}%; còn {fmt(second['Chưa đáp ứng (CP)'])} CP ngoài độ sâu L1–L3."


def scenario_comparison(st, vm, ss):
    """Compare two quantities on the exact same frozen order book."""
    if not vm["trust"]["allowed"] or not vm.get("quote"):
        return
    with st.container(key="lg_scenarios"):
        st.markdown('<div class="lg-section-title">So sánh hai kịch bản khối lượng</div>',unsafe_allow_html=True)
        controls=st.columns([1.2,2.3])
        thresholds=book_thresholds(vm["quote"],ss["trade_side"])
        labels=[f"{name} · {fmt(value)} CP" for name,value in thresholds.items()]
        values=dict(zip(labels,thresholds.values()))
        def use_threshold():
            if ss.get("scenario_threshold") in values:
                ss["scenario_qty"]=values[ss["scenario_threshold"]]
        controls[1].selectbox("Ngưỡng động theo sổ lệnh",labels,key="scenario_threshold",on_change=use_threshold)
        controls[0].number_input("Kịch bản B · CP",min_value=1,max_value=100_000_000,step=100,key="scenario_qty")
        st.caption("Các mốc L1, L1–L2 và L1–L3 được tính trực tiếp từ snapshot đang khóa; mốc vượt book cao hơn tổng độ sâu quan sát 10%.")
        quantities=[int(ss["requested_qty"]),int(ss["scenario_qty"])]
        records=[]
        for label,quantity in zip(("A · hiện tại","B · so sánh"),quantities):
            sim=simulate_sweep(dict(vm["quote"]),ss["trade_side"],quantity)
            records.append({"Kịch bản":label,"Khối lượng (CP)":quantity,"Đáp ứng (CP)":sim["filled_qty"],"Chưa đáp ứng (CP)":sim["unfilled_qty"],"Coverage (%)":round(float(sim["coverage_ratio"]*100),2),"Số mức":sum(fill["filled_qty"]>0 for fill in sim["level_fills"]),"VWAP":float(sim["vwap_filled"]) if sim["vwap_filled"] is not None else None,"Impact (bps)":round(float(sim["slippage_bps"]),3) if sim.get("slippage_bps") is not None else None})
        st.dataframe(records,hide_index=True,width="stretch")
        st.info(scenario_explanation(records[0],records[1]))


def simulation_history(st, ss):
    history=ss.get("simulation_history",[])
    with st.expander(f"Lịch sử kiểm tra trong phiên · {len(history)} kết quả",expanded=False):
        if not history:
            st.caption("Chưa có kết quả. Lịch sử này chỉ lưu trong phiên trình duyệt và không phải lịch sử giao dịch.")
            return
        st.dataframe(list(reversed(history)),hide_index=True,width="stretch")
        import csv, io
        output=io.StringIO(); writer=csv.DictWriter(output,fieldnames=list(history[0])); writer.writeheader(); writer.writerows(history)
        st.download_button("Xuất lịch sử CSV",output.getvalue(),file_name="liquidityguard_simulation_history.csv",mime="text/csv")


def empty(st, message="Chưa đủ dữ liệu để vẽ", detail="Xem Alerts để kiểm tra đơn vị, trạng thái phiên và snapshot."):
    st.markdown(f'<div class="lg-empty"><strong>◇ {escape(message)}</strong><span>{escape(detail)}</span></div>',unsafe_allow_html=True)


def chart_card(st, title, key, fig=None, help_text=None):
    with st.container(key=f"lg_chart_{key}"):
        a,b=st.columns([5,1],gap="small")
        a.markdown(f'<div class="lg-chart-title">{icon("layers")}{escape(title)}</div>',unsafe_allow_html=True)
        with b.popover("ⓘ",help="Công thức và điều kiện dữ liệu",width="content"):
            st.caption(help_text or "Dùng cùng snapshot, chỉ tính trên ba mức L1–L3 đã xác minh.")
        if fig is None:
            empty(st)
        else:
            st.plotly_chart(fig,key=f"plot_{key}",width="stretch",config={"displayModeBar":False,"responsive":True})


def right_rail(st,ss,vm,rows,status,universe):
    with st.container(key="lg_card_quick"):
        st.markdown('<div class="lg-section-title">ϟ Quick Tasks</div>',unsafe_allow_html=True)
        st.button("Kiểm tra một lệnh",key="quick_simulate",width="stretch",on_click=state.navigate,args=(ss,"Dashboard"))
        def replay():
            state.change_mode(ss,"REPLAY"); state.navigate(ss,"Replay")
        st.button("Phát lại một phiên",key="quick_replay",width="stretch",on_click=replay)
        def compare():
            state.navigate(ss,"So sánh mã")
        st.button("So sánh khả năng thực thi",key="quick_compare",width="stretch",on_click=compare)
    with st.container(key="lg_card_watchlist"):
        st.markdown('<div class="lg-section-title">▥ Watchlist</div>',unsafe_allow_html=True)
        from app.market_data import MARKET_DB
        from data.market_catalog import load_latest
        historical=load_latest(MARKET_DB)
        st.caption("Giá đóng cửa SSI đã lưu được ghi REST; book mô phỏng dùng chế độ đang chọn.")
        allowed={row["symbol"] for row in universe}
        favorites=[symbol for symbol in ss["watchlist"] if symbol in allowed]
        if len(favorites)>6:
            page=st.selectbox("Trang yêu thích",list(range((len(favorites)+5)//6)),format_func=lambda x:f"{x+1} / {(len(favorites)+5)//6}",key="watchlist_page",label_visibility="collapsed")
        else:page=0
        for symbol in favorites[page*6:page*6+6]:
            choices=load_quotes(ss["mode"],symbol)
            quote=choices[-1] if choices else None
            view=make_view(quote,ss["mode"],status,ss["trade_side"],ss["requested_qty"])
            board=next((r["board"] for r in universe if r["symbol"]==symbol),"—")
            col,text=st.columns([1.1,1.9])
            col.button(f"☆ {symbol}",key=f"watch_{symbol}",on_click=state.select_symbol,args=(ss,symbol),width="stretch")
            daily=historical.get(symbol)
            if daily:
                from app.market_data import number
                display_price=fmt(number(daily.get("close")))
                detail="REST · "+str(daily.get("trading_date") or "—")
            else:
                display_price=fmt(view["metrics"].get("mid_price"))
                detail=("DEMO · " if ss["mode"]=="SYNTHETIC_TEST" else "")+local_time(quote.get("quote_time_vn"),True) if quote else "Chưa có dữ liệu giao dịch"
            text.markdown(f'<div class="lg-subtle" style="text-align:right">{board} · {display_price}<br>{escape(detail)}</div>',unsafe_allow_html=True)
        st.caption(f"{len(favorites)} mã yêu thích · trong phạm vi {len(allowed)} mã đã capture")
        if ss["page"] != "Dashboard":
            st.button("Mở danh mục thị trường",key="watchlist_all_market",width="stretch",on_click=state.navigate,args=(ss,"Market Pulse"))
    with st.container(key="lg_card_session"):
        points=history_points(rows,ss["mode"],status)
        start=rows[0].get("quote_time_vn") if rows else None; end=rows[-1].get("quote_time_vn") if rows else None
        from app.view_models import parse_time
        span=(parse_time(end)-parse_time(start)).total_seconds() if start and end and parse_time(start) and parse_time(end) else 0
        avg_spread=sum(p["spread_bps"] for p in points)/len(points) if points else None
        obi_points=[p["obi_3"] for p in points if p.get("obi_3") is not None]
        avg_obi=sum(obi_points)/len(obi_points) if obi_points else None
        st.markdown('<div class="lg-section-title">▣ Session Snapshot</div>',unsafe_allow_html=True)
        st.caption(f"Cửa sổ quan sát {fmt(span)} giây")
        for label,value in [("Thời gian",f"{local_time(start,True)} → {local_time(end,True)}"),("Avg. spread",fmt(avg_spread,2)+" bps"),("Avg. OBI",fmt(avg_obi,3)),("Snapshot hợp lệ",f"{len(points)}/{len(rows)}")]:
            st.markdown(f'<div class="lg-health"><span>{label}</span><b>{value}</b></div>',unsafe_allow_html=True)
    with st.container(key="lg_card_health"):
        st.markdown('<div class="lg-section-title">♧ Data Health</div>',unsafe_allow_html=True)
        quote=vm["quote"] or {}
        for label,value in [("Nguồn","SSI FastConnect"),("Chế độ",ss["mode"]),("WS",str(status.get("state","offline")).upper()),("Giá",quote.get("price_unit","—")),("Khối lượng",quote.get("quantity_unit","—")),("Phiên",quote.get("market_phase") or "UNKNOWN"),("Book", "Hợp lệ" if quote.get("is_valid_book") else "Chưa xác minh"),("Quote age",fmt(vm["trust"]["age_seconds"])+" s"),("Cập nhật",local_time(quote.get("quote_time_vn"),True))]:
            st.markdown(f'<div class="lg-health"><span>{label}</span><b>{escape(str(value))}</b></div>',unsafe_allow_html=True)
        st.button("Chi tiết Data Trust  ›",key="open_trust",width="stretch",on_click=state.navigate,args=(ss,"Alerts"))


def execution_sidebar(st, ss):
    """Locked-spec navigation used only by Execution Lab."""
    with st.container(key="lg_exec_sidebar"):
        st.markdown(
            '<div class="lg-exec-brand"><div><strong>LiquidityGuard</strong><span>Liquidity Intelligence for<br>Smarter Execution</span></div></div>',
            unsafe_allow_html=True,
        )
        entries = [
            ("⌂", "Tổng quan", "Dashboard"),
            ("▷", "Replay phiên", "Replay"),
            ("▥", "So sánh mã", "Charts"),
            ("♧", "Data Trust", "Alerts"),
            ("♢", "Cảnh báo", "Alerts"),
            ("⚙", "Cài đặt", "Settings"),
        ]
        seen = set()
        for index, (glyph, label, page) in enumerate(entries):
            key = f"nav_{page}" if page not in seen else f"exec_nav_{index}_{page}"
            seen.add(page)
            st.button(
                f"{glyph}   {label}", key=key,
                type="primary" if ss["page"] == page and (page != "Alerts" or label == "Data Trust") else "tertiary",
                on_click=state.navigate, args=(ss, page), width="stretch",
            )
        st.markdown('<div class="lg-exec-clouds"><i></i><i></i><i></i></div>', unsafe_allow_html=True)


def execution_topbar(st, ss, universe):
    """Mode/search/date/session controls sharing the global workspace state."""
    from app.view_models import parse_time
    symbols = [row["symbol"] for row in universe]
    rows = load_quotes(ss["mode"], ss["selected_symbol"])
    dates = sorted({parse_time(row.get("quote_time_vn") or row.get("received_at_utc")).date().isoformat()
                    for row in rows if parse_time(row.get("quote_time_vn") or row.get("received_at_utc"))})
    with st.container(key="lg_exec_topbar"):
        cols = st.columns([2.45, 2.15, 1.35, 1.0, .45, 1.05], gap="small")
        ss["exec_mode"] = ss["mode"]
        cols[0].segmented_control(
            "Mode", ["LIVE", "REPLAY"], key="exec_mode",
            on_change=lambda: state.change_mode(ss, ss["exec_mode"] or "REPLAY"),
            label_visibility="collapsed",
        )
        if ss["selected_symbol"] not in symbols and symbols:
            state.select_symbol(ss, symbols[0])
        ss["exec_search"] = ss["selected_symbol"]
        cols[1].selectbox(
            "Tìm mã", symbols, key="exec_search", label_visibility="collapsed",
            on_change=lambda: state.select_symbol(ss, ss["exec_search"]),
        )
        if ss["mode"] == "REPLAY" and dates:
            if ss.get("selected_date") not in dates:
                ss["selected_date"] = dates[-1]
            ss["exec_date"] = ss["selected_date"]
            cols[2].selectbox(
                "Ngày", dates, key="exec_date", label_visibility="collapsed",
                format_func=lambda value: datetime.fromisoformat(value).strftime("%d/%m/%Y"),
                on_change=lambda: ss.update(selected_date=ss["exec_date"], snapshot_id=None, simulation_record=None),
            )
        else:
            latest = dates[-1] if dates else datetime.now(VN).date().isoformat()
            cols[2].markdown(f'<div class="lg-exec-date">▣ {datetime.fromisoformat(latest):%d/%m/%Y}</div>', unsafe_allow_html=True)
        ss["exec_session"] = ss.get("selected_session", "Cả ngày")
        cols[3].selectbox(
            "Phiên", ["Cả ngày", "Phiên sáng", "Phiên chiều"], key="exec_session",
            label_visibility="collapsed", on_change=lambda: state.change_session(ss, ss["exec_session"]),
        )
        cols[4].button("♢", key="exec_bell", help="Cảnh báo dữ liệu", on_click=state.navigate, args=(ss, "Alerts"), width="stretch")
        cols[5].markdown('<div class="lg-exec-greeting"><b>Xin chào!</b><span>SSI · Chỉ đọc</span></div>', unsafe_allow_html=True)


def execution_hero(st, vm, ss):
    mode_label = escape(vm["trust"]["label"])
    st.markdown(
        f'''<section class="lg-exec-hero">
          <div class="lg-exec-hero-copy"><h1>Execution Lab</h1>
          <p>Hiểu thanh khoản và kiểm chứng quyết định giao dịch:<br><b>Liệu một lệnh có thể được đáp ứng trong 3 mức giá?</b></p>
          <div class="lg-exec-tags"><span>⚡ Ước tính khả năng đáp ứng</span><span>◎ Đo tác động giá</span><span>◈ Hỗ trợ quyết định</span></div>
          <small>{escape(ss['selected_symbol'])} · {mode_label}</small></div>
          <i class="cloud c1"></i><i class="cloud c2"></i>
        </section>''', unsafe_allow_html=True,
    )


def execution_controls(st, vm, ss, universe):
    symbols = [row["symbol"] for row in universe]
    with st.container(key="lg_exec_controls"):
        cols = st.columns([1.55, 1.45, 1.35, 1.55, 1.65], gap="small")
        cols[0].markdown('<div class="lg-exec-control-title">◎ <b>Mô phỏng lệnh</b></div>', unsafe_allow_html=True)
        ss["exec_side"] = ss["trade_side"]
        def side_changed():
            ss["trade_side"] = ss["exec_side"] or "BUY"
            ss.pop("simulation_record", None)
        cols[1].segmented_control("Chiều", ["BUY", "SELL"], key="exec_side", on_change=side_changed, label_visibility="collapsed")
        ss["exec_symbol"] = ss["selected_symbol"]
        cols[2].selectbox("Mã", symbols, key="exec_symbol", on_change=lambda: state.select_symbol(ss, ss["exec_symbol"]), label_visibility="collapsed")
        ss["exec_quantity"] = int(ss["requested_qty"])
        def quantity_changed():
            ss["requested_qty"] = int(ss["exec_quantity"])
            ss.pop("simulation_record", None)
        cols[3].number_input("Khối lượng (CP)", min_value=1, max_value=100_000_000, step=1, key="exec_quantity", on_change=quantity_changed, label_visibility="collapsed")
        def freeze():
            ss["simulation_record"] = {
                "snapshot_id": vm["snapshot_id"], "quote": dict(vm["quote"]),
                "mode": vm["mode"], "symbol": ss["selected_symbol"],
                "side": ss["trade_side"], "quantity": int(ss["requested_qty"]),
            }
        cols[4].button("▷  Mô phỏng ngay", key="exec_run_simulation", type="primary", disabled=not vm["trust"]["allowed"], on_click=freeze, width="stretch")


def execution_results(st, vm, ss):
    sim = vm.get("simulation")
    values = {
        "VWAP": fmt(sim.get("vwap_filled"), 1) if sim else "—",
        "Đáp ứng · CP": fmt(sim.get("filled_qty")) if sim else "—",
        "Chưa đáp ứng · CP": fmt(sim.get("unfilled_qty")) if sim else "—",
        "Price impact · bps": fmt(sim.get("slippage_bps"), 2) if sim and sim.get("slippage_bps") is not None else "—",
        "Coverage": fmt(sim.get("coverage_ratio") * 100, 1) + "%" if sim else "—",
    }
    cells = ''.join(f'<div><span>{escape(label)}</span><b>{escape(value)}</b></div>' for label, value in values.items())
    st.markdown(f'<section class="lg-exec-results"><header>◈ <b>Kết quả mô phỏng</b><small>Không phải lệnh thật</small></header>{cells}</section>', unsafe_allow_html=True)


def execution_insight(st, vm, ss):
    sim = vm.get("simulation")
    if not sim:
        reasons = " · ".join(vm["trust"].get("reasons") or ["Snapshot chưa đủ điều kiện"])
        text = f"Không thể mô phỏng snapshot này: {reasons}. Có thể xem dữ liệu quan sát hoặc chuyển sang REPLAY hợp lệ."
        notes = ["Mô phỏng đang khóa", "Không tự điền market phase", "Không dự đoán L4"]
        tone = "blocked"
    else:
        side = "mua" if sim["side"] == "BUY" else "bán"
        coverage = fmt(sim["coverage_ratio"] * 100, 1)
        text = f"Với lệnh {side} giả định {fmt(sim['requested_qty'])} CP {ss['selected_symbol']}, sổ lệnh L1–L3 ghi nhận khả năng đáp ứng {coverage}% ({fmt(sim['filled_qty'])} CP)."
        if sim["unfilled_qty"]:
            text += f" Còn {fmt(sim['unfilled_qty'])} CP chưa đáp ứng trong phạm vi quan sát; không ước lượng giá L4."
        else:
            text += " Toàn bộ khối lượng nằm trong độ sâu L1–L3 đang quan sát."
        levels = sum(fill["filled_qty"] > 0 for fill in sim["level_fills"])
        notes = [f"Dùng {levels} mức giá", f"Impact {fmt(sim.get('slippage_bps'),2)} bps", "Không bảo đảm khớp thật"]
        tone = "ok" if not sim["unfilled_qty"] else "warning"
    note_html = ''.join(f'<span>✓ {escape(note)}</span>' for note in notes)
    st.markdown(f'<section class="lg-exec-insight {tone}"><div class="bulb">◉</div><p>{escape(text)}</p><aside>{note_html}</aside></section>', unsafe_allow_html=True)


def execution_right_rail(st, ss, vm, rows, status, universe):
    from app.market_data import MARKET_DB
    from data.market_catalog import load_latest
    from app.view_models import observation_history_points, history_points, parse_time
    historical = load_latest(MARKET_DB)
    allowed = {row["symbol"] for row in universe}
    favorites = [symbol for symbol in ss["watchlist"] if symbol in allowed][:5]
    with st.container(key="lg_exec_watchlist"):
        head = st.columns([3, 1])
        head[0].markdown('<div class="lg-exec-rail-title">☆ Watchlist của bạn</div>', unsafe_allow_html=True)
        head[1].button("Xem tất cả", key="exec_watch_all", on_click=state.navigate, args=(ss, "Market Pulse"), width="stretch")
        st.caption("Giá REST đã lưu; trạng thái book theo mode đang chọn.")
        for symbol in favorites:
            quote_rows = load_quotes(ss["mode"], symbol)
            quote = quote_rows[-1] if quote_rows else None
            view = make_view(quote, ss["mode"], status, ss["trade_side"], ss["requested_qty"])
            summary = historical.get(symbol, {})
            price = summary.get("close")
            label = "Đạt gate" if view["trust"]["allowed"] else "Chưa đánh giá"
            cols = st.columns([1.1, 1, 1.35])
            cols[0].button(f"☆ {symbol}", key=f"exec_watch_{symbol}", on_click=state.select_symbol, args=(ss, symbol), width="stretch")
            cols[1].markdown(f'<b class="lg-exec-watch-price">{fmt(price) if price is not None else "—"}</b>', unsafe_allow_html=True)
            provenance = "REST · " + str(summary.get("trading_date") or "—") if summary else "Không có giá REST"
            cols[2].markdown(f'<span class="lg-exec-watch-state">{escape(label)}</span><small>{escape(provenance)}</small>', unsafe_allow_html=True)
    with st.container(key="lg_exec_session"):
        valid = history_points(rows, ss["mode"], status)
        observed = observation_history_points(rows)
        start = rows[0].get("quote_time_vn") if rows else None
        end = rows[-1].get("quote_time_vn") if rows else None
        span = (parse_time(end) - parse_time(start)).total_seconds() if start and end and parse_time(start) and parse_time(end) else 0
        spreads = [point["spread_bps"] for point in observed if point.get("spread_bps") is not None]
        obis = [point["obi_3"] for point in observed if point.get("obi_3") is not None]
        st.markdown('<div class="lg-exec-rail-title">▥ Session Snapshot</div>', unsafe_allow_html=True)
        st.caption("Tổng quan phạm vi dữ liệu đang chọn")
        for label, value in [
            ("Thời gian", f"{local_time(start,True)} – {local_time(end,True)}"),
            ("Cửa sổ quan sát", f"{fmt(span)} giây"),
            ("Avg. spread", fmt(sum(spreads)/len(spreads),2)+" bps" if spreads else "—"),
            ("Avg. OBI", fmt(sum(obis)/len(obis),3) if obis else "—"),
            ("Snapshot đạt điều kiện", f"{len(valid)} / {len(rows)}"),
        ]:
            st.markdown(f'<div class="lg-exec-row"><span>{escape(label)}</span><b>{escape(value)}</b></div>', unsafe_allow_html=True)
    with st.container(key="lg_exec_trust"):
        quote = vm.get("quote") or {}
        synthetic = ss["mode"] == "SYNTHETIC_TEST"
        checks = [
            (quote.get("price_unit") == "VND_PER_SHARE" and quote.get("quantity_unit") == "SHARES", "Đơn vị fixture TEST" if synthetic else "Đơn vị SSI đã xác minh"),
            (bool(quote.get("complete_book_verified")), "Book fixture hoàn chỉnh" if synthetic else "Snapshot full-book"),
            (quote.get("market_phase") == "LO" if synthetic else quote.get("market_phase_source") == "SSI_MARKET_FLAG", "Phase fixture TEST" if synthetic else "market.flag đúng snapshot"),
            (bool(quote.get("raw_event_id")), "Fixture lineage tồn tại" if synthetic else "Raw lineage tồn tại"),
            (status.get("state") == "online" if ss["mode"] == "LIVE" else True, "Kết nối phù hợp mode"),
        ]
        st.markdown(f'<div class="lg-exec-rail-title">♧ Data Trust <em>{escape(vm["trust"]["label"])}</em></div>', unsafe_allow_html=True)
        for passed, label in checks:
            st.markdown(f'<div class="lg-exec-check {"pass" if passed else "fail"}">{"✓" if passed else "!"} {escape(label)}</div>', unsafe_allow_html=True)
        st.button("Chi tiết Data Trust", key="exec_open_trust", on_click=state.navigate, args=(ss, "Alerts"), width="stretch")
