"""Seven functional workspace pages built from the existing backend."""
from __future__ import annotations
from copy import deepcopy
from decimal import Decimal
import csv
import io
import json
from pathlib import Path
from app import charts, state
from app.components import (
    chart_card, empty, fmt, hero, kpis, trade_strip,
    decision_panel, allocation_table, scenario_comparison, simulation_history,
    execution_hero, execution_controls, execution_results,
    execution_insight, execution_right_rail,
)
from app.view_models import ROOT, local_time, make_view, history_points, is_observable_book, observation_history_points, load_quotes, parse_time
from finance.explain import explain


def dashboard(st,ss,vm,rows,status):
    # This marker scopes the full-height purple workspace to Dashboard only.
    st.markdown('<div class="lg-dashboard-surface" aria-hidden="true"></div>', unsafe_allow_html=True)
    if not vm["quote"]:
        from app.market_data import render_selected
        render_selected(st,ss,key="dashboard_actual_market")
    frozen=ss.get("simulation_record")
    has_run=bool(frozen and frozen.get("mode")==ss["mode"] and frozen.get("symbol")==ss["selected_symbol"])
    if has_run:
        vm=make_view(frozen["quote"],frozen["mode"],status,frozen["side"],frozen["quantity"],stale_seconds=ss["stale_seconds"])
    hero(st,vm,ss)
    trade_strip(st,vm,ss)
    decision_panel(st,vm,ss,has_run=has_run)
    quote,sim=vm["quote"],vm["simulation"] if has_run else None
    enabled=vm["trust"]["allowed"]
    observable=is_observable_book(quote)
    if not enabled:
        reasons=" · ".join(vm["trust"].get("reasons") or ["Snapshot chưa vượt qua Data Trust"])
        if observable:
            st.warning(f"Mô phỏng đang bị khóa: {reasons}. Biểu đồ quan sát book vẫn được hiển thị và không được xem là LIVE đã xác minh phase.")
        else:
            st.warning(f"Biểu đồ sổ lệnh đang bị khóa: {reasons}")
        if ss["mode"]=="LIVE" and rows:
            st.button(
                "Mở snapshot hợp lệ đã lưu ở REPLAY", key="dashboard_open_valid_replay",
                on_click=state.change_mode, args=(ss,"REPLAY"), type="primary",
            )
    if has_run:
        allocation_table(st,vm)
        scenario_comparison(st,vm,ss)
    cols=st.columns(3,gap="small")
    with cols[0]: chart_card(st,"Depth Mirror · Quan sát","depth",charts.depth(quote) if observable else None, "Được vẽ khi book, đơn vị và ba mức hợp lệ. Thiếu market.flag vẫn được ghi rõ và tiếp tục khóa mô phỏng.")
    with cols[1]:
        chart_card(st,"Sweep Allocation","sweep",charts.sweep(sim) if sim else None,"Tím: L1/giá tốt nhất · tím nhạt: L2 · cát: L3 · hồng: phần chưa đáp ứng. Tổng các phần bằng đúng khối lượng yêu cầu.")
        st.markdown('<div class="lg-sweep-legend"><span class="l1">L1 · giá tốt nhất</span><span class="l2">L2</span><span class="l3">L3</span><span class="missing">Chưa đáp ứng</span></div>',unsafe_allow_html=True)
    with cols[2]: chart_card(st,"Coverage Curve","coverage",charts.curve(quote,ss["trade_side"],ss["requested_qty"]) if enabled and has_run else None,"Coverage = min(depth, Q) / Q × 100. Giữ book cố định: coverage không tăng khi Q tăng.")
    points=observation_history_points(rows)
    with st.expander("Phân tích hỗ trợ · Spread, OBI và depth theo thời gian",expanded=False):
        kpis(st,vm,ss)
        cols=st.columns(2,gap="small")
        enough=len(points)>=2
        with cols[0]: chart_card(st,"Spread Timeline · Quan sát","spread",charts.timeline(points,"spread_bps") if enough else None,"Cần ít nhất hai snapshot. Chuỗi quan sát không thay thế market phase và bị ngắt tại gap lớn hơn 60 giây.")
        with cols[1]: chart_card(st,"OBI Timeline · Quan sát","obi",charts.timeline(points,"obi_3",bar=True) if enough else None,"Cần ít nhất hai snapshot. OBI chỉ mô tả lượng chờ, không phải tín hiệu mua/bán.")
        chart_card(st,"Bid / Ask Depth Timeline · Quan sát","dashboard_depth_timeline",charts.timeline(points,"bid_depth_3",second="ask_depth_3") if enough else None,"So sánh độ sâu hai phía theo thời gian; không suy diễn xác suất khớp.")
    simulation_history(st,ss)
    with st.expander("ⓘ Công thức & giới hạn mô phỏng"):
        if sim: st.info(explain(vm["metrics"],sim))
        st.write("Mua quét Ask1 → Ask3; bán quét Bid1 → Bid3. VWAP chỉ tính trên lượng đáp ứng; phần còn thiếu không có giá ngoại suy. Mô hình chưa bao gồm hàng đợi, phí, thuế và biến động trong khi thực hiện.")
        st.caption(f"Snapshot ID: {vm['snapshot_id'] or '—'} · {local_time((quote or {}).get('quote_time_vn'))} UTC+7")


