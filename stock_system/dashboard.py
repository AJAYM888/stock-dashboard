# dashboard.py — run with: streamlit run dashboard.py

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import pandas as pd
from datetime import date, timedelta

from database import get_session, PriceData, MacroData, QuarterlyResult, NewsItem
from signals.bundle import build_bundle
from reasoner import run_reasoner, _bundle_to_dict
from config import WATCHLIST

# ── Page config ───────────────────────────────────────────────────
st.set_page_config(
    page_title="Stock Decision System",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .metric-card {
        background: #1e2130;
        border-radius: 10px;
        padding: 16px 20px;
        margin: 4px 0;
    }
    .score-bar-container {
        background: #2d3147;
        border-radius: 6px;
        height: 10px;
        margin-top: 6px;
    }
    .rec-buy    { color: #00c87a; font-weight: 700; font-size: 1.4rem; }
    .rec-add    { color: #7ecf6e; font-weight: 700; font-size: 1.4rem; }
    .rec-hold   { color: #f5c842; font-weight: 700; font-size: 1.4rem; }
    .rec-reduce { color: #f5874a; font-weight: 700; font-size: 1.4rem; }
    .rec-sell   { color: #e05252; font-weight: 700; font-size: 1.4rem; }
    div[data-testid="stTabs"] button { font-size: 0.95rem; }
</style>
""", unsafe_allow_html=True)


# ── Sidebar ───────────────────────────────────────────────────────
with st.sidebar:
    st.title("📈 Stock Decision System")
    st.divider()

    symbol  = st.selectbox("Stock", WATCHLIST, index=0)
    horizon = st.selectbox("Time Horizon", ["short", "medium", "long"], index=1)
    st.divider()

    run_ai = st.button("🤖 Run Full AI Analysis", use_container_width=True, type="primary")
    run_signals = st.button("⚡ Signals Only (faster)", use_container_width=True)
    st.caption("AI Analysis calls Groq (~20s). Signals Only is instant.")
    st.divider()
    st.caption(f"Last refreshed: {date.today()}")


# ── Load data ─────────────────────────────────────────────────────
@st.cache_data(ttl=3600)
def load_price_data(symbol: str, days: int = 365) -> pd.DataFrame:
    session = get_session()
    try:
        cutoff = date.today() - timedelta(days=days)
        rows = (session.query(PriceData)
                .filter(PriceData.symbol == symbol, PriceData.date >= cutoff)
                .order_by(PriceData.date)
                .all())
        df = pd.DataFrame([{
            "date": r.date, "open": r.open, "high": r.high,
            "low": r.low, "close": r.close, "volume": r.volume,
            "delivery_pct": r.delivery_pct,
        } for r in rows])
        df["date"] = pd.to_datetime(df["date"])
        return df
    finally:
        session.close()


@st.cache_data(ttl=3600)
def load_macro_data(metric: str, days: int = 365) -> pd.DataFrame:
    session = get_session()
    try:
        cutoff = date.today() - timedelta(days=days)
        rows = (session.query(MacroData)
                .filter(MacroData.metric == metric, MacroData.date >= cutoff)
                .order_by(MacroData.date)
                .all())
        return pd.DataFrame([{"date": r.date, "value": r.value} for r in rows])
    finally:
        session.close()


@st.cache_data(ttl=3600)
def load_quarterly(symbol: str) -> pd.DataFrame:
    session = get_session()
    try:
        rows = (session.query(QuarterlyResult)
                .filter_by(symbol=symbol)
                .order_by(QuarterlyResult.period)
                .all())
        return pd.DataFrame([{
            "period": r.period, "revenue": r.revenue,
            "pat": r.pat, "eps": r.eps,
            "pat_yoy": r.pat_yoy, "ebitda_margin": r.ebitda_margin,
        } for r in rows])
    finally:
        session.close()


@st.cache_data(ttl=1800)
def load_news(symbol: str) -> pd.DataFrame:
    session = get_session()
    try:
        cutoff = date.today() - timedelta(days=14)
        rows = (session.query(NewsItem)
                .filter(NewsItem.symbol == symbol, NewsItem.date >= cutoff)
                .order_by(NewsItem.date.desc())
                .limit(20)
                .all())
        return pd.DataFrame([{
            "date": r.date, "headline": r.headline,
            "source": r.source, "sentiment": r.sentiment,
        } for r in rows])
    finally:
        session.close()


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add technical indicators to price DataFrame."""
    close = df["close"]
    df["ema20"]  = close.ewm(span=20,  adjust=False).mean()
    df["ema50"]  = close.ewm(span=50,  adjust=False).mean()
    df["ema200"] = close.ewm(span=200, adjust=False).mean()

    # RSI
    delta = close.diff()
    gain  = delta.clip(lower=0).ewm(com=13, adjust=False).mean()
    loss  = (-delta.clip(upper=0)).ewm(com=13, adjust=False).mean()
    rs    = gain / loss.replace(0, float("nan"))
    df["rsi"] = 100 - (100 / (1 + rs))

    # MACD
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    df["macd_line"]   = ema12 - ema26
    df["macd_signal"] = df["macd_line"].ewm(span=9, adjust=False).mean()
    df["macd_hist"]   = df["macd_line"] - df["macd_signal"]

    # Bollinger
    df["bb_mid"]   = close.rolling(20).mean()
    df["bb_std"]   = close.rolling(20).std()
    df["bb_upper"] = df["bb_mid"] + 2 * df["bb_std"]
    df["bb_lower"] = df["bb_mid"] - 2 * df["bb_std"]

    return df


# ── Chart builder ─────────────────────────────────────────────────
def build_price_chart(df: pd.DataFrame, symbol: str, bundle=None):
    fig = make_subplots(
        rows=3, cols=1,
        shared_xaxes=True,
        row_heights=[0.6, 0.2, 0.2],
        vertical_spacing=0.03,
        subplot_titles=(f"{symbol} — Price & Indicators", "RSI-14", "MACD"),
    )

    # ── Candlestick ───────────────────────────────────────────────
    fig.add_trace(go.Candlestick(
        x=df["date"], open=df["open"], high=df["high"],
        low=df["low"], close=df["close"],
        name="Price",
        increasing_line_color="#26a69a",
        decreasing_line_color="#ef5350",
    ), row=1, col=1)

    # EMAs
    for col, color, name in [
        ("ema20",  "#ffeb3b", "EMA20"),
        ("ema50",  "#ff9800", "EMA50"),
        ("ema200", "#f44336", "EMA200"),
    ]:
        fig.add_trace(go.Scatter(
            x=df["date"], y=df[col], name=name,
            line=dict(color=color, width=1.2),
        ), row=1, col=1)

    # Bollinger bands
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["bb_upper"], name="BB Upper",
        line=dict(color="rgba(100,181,246,0.4)", width=1, dash="dot"),
    ), row=1, col=1)
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["bb_lower"], name="BB Lower",
        line=dict(color="rgba(100,181,246,0.4)", width=1, dash="dot"),
        fill="tonexty", fillcolor="rgba(100,181,246,0.05)",
    ), row=1, col=1)

    # S/R levels from bundle
    if bundle and bundle.technical:
        t = bundle.technical
        for level, label, color in [
            (t.s1, "S1", "rgba(239,83,80,0.7)"),
            (t.s2, "S2", "rgba(239,83,80,0.5)"),
            (t.r1, "R1", "rgba(38,166,154,0.7)"),
            (t.r2, "R2", "rgba(38,166,154,0.5)"),
            (t.high_52w, "52W High", "rgba(255,193,7,0.8)"),
        ]:
            fig.add_hline(y=level, line_dash="dash", line_color=color,
                          annotation_text=f"{label} ₹{level:,.0f}",
                          annotation_position="right", row=1, col=1)

    # ── RSI ───────────────────────────────────────────────────────
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["rsi"], name="RSI",
        line=dict(color="#ce93d8", width=1.5),
    ), row=2, col=1)
    fig.add_hline(y=70, line_dash="dash",
                  line_color="rgba(239,83,80,0.5)", row=2, col=1)
    fig.add_hline(y=30, line_dash="dash",
                  line_color="rgba(38,166,154,0.5)", row=2, col=1)
    fig.add_hrect(y0=30, y1=70, fillcolor="rgba(200,200,200,0.05)",
                  line_width=0, row=2, col=1)

    # ── MACD ──────────────────────────────────────────────────────
    colors = ["#26a69a" if v >= 0 else "#ef5350"
              for v in df["macd_hist"].fillna(0)]
    fig.add_trace(go.Bar(
        x=df["date"], y=df["macd_hist"], name="MACD Hist",
        marker_color=colors, opacity=0.7,
    ), row=3, col=1)
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["macd_line"], name="MACD",
        line=dict(color="#2196f3", width=1.2),
    ), row=3, col=1)
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["macd_signal"], name="Signal",
        line=dict(color="#ff9800", width=1.2),
    ), row=3, col=1)

    fig.update_layout(
        height=650,
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(14,17,23,0.8)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02,
                    xanchor="right", x=1, font=dict(size=11)),
        xaxis_rangeslider_visible=False,
        margin=dict(l=40, r=120, t=40, b=20),
    )
    return fig


