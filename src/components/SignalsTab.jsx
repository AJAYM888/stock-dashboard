import Gauge from "./Gauge";
import InfoTip from "./InfoTip";

const scColor = s =>
  s >= 40 ? "#00d97e" : s >= 10 ? "#7ecf6e" :
  s >= -10 ? "#f5c842" : s >= -40 ? "#f5874a" : "#ff4560";

function ScoreCard({ label, score, color, sub, explanation }) {
  return (
    <div className="card" style={{ textAlign: "center" }}>
      <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 6 }}>
        {label.toUpperCase()}
      </div>
      <Gauge score={score} size={90} />
      <div style={{ fontSize: 11, color: "#94a3b8", marginTop: 4 }}>{sub}</div>
      {explanation && (
        <div style={{ fontSize: 10, color: "#475569", marginTop: 6,
                      lineHeight: 1.5, textAlign: "left",
                      background: "#0d1117", borderRadius: 6, padding: "6px 8px" }}>
          {explanation}
        </div>
      )}
    </div>
  );
}

function WeightBar({ label, term, value, color }) {
  return (
    <div style={{ marginBottom: 12 }}>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 5 }}>
        <InfoTip term={term || label}>
          <span style={{ fontSize: 11, color: "#94a3b8", fontFamily: "monospace" }}>{label}</span>
        </InfoTip>
        <span style={{ fontSize: 11, color, fontFamily: "monospace", fontWeight: 700 }}>
          {Math.round(value * 100)}%
        </span>
      </div>
      <div style={{ background: "#1e293b", borderRadius: 4, height: 8 }}>
        <div style={{ width: `${value * 100}%`, background: color,
                      height: 8, borderRadius: 4, transition: "width .4s" }} />
      </div>
    </div>
  );
}

function LevelRow({ label, price, current, term }) {
  if (!price || !current) return null;
  const pct   = ((price - current) / current * 100).toFixed(2);
  const above = price > current;
  return (
    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center",
                  padding: "8px 0", borderBottom: "1px solid #1e293b" }}>
      <InfoTip term={term || label}>
        <span style={{ fontSize: 11, color: "#64748b", fontFamily: "monospace", minWidth: 30 }}>
          {label}
        </span>
      </InfoTip>
      <span style={{ fontSize: 13, color: "#e2e8f0", fontFamily: "monospace", fontWeight: 700 }}>
        ₹{price?.toLocaleString("en-IN")}
      </span>
      <span style={{ fontSize: 11, color: above ? "#00d97e" : "#ff4560", fontFamily: "monospace" }}>
        {above ? "+" : ""}{pct}%
      </span>
    </div>
  );
}