def simulator(st,ss,vm,rows,status,universe):
    """Locked Execution Lab: one snapshot drives every result and chart."""
    frozen=ss.get("simulation_record")
    if (frozen and frozen.get("mode")==ss["mode"] and frozen.get("symbol")==ss["selected_symbol"]
            and frozen.get("snapshot_id")==vm["snapshot_id"]):
        vm=make_view(frozen["quote"],frozen["mode"],status,frozen["side"],frozen["quantity"],stale_seconds=ss["stale_seconds"])
    main,right=st.columns([986,415],gap="small")
    with main:
        execution_hero(st,vm,ss)
        execution_controls(st,vm,ss,universe)
        execution_results(st,vm,ss)
        execution_insight(st,vm,ss)
        quote,sim=vm.get("quote"),vm.get("simulation")
        observable=is_observable_book(quote)
        points=observation_history_points(rows)
        first=st.columns(3,gap="small")
        with first[0]: chart_card(st,"Depth Mirror · Quan sát","exec_depth",charts.depth(quote) if observable else None,"Giá và khối lượng L1–L3 của cùng snapshot; [0,0] là mức trống.")
        with first[1]: chart_card(st,"Sweep Allocation","exec_sweep",charts.sweep(sim) if sim else None,"L1–L3 và phần chưa đáp ứng; tổng các phần bằng đúng Q.")
        with first[2]: chart_card(st,"Coverage Curve","exec_coverage",charts.curve(quote,vm["side"],vm["quantity"]) if sim else None,"Coverage không tăng khi Q tăng trên cùng book; đường dọc là Q đang chọn.")
        second=st.columns(2,gap="small")
        with second[0]: chart_card(st,"Spread Timeline · Quan sát","exec_spread",charts.timeline(points,"spread_bps") if points else None,"Spread bps của cùng mã/mode/cửa sổ; đường ngắt tại gap lớn hơn 60 giây.")
        with second[1]: chart_card(st,"OBI Timeline · Quan sát","exec_obi",charts.timeline(points,"obi_3",bar=True) if points else None,"OBI trong [-1,1]; không phải tín hiệu mua hoặc bán.")
        with st.expander("▣  Công thức & giới hạn mô phỏng",expanded=False):
            st.markdown("""
            **Spread:** `Ask1 − Bid1`; **Spread bps:** `Spread / Mid × 10.000`  
            **Depth₃:** `Σ Qty(L1…L3)`; **OBI:** `(BidDepth₃ − AskDepth₃) / (BidDepth₃ + AskDepth₃)`  
            **Coverage:** `Filled / Q × 100%`; **VWAP filled:** `Σ(Priceᵢ × Filledᵢ) / Filled`  
            **Impact BUY:** `(VWAP − Ask1) / Ask1 × 10.000`; **Impact SELL:** `(Bid1 − VWAP) / Bid1 × 10.000`.

            Mô hình không gồm queue priority, thanh khoản ẩn, thay đổi book trong khi giả lập, phí và thuế. Phần chưa đáp ứng không được ngoại suy sang L4.
            """)
            q=vm.get("quote") or {}; sim=vm.get("simulation")
            st.caption(f"Nguồn: SSI FastConnect · mode {vm['mode']} · snapshot {vm['snapshot_id'] or '—'} · {local_time(q.get('quote_time_vn'))} UTC+7 · policy verification v1")
            if sim:
                payload={"provider":"SSI_FASTCONNECT","mode":vm["mode"],"symbol":ss["selected_symbol"],"snapshot_id":vm["snapshot_id"],"quote_time":q.get("quote_time_vn"),"side":sim["side"],"Q":sim["requested_qty"],"filled":sim["filled_qty"],"unfilled":sim["unfilled_qty"],"VWAP":sim["vwap_filled"],"coverage":sim["coverage_ratio"],"impact":sim["slippage_bps"],"evidence":q.get("unit_evidence_ref"),"validation":vm["trust"]["label"]}
                downloads=st.columns(2)
                downloads[0].download_button("↓ Xuất JSON",json.dumps(payload,ensure_ascii=False,indent=2,default=str),file_name=f"{vm['mode']}_{ss['selected_symbol']}_simulation.json",mime="application/json",width="stretch")
                buffer=io.StringIO(); writer=csv.DictWriter(buffer,fieldnames=list(payload)); writer.writeheader(); writer.writerow(payload)
                downloads[1].download_button("↓ Xuất CSV",buffer.getvalue(),file_name=f"{vm['mode']}_{ss['selected_symbol']}_simulation.csv",mime="text/csv",width="stretch")
    with right:
        execution_right_rail(st,ss,vm,rows,status,universe)