def build_volume_chart(df: pd.DataFrame):
    colors = ["#26a69a" if c >= o else "#ef5350"
              for c, o in zip(df["close"], df["open"])]
    fig = go.Figure(go.Bar(
        x=df["date"], y=df["volume"],
        marker_color=colors, opacity=0.8, name="Volume",
    ))
    if "delivery_pct" in df.columns:
        fig.add_trace(go.Scatter(
            x=df["date"], y=df["delivery_pct"],
            name="Delivery %", yaxis="y2",
            line=dict(color="#ffd54f", width=1.5),
        ))
        fig.update_layout(yaxis2=dict(
            overlaying="y", side="right",
            title="Delivery %", showgrid=False,
        ))
    fig.update_layout(
        height=200, template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(14,17,23,0.8)",
        margin=dict(l=40, r=80, t=10, b=20),
        legend=dict(orientation="h", font=dict(size=10)),
    )
    return fig


def score_color(score: float) -> str:
    if score >= 40:  return "#00c87a"
    if score >= 10:  return "#7ecf6e"
    if score >= -10: return "#f5c842"
    if score >= -40: return "#f5874a"
    return "#e05252"


def rec_class(rec: str) -> str:
    return f"rec-{rec.lower()}"


# ── Main layout ───────────────────────────────────────────────────
st.title(f"📊 {symbol} — Stock Decision System")

