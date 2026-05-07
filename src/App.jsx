import { useState, useEffect, useCallback } from "react";
import { api } from "./api";
import Gauge from "./components/Gauge";
import InfoTip from "./components/InfoTip";
import ChartTab from "./components/ChartTab";
import SignalsTab from "./components/SignalsTab";
import HistoricalTab from "./components/HistoricalTab";
import AIBriefTab from "./components/AIBriefTab";
import NewsTab from "./components/NewsTab";
import "./index.css";

const recColor = r => ({ BUY:"#00d97e",ADD:"#7ecf6e",HOLD:"#f5c842",REDUCE:"#f5874a",SELL:"#ff4560" }[r] || "#94a3b8");

const TABS = [
  { id:"chart",    label:"📈 Chart"    },
  { id:"signals",  label:"🎯 Signals"  },
  { id:"history",  label:"🕰 Historical"},
  { id:"ai",       label:"🤖 AI Brief" },
  { id:"news",     label:"📰 News"     },
];

export default function App() {
  const [symbols, setSymbols]    = useState(["MCX","KAYNES"]);
  const [symbol,  setSymbol]     = useState("MCX");
  const [horizon, setHorizon]    = useState("medium");
  const [tab,     setTab]        = useState("chart");
  const [bundle,  setBundle]     = useState(null);
  const [price,   setPrice]      = useState(null);
  const [news,    setNews]       = useState(null);
  const [aiData,  setAiData]     = useState(null);
  const [loading, setLoading]    = useState(false);
  const [aiLoading,setAiLoading] = useState(false);
  const [error,   setError]      = useState(null);

  useEffect(() => {
    api.watchlist().then(d => d.symbols && setSymbols(d.symbols)).catch(() => {});
  }, []);

  const loadData = useCallback(async () => {
    setLoading(true); setError(null); setBundle(null);
    try {
      const [b, p, n] = await Promise.all([
        api.bundle(symbol, horizon),
        api.price(symbol, 365),
        api.news(symbol),
      ]);
      setBundle(b); setPrice(p); setNews(n);
    } catch (e) {
      setError("Cannot connect to API. Make sure api.py is running on port 8000.");
    } finally {
      setLoading(false);
    }
  }, [symbol, horizon]);

  useEffect(() => { loadData(); setAiData(null); }, [loadData]);

  const runAI = async () => {
    setAiLoading(true);
    try {
      const data = await api.analyze(symbol, horizon);
      setAiData(data); setTab("ai");
    } catch (e) {
      alert("AI analysis failed. Check GROQ_API_KEY is set.");
    } finally {
      setAiLoading(false);
    }
  };

  const t  = bundle?.technical;
  const m  = bundle?.macro;
  const rc = recColor(bundle?.recommendation);

  // Metric strip data
  const metrics = t && m ? [
    {
      l: "RSI-14", v: t.rsi_14?.toFixed(1), note: t.rsi_signal,
      c: t.rsi_14 > 65 ? "#ff4560" : t.rsi_14 < 35 ? "#00d97e" : "#e2e8f0",
      tip: `Relative Strength Index — momentum indicator 0 to 100.\nAbove 70 = overbought (price may fall soon).\nBelow 30 = oversold (price may bounce).\nMCX currently at ${t.rsi_14?.toFixed(1)} — ${t.rsi_signal}.`,
    },
    {
      l: "ADX", v: t.adx?.toFixed(1),
      note: t.adx > 25 ? "strong trend" : t.adx > 18 ? "moderate" : "ranging",
      c: t.adx > 25 ? "#00d97e" : "#94a3b8",
      tip: `Average Directional Index — measures trend STRENGTH, not direction.\nAbove 25 = strong trend in place.\nBelow 18 = no clear trend, price ranging sideways.\nMCX at ${t.adx?.toFixed(1)} = ${t.adx > 25 ? "strong trend" : "moderate/ranging"}.`,
    },
    {
      l: "VIX", v: m.india_vix?.toFixed(1), note: m.vix_regime,
      c: m.india_vix > 20 ? "#ff4560" : m.india_vix > 16 ? "#f5c842" : "#00d97e",
      tip: `India VIX — market fear gauge.\nBelow 12 = very calm market.\n12-17 = normal anxiety.\n17-22 = elevated fear.\n22+ = panic/crisis mode.\nCurrently ${m.india_vix?.toFixed(1)} = ${m.vix_regime}.`,
    },
    {
      l: "EMA200", v: `₹${t.ema_200?.toLocaleString("en-IN")}`,
      note: t.close > t.ema_200 ? "above ✓" : "below ✗",
      c: t.close > t.ema_200 ? "#00d97e" : "#ff4560",
      tip: `200-day Exponential Moving Average — the most important trend line.\nPrice above EMA200 = structural bull market.\nPrice below EMA200 = structural bear market.\nMCX at ₹${t.close?.toLocaleString("en-IN")} is well above ₹${t.ema_200?.toLocaleString("en-IN")} — bullish structure.`,
    },
    {
      l: "52W High", v: `₹${t.high_52w?.toLocaleString("en-IN")}`,
      note: `${t.pct_from_52w_high?.toFixed(1)}% away`,
      c: "#f5c842",
      tip: `52-Week High — highest price in the last 52 weeks.\nActs as major psychological resistance.\nMCX at ₹${t.close?.toLocaleString("en-IN")} is only ${Math.abs(t.pct_from_52w_high?.toFixed(1))}% below its 52W high.\nBreaking above = strong bullish signal. Failing here = resistance confirmed.`,
    },
    {
      l: "Crude 1M",
      v: m.crude_1m_ret != null ? `${m.crude_1m_ret >= 0 ? "+" : ""}${m.crude_1m_ret?.toFixed(1)}%` : "N/A",
      note: "crude return",
      c: (m.crude_1m_ret || 0) >= 0 ? "#00d97e" : "#ff4560",
      tip: `Crude Oil 1-month return.\nDirectly relevant for MCX — higher crude volatility = more energy futures trading = higher MCX revenue.\nCrude ${(m.crude_1m_ret || 0) >= 0 ? "up" : "down"} ${Math.abs(m.crude_1m_ret || 0).toFixed(1)}% this month.`,
    },
    {
      l: "Gold 1M",
      v: m.gold_1m_ret != null ? `${m.gold_1m_ret >= 0 ? "+" : ""}${m.gold_1m_ret?.toFixed(1)}%` : "N/A",
      note: "gold return",
      c: (m.gold_1m_ret || 0) >= 0 ? "#00d97e" : "#ff4560",
      tip: `Gold 1-month return.\nGold is MCX's largest contract by volume.\nHigher gold prices + volatility = more gold futures trading = direct revenue boost for MCX.\nGold ${(m.gold_1m_ret || 0) >= 0 ? "up" : "down"} ${Math.abs(m.gold_1m_ret || 0).toFixed(1)}% this month.`,
    },
    {
      l: "ATR-14",
      v: `₹${t.atr_14?.toFixed(0)}`,
      note: "daily swing",
      c: "#94a3b8",
      tip: `Average True Range — expected daily price movement in ₹.\nMCX typically moves ₹${t.atr_14?.toFixed(0)} per day.\nUse this to size stop losses: stop loss = entry price ± (1.5 × ATR).\nHigher ATR = more volatile, wider stops needed.`,
    },
  ] : [];

  return (
    <div style={{ background: "var(--bg)", minHeight: "100vh", color: "var(--text)" }}>
      <div style={{ display: "flex", minHeight: "100vh" }}>

        {/* Sidebar */}
        <div style={{ width: 200, background: "#080b11", borderRight: "1px solid #1e293b",
                      padding: 16, display: "flex", flexDirection: "column",
                      gap: 16, flexShrink: 0 }}>
          <div style={{ fontSize: 16, fontWeight: 800, color: "#e2e8f0" }}>📊 StockSense</div>

          <div>
            <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 6 }}>STOCK</div>
            <select value={symbol} onChange={e => setSymbol(e.target.value)}
                    style={{ width: "100%", background: "#161d2e", border: "1px solid #1e293b",
                             color: "#e2e8f0", borderRadius: 8, padding: "8px 10px", fontSize: 13 }}>
              {symbols.map(s => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>

          <div>
            <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 6 }}>HORIZON</div>
            <select value={horizon} onChange={e => setHorizon(e.target.value)}
                    style={{ width: "100%", background: "#161d2e", border: "1px solid #1e293b",
                             color: "#e2e8f0", borderRadius: 8, padding: "8px 10px", fontSize: 13 }}>
              <option value="short">Short (days)</option>
              <option value="medium">Medium (weeks)</option>
              <option value="long">Long (months)</option>
            </select>
          </div>

          <button onClick={loadData} disabled={loading}
                  style={{ background: "#1e293b", color: "#e2e8f0", padding: 9,
                           borderRadius: 8, fontSize: 12, fontWeight: 600,
                           opacity: loading ? 0.6 : 1 }}>
            {loading ? "Loading..." : "⚡ Refresh Signals"}
          </button>

          <button onClick={runAI} disabled={aiLoading || loading}
                  style={{ background: "#1d4ed8", color: "#fff", padding: 9,
                           borderRadius: 8, fontSize: 12, fontWeight: 600,
                           opacity: aiLoading ? 0.6 : 1 }}>
            {aiLoading ? "AI running..." : "🤖 Run AI Brief"}
          </button>

          {aiLoading && (
            <div style={{ fontSize: 10, color: "#64748b", lineHeight: 1.6 }}>
              Running 5 LangGraph agents...<br />~20 seconds
            </div>
          )}

          <div style={{ marginTop: "auto", fontSize: 9, color: "#334155", lineHeight: 1.7 }}>
            Data: NSE · yfinance · RSS<br />
            AI: Groq llama-3.3-70b<br />
            DB: Supabase PostgreSQL
          </div>
        </div>

        {/* Main content */}
        <div style={{ flex: 1, overflow: "auto" }}>

          {/* Error banner */}
          {error && (
            <div style={{ background: "#450a0a", border: "1px solid #7f1d1d",
                          padding: "12px 16px", fontSize: 12, color: "#fca5a5" }}>
              ⚠ {error}
            </div>
          )}

          {/* Header */}
          {bundle && (
            <div style={{ background: "#0a0d14", borderBottom: "1px solid #1e293b",
                          padding: "12px 16px", display: "flex",
                          alignItems: "center", gap: 16, flexWrap: "wrap" }}>
              {/* Symbol + price */}
              <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                <div style={{ background: "#1e293b", borderRadius: 8, padding: "4px 14px",
                               fontSize: 18, fontWeight: 800, color: "#e2e8f0",
                               fontFamily: "monospace" }}>
                  {bundle.symbol}
                </div>
                {t && (
                  <div>
                    <div style={{ fontSize: 24, fontWeight: 800, color: "#e2e8f0",
                                   fontFamily: "monospace", lineHeight: 1 }}>
                      ₹{t.close?.toLocaleString("en-IN")}
                    </div>
                    <div style={{ fontSize: 11,
                                   color: t.pct_from_52w_high > -5 ? "#f5c842" : "#94a3b8" }}>
                      {t.pct_from_52w_high > 0 ? "+" : ""}{t.pct_from_52w_high?.toFixed(1)}% from 52W high
                    </div>
                  </div>
                )}
              </div>

              {/* Recommendation */}
              <div style={{ background: `${rc}18`, border: `1px solid ${rc}44`,
                             borderRadius: 10, padding: "8px 18px", textAlign: "center" }}>
                <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".1em", marginBottom: 2 }}>
                  RECOMMENDATION
                </div>
                <div style={{ fontSize: 20, fontWeight: 900, color: rc, fontFamily: "monospace" }}>
                  {bundle.recommendation}
                </div>
              </div>

              {/* Score gauge */}
              <div style={{ textAlign: "center" }}>
                <Gauge score={bundle.overall_score} size={88} />
                <div style={{ fontSize: 9, color: "#64748b", marginTop: -4 }}>
                  SCORE / 100 · {bundle.confidence}
                </div>
              </div>

              {/* Context */}
              <div style={{ flex: 1, minWidth: 150 }}>
                <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 4 }}>
                  CONTEXT
                </div>
                <div style={{ fontSize: 11, color: "#94a3b8", lineHeight: 1.6 }}>
                  {bundle.context_summary}
                </div>
              </div>
            </div>
          )}

          {/* Metric strip with inline tooltips */}
          {bundle && metrics.length > 0 && (
            <div className="scroll-x"
                 style={{ background: "#080b11", borderBottom: "1px solid #1e293b", display: "flex" }}>
              {metrics.map(({ l, v, note, c, tip }) => (
                <div key={l} className="metric-cell"
                     style={{ padding: "8px 14px", borderRight: "1px solid #1e293b",
                               minWidth: 92, textAlign: "center", flexShrink: 0 }}>
                  <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".07em",
                                marginBottom: 2, display: "flex", alignItems: "center",
                                justifyContent: "center", gap: 3 }}>
                    {l} <span style={{ color: "#334155" }}>ⓘ</span>
                  </div>
                  <div style={{ fontSize: 14, fontWeight: 700, color: c,
                                fontFamily: "monospace" }}>{v}</div>
                  <div style={{ fontSize: 9, color: "#475569" }}>{note}</div>
                  {/* Tooltip */}
                  <div className="metric-tip">
                    <strong style={{ display: "block", marginBottom: 5, color: "#e2e8f0",
                                     fontSize: 12 }}>{l}</strong>
                    {tip.split("\n").map((line, i) => (
                      <div key={i} style={{ marginBottom: 2 }}>{line}</div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Tab bar */}
          <div style={{ display: "flex", gap: 2, padding: "8px 16px",
                         borderBottom: "1px solid #1e293b", background: "#0a0d14",
                         overflowX: "auto" }}>
            {TABS.map(({ id, label }) => (
              <button key={id} onClick={() => setTab(id)}
                      style={{ padding: "6px 14px", borderRadius: 8, fontSize: 12,
                               fontWeight: 600,
                               background: tab === id ? "#1e293b" : "transparent",
                               color: tab === id ? "#e2e8f0" : "#64748b",
                               transition: "all .15s", flexShrink: 0 }}>
                {label}
              </button>
            ))}
          </div>

          {/* Tab content */}
          {loading ? (
            <div style={{ display: "flex", alignItems: "center", justifyContent: "center",
                           height: 300, color: "#64748b" }}>
              Loading signals for {symbol}...
            </div>
          ) : (
            <div style={{ padding: "14px 16px", maxWidth: 1100 }}>
              {tab === "chart"   && <ChartTab     priceData={price}  bundle={bundle} />}
              {tab === "signals" && <SignalsTab    bundle={bundle} />}
              {tab === "history" && <HistoricalTab bundle={bundle} />}
              {tab === "ai"      && <AIBriefTab    aiData={aiData}    bundle={bundle}
                                                   onRunAnalysis={runAI} loading={aiLoading} />}
              {tab === "news"    && <NewsTab       newsData={news} />}
            </div>
          )}

        </div>
      </div>
    </div>
  );
}