def market_pulse(st,ss,vm,rows,status,universe):
    from statistics import median
    from app.market_data import (
        MARKET_DB, availability, compact_money, liquidity_context, market_rows,
        render_selected, resolve_market_database,
    )
    from data.market_catalog import load_latest
    from data.ohlc_history import resolve_history_path
    from app.view_models import resolve_quote_database

    compact_replay=ROOT/"data_sample/ssi_compact_replay.sqlite"
    market_quote_db=compact_replay if ss["mode"]=="REPLAY" and compact_replay.is_file() else resolve_quote_database(ss["mode"])

    @st.cache_data(show_spinner=False)
    def indexed_counts(signature,quote_database):return availability(database=quote_database)

    data_paths=[
        market_quote_db,
        resolve_market_database(),
        resolve_history_path(ROOT/"data/processed/ohlc_history.jsonl",ROOT/"data_sample/ssi_ohlc_history.jsonl.gz"),
    ]
    signature=tuple((str(p),p.stat().st_mtime_ns,p.stat().st_size) for p in data_paths if p.exists())
    counts=indexed_counts(signature,str(market_quote_db))
    latest=load_latest(MARKET_DB)
    all_rows=market_rows(universe,latest,counts)
    context=liquidity_context(database=market_quote_db,trading_date=ss.get("selected_date"),mode=ss["mode"],status=status)
    for row in all_rows:
        quote=context["rows"].get(row["Mã"])
        row.update({
            "Spread (bps)":float(quote["spread_bps"]) if quote and quote.get("spread_bps") is not None else None,
            "Bid Depth L3":int(quote["bid_depth_3"]) if quote and quote.get("bid_depth_3") is not None else None,
            "Ask Depth L3":int(quote["ask_depth_3"]) if quote and quote.get("ask_depth_3") is not None else None,
            "OBI":float(quote["obi_3"]) if quote and quote.get("obi_3") is not None else None,
            "Data Trust":quote.get("data_trust") if quote else "NO_CONTEXT",
            "Snapshot":local_time(quote.get("quote_time_vn"),True) if quote else "—",
        })
    nstocks=sum(row["Loại"]=="Stock" for row in all_rows)
    traded=sum(row["Mã"] in latest for row in all_rows)
    capture_date=universe[0].get("capture_date","—") if universe else "—"
    board_counts={name:sum(row["Sàn"]==name for row in all_rows) for name in ("HOSE","HNX","UPCOM")}

    with st.container(key="lg_market_shell"):
        st.markdown(f"""
        <section class="lg-market-hero">
          <div class="lg-market-hero-copy">
            <small>SSI MARKET INTELLIGENCE</small>
            <h1>Market Pulse</h1>
            <p>Khám phá và sàng lọc chất lượng thanh khoản cổ phiếu từ cùng một ngữ cảnh thời gian SSI.</p>
          </div>
          <div class="lg-market-context"><span>SSI · {context['minute'] or 'NO_DATA'}</span><strong>{len(context['valid']):,} mã hợp lệ</strong><small>{len(context['rows']):,} mã có quote · phạm vi thu {nstocks:,} mã · {capture_date}</small></div>
        </section>
        """,unsafe_allow_html=True)

        valid=list(context["valid"].values())
        median_spread=median([float(row["spread_bps"]) for row in valid]) if valid else None
        median_depth=median([int(row["bid_depth_3"])+int(row["ask_depth_3"]) for row in valid]) if valid else None
        median_obi=median([float(row["obi_3"]) for row in valid]) if valid else None
        stats=[
            ("k1","✓","Mã đủ điều kiện phân tích",f"{len(valid):,}","Data Trust trong cùng context"),
            ("k2","↔","Spread trung vị",f"{median_spread:,.2f} bps" if median_spread is not None else "—","Chỉ snapshot hợp lệ"),
            ("k3","▤","Tổng độ sâu L3 trung vị",f"{median_depth:,.0f} CP" if median_depth is not None else "—","Bid + Ask · không thay thế cân bằng hai phía"),
            ("k4","⚖","OBI trung vị",f"{median_obi:+.3f}" if median_obi is not None else "—","Mất cân bằng lệnh chờ · không phải tín hiệu"),
        ]
        st.markdown('<div class="lg-market-stats">'+"".join(
            f'<article class="lg-market-stat {tone}"><header><b>{glyph}</b><span>{label}</span></header><strong>{value}</strong><small>{note}</small></article>'
            for tone,glyph,label,value,note in stats
        )+'</div>',unsafe_allow_html=True)

        with st.container(key="lg_market_filters"):
            st.markdown('<div class="lg-market-section-head"><div><small>KHÁM PHÁ</small><h2>Một bộ lọc cho toàn bộ Market Pulse</h2></div><p>Lọc một lần; bản đồ, bảng và danh sách chi tiết dùng cùng phạm vi.</p></div>',unsafe_allow_html=True)
            kinds=["Stock","ALL"]+sorted({r["Loại"] for r in all_rows if r["Loại"] not in {"Stock","ALL"}})
            filter_a=st.columns([1,1,1,1.35,2.4],gap="small")
            kind=filter_a[0].selectbox("Loại mã",kinds,format_func=lambda value:"Cổ phiếu" if value=="Stock" else "Tất cả loại" if value=="ALL" else value,key="w_type")
            board=filter_a[1].selectbox("Sàn",["Tất cả","HOSE","HNX","UPCOM"],key="w_board")
            group=filter_a[2].selectbox("Rổ chỉ số",["Tất cả","VN30"],key="w_group")
            base=[r for r in all_rows if (kind=="ALL" or r["Loại"]==kind) and (board=="Tất cả" or r["Sàn"]==board) and (group=="Tất cả" or r["Rổ chỉ số"]==group)]
            sectors=sorted({r["Ngành"] for r in base})
            if ss.get("w_sector") not in ["Tất cả"]+sectors:ss["w_sector"]="Tất cả"
            sector=filter_a[3].selectbox("Ngành",["Tất cả"]+sectors,key="w_sector")
            query=filter_a[4].text_input("Tìm mã, doanh nghiệp hoặc ngành",key="market_search",placeholder="HPG, thực phẩm, thép…").strip().casefold()
            filter_b=st.columns([1.2,1.2,2.6],gap="small")
            hide_empty=filter_b[0].toggle("Có dữ liệu giao dịch",value=False,key="market_hide_empty")
            trusted_only=filter_b[1].toggle("Data Trust hợp lệ",value=False,key="market_trusted_only")
            table_mode=filter_b[2].segmented_control("Chế độ bảng",["Thanh khoản L3","Tổng quan giao dịch"],default="Thanh khoản L3",key="market_table_mode")
            filtered=[row for row in base if (sector=="Tất cả" or row["Ngành"]==sector)]
            if query:filtered=[r for r in filtered if query in " ".join([r["Mã"],r["Tên doanh nghiệp"],r["Ngành"]]).casefold()]
            if hide_empty:filtered=[row for row in filtered if row["Mã"] in latest]
            if trusted_only:filtered=[row for row in filtered if row["Data Trust"] in {"REPLAY_VALID","LIVE_VALID"}]
            st.markdown(f"""
            <div class="lg-market-scope">
              <span><b>{len(filtered):,}</b> mã đang hiển thị</span>
              <span>HOSE <b>{board_counts['HOSE']:,}</b></span>
              <span>HNX <b>{board_counts['HNX']:,}</b></span>
              <span>UPCoM <b>{board_counts['UPCOM']:,}</b></span>
              <em>Context: {context['minute'] or 'NO_DATA'} · {len(valid):,} mã vượt Data Trust</em>
            </div>
            """,unsafe_allow_html=True)

        with st.container(key="lg_market_catalog"):
            st.markdown('<div class="lg-market-section-head compact"><div><small>MARKET CATALOG</small><h2>Danh mục cổ phiếu</h2></div><p>Chọn một dòng để mở sổ lệnh và lịch sử thật của mã.</p></div>',unsafe_allow_html=True)
            def choose_row():
                event=ss.get("market_table",{})
                selection=event.get("selection",{})
                positions=selection.get("rows",[])
                if positions and positions[0]<len(filtered):state.select_symbol(ss,filtered[positions[0]]["Mã"])
            if table_mode=="Tổng quan giao dịch":
                display=[{"Mã":r["Mã"],"Sàn":r["Sàn"],"Giá đóng cửa":r["Giá đóng cửa SSI"],"Ngày giá":r["Ngày giao dịch"],
                          "Thay đổi":("🟢 ▲ " if (r["Thay đổi %"] or 0)>0 else "🔴 ▼ " if (r["Thay đổi %"] or 0)<0 else "⚪ ")+(f'{r["Thay đổi %"]:+.2f}%' if r["Thay đổi %"] is not None else "—"),
                          "KL khớp · CP":r["KL khớp SSI"],"GTGD":compact_money(r["GTGD SSI"]),"Ngành":r["Ngành"]} for r in filtered]
                order=["Mã","Sàn","Giá đóng cửa","Ngày giá","Thay đổi","KL khớp · CP","GTGD","Ngành"]
            else:
                display=[{"Mã":r["Mã"],"Sàn":r["Sàn"],"Giá đóng cửa":r["Giá đóng cửa SSI"],"Ngày giá":r["Ngày giao dịch"],"Spread · bps":r["Spread (bps)"],"Bid Depth L3 · CP":r["Bid Depth L3"],"Ask Depth L3 · CP":r["Ask Depth L3"],"OBI":r["OBI"],"Data Trust":r["Data Trust"],"Snapshot":r["Snapshot"]} for r in filtered]
                order=["Mã","Sàn","Giá đóng cửa","Ngày giá","Spread · bps","Bid Depth L3 · CP","Ask Depth L3 · CP","OBI","Data Trust","Snapshot"]
            st.dataframe(display,key="market_table",on_select=choose_row,selection_mode="single-row",height=430,hide_index=True,width="stretch",column_order=order,column_config={
                "Giá đóng cửa":st.column_config.NumberColumn(format="localized"),"Spread · bps":st.column_config.NumberColumn(format="%.2f"),
                "Bid Depth L3 · CP":st.column_config.NumberColumn(format="localized"),"Ask Depth L3 · CP":st.column_config.NumberColumn(format="localized"),"OBI":st.column_config.NumberColumn(format="%.3f"),
                "GTGD":st.column_config.TextColumn(help="Giá trị giao dịch đã rút gọn; bản CSV giữ giá trị VND đầy đủ."),
            })
            actions=st.columns(2)
            actions[0].button("↻ Cập nhật từ kho đã thu",key="refresh_market",on_click=lambda:None,width="stretch")
            buffer=io.StringIO()
            if filtered:
                export=csv.DictWriter(buffer,fieldnames=list(filtered[0]));export.writeheader();export.writerows(filtered)
            actions[1].download_button("↓ Xuất danh mục đang lọc",buffer.getvalue(),file_name="SSI_HISTORICAL_REST_market.csv",mime="text/csv",width="stretch")
            with st.expander("☆ Quản lý danh sách theo dõi"):
                st.multiselect("Watchlist theo dõi",list(dict.fromkeys(r["symbol"] for r in universe)),key="watchlist",max_selections=50)
                st.caption("Watchlist chỉ phục vụ giao diện; collector streaming chạy độc lập theo SSI_COLLECTION_SCOPE.")

        filtered_symbols={row["Mã"] for row in filtered}
        map_rows=[{**row,"symbol":symbol,"board":next((item["Sàn"] for item in all_rows if item["Mã"]==symbol),"—")} for symbol,row in context["valid"].items() if symbol in filtered_symbols]
        with st.container(key="lg_market_map"):
            st.markdown('<div class="lg-market-section-head compact"><div><small>LIQUIDITY MAP</small><h2>Bản đồ thanh khoản thị trường</h2></div><p>Mỗi điểm là một mã trong cùng context và bộ lọc; kích thước phản ánh phía depth nhỏ hơn, màu phản ánh OBI.</p></div>',unsafe_allow_html=True)
            map_figure=charts.liquidity_map(map_rows)
            if map_figure:
                event=st.plotly_chart(map_figure,key="market_liquidity_map",width="stretch",config={"displayModeBar":False},on_select="rerun",selection_mode="points")
                points=getattr(getattr(event,"selection",None),"points",[]) or []
                if points:
                    selected=points[0].get("customdata",[None])[0]
                    if selected and selected!=ss["selected_symbol"]:state.select_symbol(ss,selected)
                st.caption("Đường đứt là trung vị của tập mã hợp lệ. Tổng depth lớn vẫn có thể lệch mạnh về Bid hoặc Ask; xem OBI và tooltip trước khi kết luận.")
            else:st.info("Không có đủ snapshot vượt Data Trust trong bộ lọc và cùng ngữ cảnh thời gian để dựng Liquidity Map.")

        with st.container(key="lg_market_book"):
            selected_quote=context["rows"].get(ss["selected_symbol"])
            observable=is_observable_book(selected_quote)
            company=next((row["Tên doanh nghiệp"] for row in all_rows if row["Mã"]==ss["selected_symbol"]),"—")
            st.markdown(f'<div class="lg-market-section-head compact"><div><small>ORDER BOOK · {context["minute"] or "NO_CONTEXT"}</small><h2>Sổ lệnh trực quan L1–L3 · {ss["selected_symbol"]}</h2></div><p>{company} · cùng snapshot với chỉ số thanh khoản.</p></div>',unsafe_allow_html=True)
            if observable:
                quote=selected_quote
                metrics=st.columns(4)
                metrics[0].metric("Giá mua tốt nhất",fmt(quote.get("bid_price_1"),0)+" đ")
                metrics[1].metric("Giá bán tốt nhất",fmt(quote.get("ask_price_1"),0)+" đ")
                metrics[2].metric("Spread",fmt(quote.get("spread_bps"),2)+" bps")
                metrics[3].metric("OBI",fmt(quote.get("obi_3"),3))
                if not quote.get("trust_allowed"):
                    st.warning("Snapshot chỉ dùng để quan sát: " + " · ".join(quote.get("trust_reasons") or []))
                st.dataframe([{"Mức":i,"Bid CP":quote[f"bid_qty_{i}"],"Bid VND/CP":quote[f"bid_price_{i}"],"Ask VND/CP":quote[f"ask_price_{i}"],"Ask CP":quote[f"ask_qty_{i}"]} for i in range(1,4)],hide_index=True,width="stretch")
            else:
                st.warning("Mã này không có snapshot quan sát được trong context đang chọn. Hãy chọn một điểm trên Liquidity Map hoặc dòng có Data Trust hợp lệ.")
        cols=st.columns(2)
        with cols[0]: chart_card(st,"Tỷ trọng Bid / Ask · L1–L3","balance",charts.balance_bar(selected_quote) if observable else None,"Thanh ngang biểu diễn tỷ trọng tổng khối lượng chờ mua và chờ bán; không dự báo hướng giá.")
        with cols[1]: chart_card(st,"Depth theo từng mức · CP","levels",charts.levels(selected_quote) if observable else None,"Xanh: Bid · hồng: Ask; đơn vị là cổ phiếu tại từng mức L1–L3.")

        render_selected(st,ss,key="market_pulse_selected")

        with st.container(key="lg_market_ohlc"):
            st.markdown('<div class="lg-market-section-head compact"><div><small>HISTORICAL LIQUIDITY</small><h2>Thanh khoản giao dịch · OHLCV</h2></div><p>Giá, khối lượng và giá trị giao dịch đã khớp; lưu riêng với quote L3.</p></div>',unsafe_allow_html=True)
            if st.toggle("Mở phân tích lịch sử",key="show_ohlc"):
                from data.ohlc_history import load_bars, summarize, intraday_liquidity_windows,resolve_history_path
                path=resolve_history_path(ROOT/"data/processed/ohlc_history.jsonl",ROOT/"data_sample/ssi_ohlc_history.jsonl.gz")
                @st.cache_data(show_spinner=False)
                def historical(symbol,mtime):return load_bars(path,symbol=symbol)
                bars=historical(ss["selected_symbol"],path.stat().st_mtime if path.exists() else 0)
                daily=[r for r in bars if r.get("timeframe")=="1d"]
                minute=[r for r in bars if r.get("timeframe")=="1m"]
                if daily:
                    import plotly.graph_objects as go
                    st.dataframe(summarize(daily),hide_index=True,width="stretch")
                    fig=go.Figure(go.Scatter(x=[r["trading_date"] for r in daily],y=[r["close"] for r in daily],line_color=charts.PURPLE,fill="tozeroy",fillcolor="rgba(149,99,196,.12)"))
                    st.plotly_chart(charts.style(fig,260),width="stretch",key="ohlc_close")
                if minute:st.dataframe(intraday_liquidity_windows(minute),hide_index=True,width="stretch")
                if not bars:st.info("Chưa lưu OHLCV cho mã được chọn.")