# State management
if "bundle" not in st.session_state:
    st.session_state.bundle = None
if "ai_state" not in st.session_state:
    st.session_state.ai_state = None

# Trigger analysis
if run_ai or run_signals:
    with st.spinner(f"Building signal bundle for {symbol}..."):
        bundle = build_bundle(symbol, time_horizon=horizon)
        st.session_state.bundle = bundle

    if run_ai:
        with st.spinner("Running LangGraph AI reasoning (5 agents)..."):
            ai_state = run_reasoner(symbol, horizon)
            st.session_state.ai_state = ai_state
        st.success("AI analysis complete!")

# Auto-load signals on first visit
if st.session_state.bundle is None:
    with st.spinner("Loading signals..."):
        st.session_state.bundle = build_bundle(symbol, time_horizon=horizon)

bundle   = st.session_state.bundle
ai_state = st.session_state.ai_state

# ── Top scorecard ─────────────────────────────────────────────────
if bundle:
    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        score = bundle.overall_score
        st.metric("Overall Score", f"{score:+.1f} / 100")

    with col2:
        rec = bundle.recommendation
        color = score_color(score)
        st.markdown(f"**Recommendation**")
        st.markdown(f'<span class="{rec_class(rec)}">{rec}</span>',
                    unsafe_allow_html=True)

    with col3:
        if bundle.technical:
            st.metric("Close Price",
                      f"₹{bundle.technical.close:,.2f}",
                      delta=f"{bundle.technical.pct_from_52w_high:+.1f}% from 52W high")

    with col4:
        if bundle.technical:
            rsi = bundle.technical.rsi_14
            st.metric("RSI-14", f"{rsi:.1f}",
                      delta=bundle.technical.rsi_signal)

    with col5:
        if bundle.macro:
            st.metric("India VIX",
                      f"{bundle.macro.india_vix:.1f}",
                      delta=bundle.macro.vix_regime)

    st.divider()