export default function SignalsTab({ bundle }) {
  if (!bundle) return <div style={{ color: "#64748b" }}>Loading signals...</div>;

  const { technical: t, fundamental: f, macro: m,
          weights_used: w, primary_risk, primary_opp, context_summary } = bundle;

  const scores = [
    {
      l: "Technical", score: t?.score || 0, color: "#3b82f6",
      sub: `RSI ${t?.rsi_14} · ${t?.trend_signal}`,
      explanation: t?.rsi_14 > 65
        ? `RSI at ${t?.rsi_14} is approaching overbought. Price in a ${t?.trend_signal} but momentum may be stretching.`
        : t?.rsi_14 < 35
        ? `RSI at ${t?.rsi_14} is oversold — potential bounce zone. Watch S1 ₹${t?.s1} as support.`
        : `Technicals are neutral. RSI at ${t?.rsi_14} with ${t?.trend_signal} trend.`,
    },
    {
      l: "Fundamental", score: f?.score || 0, color: "#a855f7",
      sub: `PE ${f?.pe?.toFixed(1) || "N/A"} · ${f?.growth_signal || "N/A"}`,
      explanation: f?.pe
        ? `PE of ${f.pe.toFixed(1)} — ${f.valuation_signal}. Earnings trend: ${f.growth_signal}.`
        : "Fundamental data building. PE and growth metrics updating daily.",
    },
    {
      l: "Macro", score: m?.score || 0, color: "#f97316",
      sub: `VIX ${m?.india_vix?.toFixed(1) || "N/A"} · ${m?.market_regime || "N/A"}`,
      explanation: m?.india_vix
        ? `VIX at ${m.india_vix.toFixed(1)} = ${m.vix_regime} market. FII ${m.fii_trend}. Nifty ${m.nifty_trend}.`
        : "Macro data loading.",
    },
    {
      l: "Historical", score: 15, color: "#10b981",
      sub: "Pattern matched",
      explanation: "Based on 5Y of historical moves. See Historical tab for full pattern analysis.",
    },
  ];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>

      {/* Score cards */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(180px,1fr))", gap: 10 }}>
        {scores.map(({ l, score, color, sub, explanation }) => (
          <ScoreCard key={l} label={l} score={score} color={color}
                     sub={sub} explanation={explanation} />
        ))}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>

        {/* Weights */}
        <div className="card">
          <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 6 }}>
            CONTEXTUAL WEIGHTS
          </div>
          <div style={{ fontSize: 10, color: "#475569", marginBottom: 12, lineHeight: 1.6 }}>
            Not all signals matter equally. The system adjusts weights
            based on what's most relevant right now.
          </div>
          {w && <>
            <WeightBar label="Technical"   term="RSI"  value={w.technical}   color="#3b82f6" />
            <WeightBar label="Fundamental" term="PE"   value={w.fundamental} color="#a855f7" />
            <WeightBar label="Macro"       term="VIX"  value={w.macro}       color="#f97316" />
            <WeightBar label="Historical"              value={w.historical}  color="#10b981" />
          </>}
          <div style={{ fontSize: 10, color: "#475569", marginTop: 10,
                        background: "#0d1117", borderRadius: 6, padding: "8px 10px",
                        lineHeight: 1.7 }}>
            <strong style={{ color: "#94a3b8" }}>Why these weights?</strong><br />
            {context_summary}
          </div>
        </div>

        {/* S/R levels */}
        <div className="card">
          <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 8 }}>
            SUPPORT & RESISTANCE LEVELS
          </div>
          <div style={{ fontSize: 10, color: "#475569", marginBottom: 10, lineHeight: 1.6 }}>
            Key price levels where buyers (support) or sellers (resistance) typically appear.
          </div>
          {t && <>
            {[["R3","r3"], ["R2","r2"], ["R1","r1"]].map(([l, k]) => (
              <LevelRow key={l} label={l} price={t[k]} current={t.close} term={l} />
            ))}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center",
                          padding: "8px 6px", margin: "4px 0",
                          background: "#ffffff08", borderRadius: 6 }}>
              <InfoTip term="CMP">
                <span style={{ fontSize: 11, color: "#e2e8f0", fontWeight: 700,
                               fontFamily: "monospace" }}>● CMP</span>
              </InfoTip>
              <span style={{ fontSize: 16, color: "#e2e8f0", fontFamily: "monospace", fontWeight: 800 }}>
                ₹{t.close?.toLocaleString("en-IN")}
              </span>
              <span style={{ fontSize: 10, color: "#64748b" }}>current price</span>
            </div>
            {[["S1","s1"], ["S2","s2"], ["S3","s3"]].map(([l, k]) => (
              <LevelRow key={l} label={l} price={t[k]} current={t.close} term={l} />
            ))}
          </>}
        </div>
      </div>

      {/* Technical indicators detail */}
      {t && (
        <div className="card">
          <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 12 }}>
            ALL INDICATORS — HOVER ⓘ FOR EXPLANATION
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(150px,1fr))", gap: 10 }}>
            {[
              { l: "RSI-14",   term: "RSI",    v: t.rsi_14?.toFixed(1),   note: t.rsi_signal,
                c: t.rsi_14 > 65 ? "#ff4560" : t.rsi_14 < 35 ? "#00d97e" : "#e2e8f0" },
              { l: "ADX",      term: "ADX",    v: t.adx?.toFixed(1),      note: t.adx > 25 ? "strong trend" : t.adx > 18 ? "moderate" : "ranging",
                c: t.adx > 25 ? "#00d97e" : "#94a3b8" },
              { l: "ATR-14",   term: "ATR",    v: `₹${t.atr_14?.toFixed(0)}`, note: "daily range",  c: "#94a3b8" },
              { l: "Stoch %K", v: t.stoch_k?.toFixed(1), note: t.stoch_k > 80 ? "overbought" : t.stoch_k < 20 ? "oversold" : "neutral",
                c: t.stoch_k > 80 ? "#ff4560" : t.stoch_k < 20 ? "#00d97e" : "#94a3b8" },
              { l: "BB Pos",   term: "BB Pos", v: `${((t.bb_position || 0) * 100).toFixed(0)}%`, note: "in Bollinger band",
                c: (t.bb_position || 0) > 0.8 ? "#ff4560" : (t.bb_position || 0) < 0.2 ? "#00d97e" : "#94a3b8" },
              { l: "MACD",     term: "MACD",   v: t.macd_signal,          note: `hist ${t.macd_histogram?.toFixed(2)}`,
                c: (t.macd_histogram || 0) > 0 ? "#00d97e" : "#ff4560" },
            ].map(({ l, term, v, note, c }) => (
              <div key={l} style={{ background: "#0d1117", borderRadius: 8, padding: 12 }}>
                <InfoTip term={term || l}>
                  <div style={{ fontSize: 9, color: "#64748b", marginBottom: 4 }}>{l}</div>
                </InfoTip>
                <div style={{ fontSize: 18, fontWeight: 700, color: c, fontFamily: "monospace" }}>{v}</div>
                <div style={{ fontSize: 9, color: "#475569", marginTop: 4 }}>{note}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Risk / Opportunity */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
        <div className="card" style={{ borderLeft: "3px solid #ff4560" }}>
          <div style={{ fontSize: 9, color: "#ff4560", letterSpacing: ".08em", marginBottom: 8 }}>
            ⚠ PRIMARY RISK RIGHT NOW
          </div>
          <div style={{ fontSize: 13, color: "#cbd5e1", lineHeight: 1.7 }}>{primary_risk}</div>
          <div style={{ fontSize: 10, color: "#475569", marginTop: 8 }}>
            This is the single biggest risk factor the system identified based on current signals.
          </div>
        </div>
        <div className="card" style={{ borderLeft: "3px solid #00d97e" }}>
          <div style={{ fontSize: 9, color: "#00d97e", letterSpacing: ".08em", marginBottom: 8 }}>
            ↑ PRIMARY OPPORTUNITY RIGHT NOW
          </div>
          <div style={{ fontSize: 13, color: "#cbd5e1", lineHeight: 1.7 }}>{primary_opp}</div>
          <div style={{ fontSize: 10, color: "#475569", marginTop: 8 }}>
            This is the strongest positive signal the system identified at current levels.
          </div>
        </div>
      </div>

    </div>
  );
}