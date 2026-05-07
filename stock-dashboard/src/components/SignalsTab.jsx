import Gauge from "./Gauge";
import InfoTip from "./InfoTip";

const scColor = s =>
  s >= 40 ? "#00d97e" : s >= 10 ? "#7ecf6e" :
  s >= -10 ? "#f5c842" : s >= -40 ? "#f5874a" : "#ff4560";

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
      <div style={{ background: "#1e293b", borderRadius: 4, height: 6 }}>
        <div style={{ width: `${value * 100}%`, background: color, height: 6, borderRadius: 4, transition: "width .4s" }} />
      </div>
    </div>
  );
}

function LevelRow({ label, price, current, term }) {
  const pct = ((price - current) / current * 100).toFixed(2);
  const above = price > current;
  return (
    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center",
                  padding: "8px 0", borderBottom: "1px solid #1e293b" }}>
      <InfoTip term={term || label}>
        <span style={{ fontSize: 11, color: "#64748b", fontFamily: "monospace", minWidth: 30 }}>{label}</span>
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

  const { technical: t, fundamental: f, macro: m, weights_used: w,
          primary_risk, primary_opp, context_summary } = bundle;

  const scores = [
    { l: "Technical",   score: t?.score || 0, color: "#3b82f6", sub: `RSI ${t?.rsi_14} · ${t?.trend_signal}` },
    { l: "Fundamental", score: f?.score || 0, color: "#a855f7", sub: `PE ${f?.pe?.toFixed(1)} · ${f?.growth_signal}` },
    { l: "Macro",       score: m?.score || 0, color: "#f97316", sub: `VIX ${m?.india_vix} · ${m?.market_regime}` },
    { l: "Historical",  score: 15,             color: "#10b981", sub: "Pattern matched" },
  ];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {/* Score cards */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(150px,1fr))", gap: 10 }}>
        {scores.map(({ l, score, color, sub }) => (
          <div key={l} className="card" style={{ textAlign: "center" }}>
            <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 6 }}>{l.toUpperCase()}</div>
            <Gauge score={score} size={90} />
            <div style={{ fontSize: 10, color: "#64748b", marginTop: 4 }}>{sub}</div>
          </div>
        ))}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
        {/* Weights */}
        <div className="card">
          <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 12 }}>
            CONTEXTUAL WEIGHTS
          </div>
          {w && <>
            <WeightBar label="Technical"   term="RSI"  value={w.technical}   color="#3b82f6" />
            <WeightBar label="Fundamental" term="PE"   value={w.fundamental} color="#a855f7" />
            <WeightBar label="Macro"       term="VIX"  value={w.macro}        color="#f97316" />
            <WeightBar label="Historical"              value={w.historical}   color="#10b981" />
          </>}
          <div style={{ fontSize: 10, color: "#475569", marginTop: 10, lineHeight: 1.7 }}>
            {context_summary}
          </div>
        </div>

        {/* S/R levels */}
        <div className="card">
          <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 8 }}>
            SUPPORT & RESISTANCE
          </div>
          {t && <>
            {[["R3", t.r3, "R3"], ["R2", t.r2, "R2"], ["R1", t.r1, "R1"]].map(([l, p, term]) => (
              <LevelRow key={l} label={l} price={p} current={t.close} term={term} />
            ))}
            {/* CMP highlight */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center",
                          padding: "8px 6px", margin: "4px 0", background: "#ffffff08", borderRadius: 6 }}>
              <InfoTip term="CMP">
                <span style={{ fontSize: 11, color: "#e2e8f0", fontWeight: 700, fontFamily: "monospace" }}>● CMP</span>
              </InfoTip>
              <span style={{ fontSize: 16, color: "#e2e8f0", fontFamily: "monospace", fontWeight: 800 }}>
                ₹{t.close?.toLocaleString("en-IN")}
              </span>
              <span style={{ fontSize: 10, color: "#64748b" }}>today</span>
            </div>
            {[["S1", t.s1, "S1"], ["S2", t.s2, "S2"], ["S3", t.s3, "S3"]].map(([l, p, term]) => (
              <LevelRow key={l} label={l} price={p} current={t.close} term={term} />
            ))}
          </>}
        </div>
      </div>

      {/* Technical detail row */}
      {t && (
        <div className="card">
          <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 12 }}>INDICATORS</div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(130px,1fr))", gap: 10 }}>
            {[
              { l: "RSI-14",    term: "RSI",   v: t.rsi_14?.toFixed(1),   note: t.rsi_signal,    c: t.rsi_14 > 65 ? "#ff4560" : t.rsi_14 < 35 ? "#00d97e" : "#e2e8f0" },
              { l: "ADX",       term: "ADX",   v: t.adx?.toFixed(1),      note: t.adx > 25 ? "strong" : "ranging", c: t.adx > 25 ? "#00d97e" : "#94a3b8" },
              { l: "ATR-14",    term: "ATR",   v: `₹${t.atr_14?.toFixed(0)}`, note: "daily range",c: "#94a3b8" },
              { l: "Stoch %K",  v: t.stoch_k?.toFixed(1), note: t.stoch_k > 80 ? "overbought" : t.stoch_k < 20 ? "oversold" : "neutral", c: "#94a3b8" },
              { l: "BB Pos",    v: (t.bb_position * 100)?.toFixed(0) + "%", note: "in BB band",  c: t.bb_position > 0.8 ? "#ff4560" : t.bb_position < 0.2 ? "#00d97e" : "#94a3b8" },
              { l: "MACD",      term: "MACD",  v: t.macd_signal,           note: `hist ${t.macd_histogram?.toFixed(2)}`, c: t.macd_histogram > 0 ? "#00d97e" : "#ff4560" },
            ].map(({ l, term, v, note, c }) => (
              <div key={l} style={{ background: "#0d1117", borderRadius: 8, padding: 10 }}>
                <InfoTip term={term || l}>
                  <div style={{ fontSize: 9, color: "#64748b", marginBottom: 4 }}>{l}</div>
                </InfoTip>
                <div style={{ fontSize: 16, fontWeight: 700, color: c, fontFamily: "monospace" }}>{v}</div>
                <div style={{ fontSize: 9, color: "#475569", marginTop: 2 }}>{note}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Risk / Opp */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
        <div className="card" style={{ borderLeft: "3px solid #ff4560" }}>
          <div style={{ fontSize: 9, color: "#ff4560", letterSpacing: ".08em", marginBottom: 6 }}>⚠ PRIMARY RISK</div>
          <div style={{ fontSize: 12, color: "#cbd5e1", lineHeight: 1.7 }}>{primary_risk}</div>
        </div>
        <div className="card" style={{ borderLeft: "3px solid #00d97e" }}>
          <div style={{ fontSize: 9, color: "#00d97e", letterSpacing: ".08em", marginBottom: 6 }}>↑ PRIMARY OPPORTUNITY</div>
          <div style={{ fontSize: 12, color: "#cbd5e1", lineHeight: 1.7 }}>{primary_opp}</div>
        </div>
      </div>
    </div>
  );
}