# ── Tabs ──────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "📈 Chart", "🎯 Signals", "📊 Fundamentals",
    "🕰️ Historical", "📰 News", "🤖 AI Brief"
])


# ── TAB 1: Chart ──────────────────────────────────────────────────
with tab1:
    df_price = load_price_data(symbol, days=365)
    if not df_price.empty:
        df_price = compute_indicators(df_price)

        period = st.radio("Period", ["3M", "6M", "1Y"], horizontal=True, index=1)
        days_map = {"3M": 90, "6M": 180, "1Y": 365}
        cutoff = pd.Timestamp(date.today() - timedelta(days=days_map[period]))
        df_chart = df_price[df_price["date"] >= cutoff]

        st.plotly_chart(build_price_chart(df_chart, symbol, bundle),
                        use_container_width=True)
        st.plotly_chart(build_volume_chart(df_chart),
                        use_container_width=True)
    else:
        st.warning("No price data. Run pipeline.py first.")


# ── TAB 2: Signals ────────────────────────────────────────────────
with tab2:
    if bundle:
        # Weights
        st.subheader("Contextual Weights")
        weights = bundle.weights_used
        w_df = pd.DataFrame([
            {"Layer": k.title(), "Weight": v}
            for k, v in weights.items()
        ])
        fig_w = px.bar(w_df, x="Layer", y="Weight", text_auto=".0%",
                       color="Layer",
                       color_discrete_sequence=["#2196f3","#4caf50","#ff9800","#ce93d8"],
                       template="plotly_dark")
        fig_w.update_layout(
            height=250, showlegend=False,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(14,17,23,0.8)",
            margin=dict(l=20, r=20, t=20, b=20),
            yaxis_tickformat=".0%",
        )
        st.plotly_chart(fig_w, use_container_width=True)
        st.caption(f"Context: {bundle.context_summary}")

        st.divider()

        # Signal scores
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Signal Scores")
            scores = {}
            if bundle.technical:   scores["Technical"]   = bundle.technical.overall_score
            if bundle.fundamental: scores["Fundamental"] = bundle.fundamental.overall_score
            if bundle.macro:       scores["Macro"]       = bundle.macro.overall_score

            for name, sc in scores.items():
                st.markdown(f"**{name}:** {sc:+.1f}")
                bar_pct = int((sc + 100) / 2)  # -100→0%, 0→50%, +100→100%
                color   = score_color(sc)
                st.markdown(f"""
                <div class="score-bar-container">
                  <div style="width:{bar_pct}%;background:{color};height:10px;border-radius:6px;"></div>
                </div>""", unsafe_allow_html=True)
                st.markdown("")

        with col2:
            st.subheader("Technical Levels")
            if bundle.technical:
                t = bundle.technical
                level_data = {
                    "Level": ["R3","R2","R1","Close","S1","S2","S3"],
                    "Price": [t.r3, t.r2, t.r1, t.close, t.s1, t.s2, t.s3],
                }
                df_levels = pd.DataFrame(level_data)
                df_levels["vs Close"] = ((df_levels["Price"] - t.close)
                                          / t.close * 100).round(2)
                df_levels["Price"] = df_levels["Price"].apply(lambda x: f"₹{x:,.2f}")
                df_levels["vs Close"] = df_levels["vs Close"].apply(
                    lambda x: f"{x:+.2f}%")
                st.dataframe(df_levels, hide_index=True, use_container_width=True)

        st.divider()
        st.subheader("Risk & Opportunity")
        col3, col4 = st.columns(2)
        with col3:
            st.error(f"**Primary Risk**\n\n{bundle.primary_risk}")
        with col4:
            st.success(f"**Primary Opportunity**\n\n{bundle.primary_opportunity}")