def replay(st,ss,vm,rows,status):
    with st.container(key="lg_card_replay"):
        st.subheader("Replay · chọn đúng snapshot đã lưu")
        if ss["mode"]!="REPLAY":
            st.info("Chuyển sang REPLAY để phát lại dữ liệu SSI thật đã lưu.")
            st.button("Mở dữ liệu SSI đã lưu",key="enter_replay",on_click=state.change_mode,args=(ss,"REPLAY"))
            if ss["mode"]=="SYNTHETIC_TEST": st.caption("Các snapshot đang xem là fixture SYNTHETIC_TEST.")
        if not rows:
            empty(st,"Chưa có dữ liệu replay cho mã này");return
        st.caption(f"{len(rows)} snapshot · {ss['selected_symbol']} · {ss['mode']} · mốc thời gian UTC+7")
        cols=st.columns([1,1,2])
        cols[0].button("Ⅱ Pause" if ss["playing"] else "▷ Play",key="replay_play",on_click=lambda:ss.update(playing=not ss["playing"]))
        cols[1].button("↶ Đầu cửa sổ",key="replay_reset",on_click=lambda:ss.update(snapshot_id=rows[0]["quote_id"]))
        cols[2].select_slider("Tốc độ · snapshot/giây",[1,2,5,10],key="replay_speed")
        st.write("Snapshot đang chọn:",vm["snapshot_id"])
        st.caption(local_time((vm["quote"] or {}).get("quote_time_vn"))+" UTC+7")
        st.button("Dùng snapshot này trên Dashboard",key="replay_to_sim",on_click=state.navigate,args=(ss,"Dashboard"))
    compare(st,ss,rows,status,prefix="replay")


