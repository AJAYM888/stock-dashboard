export default function AIBriefTab({ aiData, bundle, onRunAnalysis, loading }) {
  const t = bundle?.technical;

  if (!aiData) return (
    <div className="card" style={{ textAlign: "center", padding: 40 }}>
      <div style={{ fontSize: 32, marginBottom: 12 }}>🤖</div>
      <div style={{ fontSize: 14, color: "#94a3b8", marginBottom: 20, lineHeight: 1.7 }}>
        Run the full AI analysis to get a LangGraph-generated decision brief
        with specific price targets, bull/bear cases, and action plan.
      </div>
      <button onClick={onRunAnalysis} disabled={loading}
              style={{ background: "#3b82f6", color: "#fff", padding: "10px 28px",
                       borderRadius: 8, fontSize: 13, fontWeight: 600, cursor: loading ? "wait" : "pointer",
                       opacity: loading ? 0.7 : 1 }}>
        {loading ? "Running 5 agents... (~20s)" : "🚀 Run AI Analysis (Groq free)"}
      </button>
      <div style={{ fontSize: 10, color: "#475569", marginTop: 10 }}>
        Technical → Fundamental → Macro → Synthesis → Decision
      </div>
    </div>
  );

  const targets = aiData.price_targets || {};
  const rr = targets.risk_reward_ratio;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {/* Situation */}
      <div className="card" style={{ borderLeft: "3px solid #3b82f6" }}>
        <div style={{ fontSize: 9, color: "#3b82f6", letterSpacing: ".08em", marginBottom: 6 }}>SITUATION SUMMARY</div>
        <div style={{ fontSize: 13, color: "#cbd5e1", lineHeight: 1.8 }}>
          {aiData.technical_analysis || aiData.decision_brief?.split("\n")[0]}
        </div>
      </div>

      {/* Bull / Bear */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
        <div className="card" style={{ borderLeft: "3px solid #00d97e" }}>
          <div style={{ fontSize: 9, color: "#00d97e", letterSpacing: ".08em", marginBottom: 8 }}>🟢 BULL CASE</div>
          <div style={{ fontSize: 12, color: "#cbd5e1", lineHeight: 1.8 }}>{aiData.bull_case}</div>
        </div>
        <div className="card" style={{ borderLeft: "3px solid #ff4560" }}>
          <div style={{ fontSize: 9, color: "#ff4560", letterSpacing: ".08em", marginBottom: 8 }}>🔴 BEAR CASE</div>
          <div style={{ fontSize: 12, color: "#cbd5e1", lineHeight: 1.8 }}>{aiData.bear_case}</div>
        </div>
      </div>

      {/* Price ladder */}
      {t && targets.target_1 && (
        <div className="card">
          <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 12 }}>
            PRICE TARGETS
          </div>
          <div style={{ background: "#0d1117", borderRadius: 10, padding: "12px 16px" }}>
            {[
              { l: "T2 — Optimistic target",  p: targets.target_2,       c: "#00d97e", pct: `+${targets.reward_t2?.toFixed(1)}%` },
              { l: "T1 — Conservative target",p: targets.target_1,       c: "#7ecf6e", pct: `+${targets.reward_t1?.toFixed(1)}%` },
              { l: "● CMP — Current price",   p: t.close,                c: "#e2e8f0", pct: "today", bold: true },
              { l: "Entry zone",              p: targets.entry_zone_low,  c: "#f5c842", pct: "buy zone" },
              { l: "Stop loss — exit if broken",p: targets.stop_loss,    c: "#ff4560", pct: `-${targets.risk?.toFixed(1)}%` },
            ].map(({ l, p, c, pct, bold }) => (
              <div key={l} style={{ display: "flex", alignItems: "center", gap: 10,
                                    padding: "8px 0", borderBottom: "1px solid #1e293b" }}>
                <span style={{ fontSize: 10, color: "#475569", minWidth: 160, lineHeight: 1.4 }}>{l}</span>
                <span style={{ flex: 1, height: 1, background: bold ? c : "#1e293b" }} />
                <span style={{ fontSize: bold ? 16 : 13, fontWeight: bold ? 800 : 600,
                               color: c, fontFamily: "monospace", minWidth: 100, textAlign: "right" }}>
                  ₹{p?.toLocaleString("en-IN")}
                </span>
                <span style={{ fontSize: 10, color: "#64748b", minWidth: 55, textAlign: "right" }}>{pct}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* R/R stats */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(120px,1fr))", gap: 10 }}>
        {[
          { l: "Downside risk",   v: `-${targets.risk?.toFixed(1)}%`,      c: "#ff4560" },
          { l: "Upside to T1",    v: `+${targets.reward_t1?.toFixed(1)}%`, c: "#00d97e" },
          { l: "Upside to T2",    v: `+${targets.reward_t2?.toFixed(1)}%`, c: "#00d97e" },
          { l: "R/R Ratio",       v: `${rr?.toFixed(2)}:1`,                c: rr >= 1 ? "#00d97e" : "#ff4560" },
        ].map(({ l, v, c }) => (
          <div key={l} className="card">
            <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 6 }}>{l}</div>
            <div style={{ fontSize: 18, fontWeight: 800, color: c, fontFamily: "monospace" }}>{v}</div>
          </div>
        ))}
      </div>

      {/* Full brief */}
      <div className="card">
        <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 12 }}>FULL DECISION BRIEF</div>
        <div style={{ fontSize: 12, color: "#94a3b8", lineHeight: 1.9, whiteSpace: "pre-wrap" }}>
          {aiData.decision_brief}
        </div>
      </div>
    </div>
  );
}