# ── TAB 3: Fundamentals ───────────────────────────────────────────
with tab3:
    df_q = load_quarterly(symbol)
    if not df_q.empty:
        st.subheader("Quarterly Results")
        col1, col2 = st.columns(2)

        with col1:
            if "pat" in df_q.columns and df_q["pat"].notna().any():
                fig_pat = px.bar(df_q, x="period", y="pat",
                                 title="PAT (₹ Crores)",
                                 template="plotly_dark",
                                 color_discrete_sequence=["#26a69a"])
                fig_pat.update_layout(
                    height=300, paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(14,17,23,0.8)",
                    margin=dict(l=20, r=20, t=40, b=20),
                )
                st.plotly_chart(fig_pat, use_container_width=True)

        with col2:
            if "revenue" in df_q.columns and df_q["revenue"].notna().any():
                fig_rev = px.bar(df_q, x="period", y="revenue",
                                 title="Revenue (₹ Crores)",
                                 template="plotly_dark",
                                 color_discrete_sequence=["#42a5f5"])
                fig_rev.update_layout(
                    height=300, paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(14,17,23,0.8)",
                    margin=dict(l=20, r=20, t=40, b=20),
                )
                st.plotly_chart(fig_rev, use_container_width=True)

        st.dataframe(df_q, hide_index=True, use_container_width=True)

        if bundle and bundle.fundamental:
            f = bundle.fundamental
            st.divider()
            st.subheader("Current Ratios")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("PE", f"{f.pe:.1f}" if f.pe else "N/A")
            c2.metric("PB", f"{f.pb:.1f}" if f.pb else "N/A")
            c3.metric("EV/EBITDA", f"{f.ev_ebitda:.1f}" if f.ev_ebitda else "N/A")
            c4.metric("Market Cap", f"₹{f.market_cap:,.0f}Cr" if f.market_cap else "N/A")
    else:
        st.info("Quarterly results will populate after the next pipeline run.")


# ── TAB 4: Historical ─────────────────────────────────────────────
with tab4:
    if bundle and bundle.historical:
        h = bundle.historical

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total Moves (5Y)", len(h.moves))
        col2.metric("Avg Rally", f"+{h.avg_rally_pct:.1f}% / {h.avg_rally_days}d")
        col3.metric("Avg Correction", f"{h.avg_correction_pct:.1f}% / {h.avg_correction_days}d")
        col4.metric("Max Rally", f"+{h.max_rally_pct:.1f}%")

        st.divider()

        # Move timeline
        moves_df = pd.DataFrame([{
            "Start":     m.start_date,
            "End":       m.end_date,
            "Direction": m.direction,
            "Magnitude": m.magnitude,
            "Duration":  m.duration,
            "Cause":     m.cause,
        } for m in h.moves])

        col_a, col_b = st.columns(2)
        with col_a:
            fig_moves = px.scatter(
                moves_df, x="Start", y="Magnitude",
                color="Direction", size="Duration",
                color_discrete_map={"rally": "#26a69a", "correction": "#ef5350"},
                title="All Significant Moves (5Y)",
                template="plotly_dark",
                hover_data=["Cause", "Duration"],
            )
            fig_moves.update_layout(
                height=350, paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(14,17,23,0.8)",
                margin=dict(l=20, r=20, t=40, b=20),
            )
            st.plotly_chart(fig_moves, use_container_width=True)

        with col_b:
            cause_counts = moves_df["Cause"].value_counts().reset_index()
            cause_counts.columns = ["Cause", "Count"]
            fig_cause = px.pie(cause_counts, values="Count", names="Cause",
                               title="Move Causes",
                               template="plotly_dark",
                               color_discrete_sequence=px.colors.qualitative.Set2)
            fig_cause.update_layout(
                height=350, paper_bgcolor="rgba(0,0,0,0)",
                margin=dict(l=20, r=20, t=40, b=20),
            )
            st.plotly_chart(fig_cause, use_container_width=True)

        st.divider()
        st.subheader("Current Pattern Matches")
        for match in h.current_matches:
            with st.expander(
                f"📌 {match.period} — {match.similarity:.0%} similarity — "
                f"{match.move.direction} of {match.move.magnitude:+.1f}%"
            ):
                c1, c2 = st.columns(2)
                c1.markdown(f"**Cause:** {match.move.cause} — {match.move.cause_detail}")
                c1.markdown(f"**RSI at that time:** {match.move.rsi_at_start}")
                c1.markdown(f"**Nifty move:** {match.move.nifty_move}%")
                c2.markdown(f"**What followed:** {match.what_followed}")