def compare(st,ss,rows,status,prefix="charts"):
    with st.container(key=f"lg_card_compare_{prefix}"):
        st.subheader("So sánh hai snapshot")
        if len(rows)<2:
            st.info("Cần ít nhất hai snapshot đã lưu của mã được chọn.");return
        ids=[r["quote_id"] for r in rows]
        labels={r["quote_id"]:local_time(r.get("quote_time_vn"))+" · "+r["quote_id"][:8] for r in rows}
        col1,col2=st.columns(2)
        a=col1.selectbox("Snapshot A",ids,index=0,format_func=labels.get,key=f"compare_a_{prefix}")
        b=col2.selectbox("Snapshot B",ids,index=len(ids)-1,format_func=labels.get,key=f"compare_b_{prefix}")
        qa=next(r for r in rows if r["quote_id"]==a);qb=next(r for r in rows if r["quote_id"]==b)
        va=make_view(qa,ss["mode"],status,ss["trade_side"],ss["requested_qty"]);vb=make_view(qb,ss["mode"],status,ss["trade_side"],ss["requested_qty"])
        if not va["trust"]["allowed"] or not vb["trust"]["allowed"]:
            st.warning("Snapshot A/B chưa vượt Data Trust; chỉ so sánh metadata.")
        st.dataframe([{"Snapshot":x["snapshot_id"],"Thời điểm":local_time(x["quote"].get("quote_time_vn")),"Mode":x["mode"],"Trust":x["trust"]["label"],"Spread bps":fmt(x["metrics"].get("spread_bps"),2),"Bid CP":fmt(x["metrics"].get("bid_depth_3")),"Ask CP":fmt(x["metrics"].get("ask_depth_3"))} for x in [va,vb]],hide_index=True,width="stretch")
        if va["trust"]["allowed"] and vb["trust"]["allowed"]:
            ca,cb=st.columns(2)
            with ca: chart_card(st,"Snapshot A · Depth",f"compare_a_{prefix}",charts.depth(qa))
            with cb: chart_card(st,"Snapshot B · Depth",f"compare_b_{prefix}",charts.depth(qb))


def chart_studio(st,ss,vm,rows,status):
    with st.container(key="lg_card_chart_head"):
        st.subheader("Chart Studio")
        st.caption(f"{ss['selected_symbol']} · {ss['mode']} · L1–L3 · snapshot {vm['snapshot_id'] or '—'}")
    if ss["compare_open"]: compare(st,ss,rows,status)
    q,s=vm["quote"],vm["simulation"]; ok=vm["trust"]["allowed"]
    observable=is_observable_book(q);points=observation_history_points(rows)
    specs=[
        ("Depth Mirror · Quan sát",lambda:charts.depth(q),observable),
        ("Cumulative Depth · Quan sát",lambda:charts.levels(q,True),observable),
        ("Bid / Ask Balance · Quan sát",lambda:charts.levels(q,balance=True),observable),
        ("Sweep Allocation · Mô phỏng",lambda:charts.sweep(s),ok),
        ("Coverage Curve · Mô phỏng",lambda:charts.curve(q,ss["trade_side"],ss["requested_qty"]),ok),
        ("VWAP Price Impact · Mô phỏng",lambda:charts.curve(q,ss["trade_side"],ss["requested_qty"],True),ok),
        ("Spread Timeline · Quan sát",lambda:charts.timeline(points,"spread_bps"),bool(points)),
        ("OBI Timeline · Quan sát",lambda:charts.timeline(points,"obi_3",bar=True),bool(points)),
        ("Bid / Ask Depth Timeline · Quan sát",lambda:charts.timeline(points,"bid_depth_3",second="ask_depth_3"),bool(points)),
    ]
    for index in range(0,len(specs),3):
        for col,(title,fn,available) in zip(st.columns(3),specs[index:index+3]):
            with col: chart_card(st,title,f"studio_{title}",fn() if available else None)
    with st.container(key="lg_card_chart_export"):
        st.button("So sánh snapshot A / B",key="studio_compare",on_click=lambda:ss.update(compare_open=True))
        if ok:
            export=[{"mode":ss["mode"],"symbol":ss["selected_symbol"],"snapshot_id":p["snapshot_id"],"time":p["time"].isoformat(),"spread_bps":str(p["spread_bps"]),"obi":str(p["obi_3"])} for p in points]
            st.download_button("↓ Xuất chuỗi chỉ số JSON",json.dumps(export,ensure_ascii=False),file_name=f"{ss['mode']}_metrics.json",mime="application/json")