# ── TAB 5: News ───────────────────────────────────────────────────
with tab5:
    df_news = load_news(symbol)
    if not df_news.empty:
        st.subheader(f"Recent News — {symbol} (last 14 days)")

        avg_sent = df_news["sentiment"].mean()
        col1, col2, col3 = st.columns(3)
        col1.metric("Articles", len(df_news))
        col2.metric("Avg Sentiment", f"{avg_sent:+.3f}")
        col3.metric("Tone", "Positive 🟢" if avg_sent > 0.05
                    else "Negative 🔴" if avg_sent < -0.05 else "Neutral ⚪")

        for _, row in df_news.iterrows():
            sent  = row["sentiment"]
            color = "🟢" if sent > 0.05 else "🔴" if sent < -0.05 else "⚪"
            st.markdown(
                f"{color} **{row['headline']}**  \n"
                f"_{row['source']} — {row['date']}_ | Sentiment: {sent:+.3f}"
            )
            st.divider()
    else:
        st.info(f"No news tagged for {symbol} in last 14 days. "
                f"Run pipeline.py to refresh.")


# ── TAB 6: AI Brief ───────────────────────────────────────────────
with tab6:
    if ai_state:
        st.subheader("AI Decision Brief")
        st.markdown(f"*Generated by LangGraph — 5 agents — {date.today()}*")
        st.divider()

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("### 🟢 Bull Case")
            st.info(ai_state.get("bull_case", "Run AI analysis first."))
        with col2:
            st.markdown("### 🔴 Bear Case")
            st.warning(ai_state.get("bear_case", "Run AI analysis first."))

        st.divider()
        st.markdown("### 📋 Full Decision Brief")
        st.markdown(ai_state.get("decision_brief", ""))

        targets = ai_state.get("price_targets", {})
        if targets:
            st.divider()
            st.subheader("Price Targets")
            c1, c2, c3, c4, c5 = st.columns(5)
            c1.metric("Entry Zone",
                      f"₹{targets.get('entry_zone_low',0):,.0f}–"
                      f"₹{targets.get('entry_zone_high',0):,.0f}")
            c2.metric("Stop Loss",    f"₹{targets.get('stop_loss',0):,.0f}",
                      delta=f"{targets.get('risk',0):+.1f}% risk",
                      delta_color="inverse")
            c3.metric("Target 1",     f"₹{targets.get('target_1',0):,.0f}",
                      delta=f"{targets.get('reward_t1',0):+.1f}%")
            c4.metric("Target 2",     f"₹{targets.get('target_2',0):,.0f}",
                      delta=f"{targets.get('reward_t2',0):+.1f}%")
            c5.metric("R/R Ratio",
                      f"{targets.get('risk_reward_ratio',0):.2f}:1")
    else:
        st.info("Click **Run Full AI Analysis** in the sidebar to generate the decision brief.")
        st.markdown("The AI brief synthesises all signal layers through 5 LangGraph agents and produces:")
        st.markdown("- Situation summary\n- Bull and bear cases\n- Specific action plan with price levels\n- Risk/reward calculation\n- Key trigger to watch")


# ── Macro sidebar addition ─────────────────────────────────────────
with st.sidebar:
    st.subheader("Macro Snapshot")
    df_vix = load_macro_data("india_vix", days=90)
    if not df_vix.empty:
        fig_vix = go.Figure(go.Scatter(
            x=df_vix["date"], y=df_vix["value"],
            fill="tozeroy", line=dict(color="#ce93d8", width=1.5),
            fillcolor="rgba(206,147,216,0.15)",
        ))
        fig_vix.update_layout(
            height=120, margin=dict(l=0,r=0,t=0,b=0),
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(showticklabels=False, showgrid=False),
            yaxis=dict(showgrid=False),
            showlegend=False,
        )
        st.caption("India VIX (90 days)")
        st.plotly_chart(fig_vix, use_container_width=True)

    if bundle and bundle.macro:
        m = bundle.macro
        st.metric("Nifty trend", m.nifty_trend)
        st.metric("Crude 1M",    f"{m.crude_1m_ret:+.1f}%" if m.crude_1m_ret else "N/A")
        st.metric("Gold 1M",     f"{m.gold_1m_ret:+.1f}%"  if m.gold_1m_ret  else "N/A")