def compare_symbols(st, ss, status, universe):
    """Compare executable liquidity across real SSI snapshots only."""
    import plotly.graph_objects as go

    available = list(dict.fromkeys(row["symbol"] for row in universe))
    metadata = {row["symbol"]: row for row in universe}
    defaults = [symbol for symbol in ss.get("compare_symbols", []) if symbol in available]
    if len(defaults) < 2:
        defaults = [symbol for symbol in ["FPT", "VPB", "SSI", "HPG", "VNM"] if symbol in available][:5]

    st.markdown(
        '''<section class="lg-compare-hero"><div><small>SSI · LIQUIDITY COMPARISON</small>
        <h1>So sánh khả năng thực thi</h1>
        <p>Đối chiếu dữ liệu quan sát trên cùng chế độ, ngày và khối lượng. Kết quả không phải xếp hạng đầu tư.</p>
        <span>Spread</span><span>Depth L1–L3</span><span>Coverage</span><span>VWAP impact</span></div></section>''',
        unsafe_allow_html=True,
    )
    with st.container(key="lg_card_compare_picker"):
        selected = st.multiselect(
            "Chọn từ 2 đến 10 mã", available, default=defaults, max_selections=10,
            key="compare_symbol_picker", help="Chỉ dùng các mã thuộc phạm vi SSI đã capture.",
        )
        ss["compare_symbols"] = selected
        st.caption(f"{ss['mode']} · ngày {ss.get('selected_date') or 'mới nhất'} · khối lượng giả định {fmt(ss['requested_qty'])} CP · tối đa 10 mã")
    if len(selected) < 2:
        st.info("Hãy chọn ít nhất hai mã để so sánh.")
        return

    records = []
    histories = {}
    for symbol in selected:
        symbol_rows = load_quotes(ss["mode"], symbol)
        if ss["mode"] == "REPLAY" and ss.get("selected_date"):
            symbol_rows = [
                row for row in symbol_rows
                if (lambda stamp: stamp is not None and stamp.date().isoformat() == ss["selected_date"])(
                    parse_time(row.get("quote_time_vn") or row.get("received_at_utc"))
                )
            ]
        histories[symbol] = observation_history_points(symbol_rows)
        candidates = []
        for quote in symbol_rows:
            view = make_view(quote, ss["mode"], status, ss["trade_side"], ss["requested_qty"], stale_seconds=ss["stale_seconds"])
            if view["trust"]["allowed"]:
                candidates.append(view)
        if not candidates:
            records.append({
                "symbol": symbol, "board": metadata.get(symbol, {}).get("board", "—"),
                "sector": metadata.get(symbol, {}).get("sector", "UNCLASSIFIED"),
                "trust": "BLOCKED", "reason": "Không có snapshot đủ Data Trust trong phạm vi đã chọn",
            })
            continue
        view = candidates[-1]
        metric, simulation, quote = view["metrics"], view["simulation"], view["quote"]
        records.append({
            "symbol": symbol, "board": metadata.get(symbol, {}).get("board", "—"),
            "sector": metadata.get(symbol, {}).get("sector", "UNCLASSIFIED"),
            "trust": view["trust"]["label"], "reason": "",
            "time": local_time(quote.get("quote_time_vn"), True),
            "time_dt": parse_time(quote.get("quote_time_vn") or quote.get("received_at_utc")),
            "spread": metric.get("spread_bps"), "bid_depth": metric.get("bid_depth_3"),
            "ask_depth": metric.get("ask_depth_3"),
            "depth": (metric.get("bid_depth_3") or 0) + (metric.get("ask_depth_3") or 0),
            "obi": metric.get("obi_3"), "coverage": simulation.get("coverage_ratio") * 100 if simulation else None,
            "impact": abs(simulation.get("slippage_bps")) if simulation and simulation.get("slippage_bps") is not None else None,
        })

    valid = [row for row in records if row.get("coverage") is not None]
    valid.sort(key=lambda row: (-(row.get("coverage") or 0), row.get("impact") or float("inf"), row["symbol"]))
    timestamps=[row["time_dt"] for row in valid if row.get("time_dt")]
    time_skew=(max(timestamps)-min(timestamps)).total_seconds() if len(timestamps)>=2 else 0
    comparable=len(valid)>=2 and time_skew<=60

    with st.container(key="lg_card_compare_summary"):
        if valid:
            cols = st.columns(4)
            cols[0].metric("Đủ Data Trust",f"{len(valid)}/{len(records)} mã")
            cols[1].metric("Khối lượng chung",fmt(ss["requested_qty"])+" CP")
            cols[2].metric("Độ lệch thời gian",fmt(time_skew)+" giây")
            cols[3].metric("So sánh trực tiếp","CÓ" if comparable else "KHÔNG")
            if not comparable:
                st.warning(f"Các snapshot lệch nhau {fmt(time_skew)} giây hoặc thiếu mã đủ điều kiện. Chỉ hiển thị metadata; không tạo kết luận so sánh trực tiếp.")
        else:
            st.warning("Không có mã nào đủ Data Trust để tính so sánh trong phạm vi đã chọn.")

    table = []
    for row in records:
        table.append({
            "Mã": row["symbol"], "Sàn": row["board"],
            "Ngành": "Chưa phân loại" if row["sector"] == "UNCLASSIFIED" else row["sector"],
            "Spread (bps)": row.get("spread"), "Depth 3 mức (CP)": row.get("depth"),
            "Coverage (%)": row.get("coverage"), "Impact (bps)": row.get("impact"),
            "OBI": row.get("obi"), "Snapshot": row.get("time", "—"), "Data Trust": row["trust"],
        })
    with st.container(key="lg_card_compare_table"):
        st.subheader("Bảng đối chiếu khả năng thực thi")
        st.dataframe(table, hide_index=True, width="stretch")
        st.caption("Bảng được sắp theo coverage giảm dần để dễ đọc, không tạo điểm tổng hợp và không phải khuyến nghị mua/bán. Chỉ so sánh trực tiếp khi snapshot đủ gần nhau.")

    if comparable:
        symbols = [row["symbol"] for row in valid]
        cols = st.columns(3, gap="small")
        spread = go.Figure(go.Bar(x=symbols, y=[row["spread"] for row in valid], marker_color="#9563C4"))
        depth = go.Figure()
        depth.add_bar(name="Bid", x=symbols, y=[row["bid_depth"] for row in valid], marker_color="#A8DDB5")
        depth.add_bar(name="Ask", x=symbols, y=[row["ask_depth"] for row in valid], marker_color="#F2A0B6")
        execution = go.Figure(go.Scatter(
            x=[row["coverage"] for row in valid], y=[row["impact"] for row in valid], mode="markers+text",
            text=symbols, textposition="top center", marker={"size": 16, "color": "#9563C4"},
        ))
        execution.update_xaxes(title="Coverage (%)"); execution.update_yaxes(title="Impact (bps)")
        with cols[0]: chart_card(st, "Spread theo mã", "compare_symbol_spread", charts.style(spread, 260))
        with cols[1]: chart_card(st, "Bid/Ask Depth ba mức", "compare_symbol_depth", charts.style(depth, 260))
        with cols[2]: chart_card(st, "Coverage và Price Impact", "compare_symbol_execution", charts.style(execution, 260))

        timeline = go.Figure()
        for symbol in symbols[:5]:
            points = histories.get(symbol, [])
            timeline.add_scatter(x=[point["time"] for point in points], y=[point.get("spread_bps") for point in points], mode="lines", name=symbol)
        with st.container(key="lg_card_compare_timeline"):
            st.subheader("Diễn biến Spread của tối đa 5 mã")
            st.plotly_chart(charts.style(timeline, 290), width="stretch", config={"displayModeBar": False})


def alerts(st,ss,vm,rows,status):
    with st.container(key="lg_card_alerts"):
        st.subheader("Alerts & Data Trust")
        st.caption("Trạng thái hiện tại: "+vm["trust"]["label"])
        for reason in vm["trust"]["reasons"]:
            st.warning(reason)
        if not vm["trust"]["reasons"]:
            st.success("Các điều kiện kiểm tra hiện có đều đạt" + (" trên fixture SYNTHETIC_TEST." if ss["mode"]=="SYNTHETIC_TEST" else "."))
        q=vm["quote"] or {}
        fields={"Provider":q.get("provider"),"Source":q.get("source"),"Mode":ss["mode"],"Snapshot ID":vm["snapshot_id"],"Raw event ID":q.get("raw_event_id"),"Quote timestamp UTC+7":local_time(q.get("quote_time_vn")),"Quote age · giây":fmt(vm["trust"]["age_seconds"]),"Đơn vị giá":q.get("price_unit"),"Đơn vị khối lượng":q.get("quantity_unit"),"Bằng chứng đơn vị":q.get("unit_evidence_ref"),"Market phase":q.get("market_phase") or "UNKNOWN","Phase source":q.get("market_phase_source") or "UNKNOWN","Book integrity":q.get("is_valid_book"),"Snapshot hoàn chỉnh verified":q.get("complete_book_verified"),"Collector":status.get("state"),"Cập nhật WS UTC+7":local_time(status.get("updated_at_utc"))}
        st.dataframe([{"Điều kiện":k,"Giá trị":str(v) if v is not None else "UNKNOWN"} for k,v in fields.items()],hide_index=True,width="stretch")
        cols=st.columns(3)
        cols[0].button("Kiểm tra lệnh",key="alert_simulator",on_click=state.navigate,args=(ss,"Dashboard"),width="stretch")
        cols[1].button("Xem lịch sử liên quan",key="alert_replay",on_click=state.navigate,args=(ss,"Replay"),width="stretch")
        if ss["mode"]=="LIVE" and not vm["trust"]["allowed"]:
            cols[2].button("Dùng REPLAY",key="alert_to_replay",on_click=state.change_mode,args=(ss,"REPLAY"),width="stretch")
        if q.get("quality_flags"): st.caption("Quality flags: "+", ".join(q["quality_flags"]))
        qa=ROOT/"outputs/qa/data_quality.json"
        if qa.exists():
            report=json.loads(qa.read_text())
            st.caption(f"Kho hiện có {report.get('quote_count',0)} quotes; {report.get('full_session_days_observed',0)} ngày đủ toàn phiên. Các ngày chỉ thu cửa sổ ngắn chưa đủ bằng chứng cả phiên.")


def settings(st,ss,status):
    with st.container(key="lg_settings"):
        st.subheader("Settings · Workspace")
        cols=st.columns(2)
        cols[0].selectbox("Mật độ giao diện",["Thoải mái","Gọn"],key="density")
        cols[1].selectbox("Định dạng số",["1.234,56","1,234.56"],key="number_format")
        st.number_input("Ngưỡng STALE cho LIVE · giây",min_value=5,max_value=300,step=5,key="stale_seconds")
        st.caption("Timezone: Asia/Ho_Chi_Minh (UTC+7) · Provider: SSI FastConnect · Quyền: Market Data read-only")
        st.subheader("Giao diện · Design tokens")
        for name,color in [("Deep Plum","#3E2F4F"),("Royal Violet","#9563C4"),("Dusty Lavender","#BDAFD1"),("Orchid Fog","#CBB6DF"),("Soft Lilac","#DCCFF0"),("Purple Mist","#EEE6F5"),("Blush Pink","#F3C9DD")]:
            st.markdown(f'<span class="lg-pill" style="background:{color};color:{"white" if name=="Deep Plum" else "#30243C"}">{name} · {color}</span>',unsafe_allow_html=True)
        preferences={key:ss[key] for key in ["density","number_format","watchlist","stale_seconds"]}
        st.download_button("↓ Lưu bố cục và tùy chọn",json.dumps(preferences,ensure_ascii=False,indent=2),file_name="liquidityguard_preferences.json",mime="application/json")
        uploaded=st.file_uploader("Khôi phục tùy chọn đã lưu",type=["json"])
        if uploaded and st.button("Áp dụng tùy chọn",key="restore_preferences"):
            try:
                data=json.loads(uploaded.getvalue())
                if data.get("density") not in ["Thoải mái","Gọn"] or data.get("number_format") not in ["1.234,56","1,234.56"]: raise ValueError()
                ss["pending_preferences"]={k:v for k,v in data.items() if k in preferences};st.rerun()
            except (ValueError,TypeError): st.error("File tùy chọn không hợp lệ.")
        st.caption("Tùy chọn không chứa API key, token hoặc mật khẩu. Kết nối collector được cấu hình riêng trong môi trường cục bộ.")
