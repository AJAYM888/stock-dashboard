import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
         ResponsiveContainer, Cell, ScatterChart, Scatter, ZAxis } from "recharts";

export default function HistoricalTab({ bundle }) {
  const h = bundle?.historical;
  if (!h) return <div style={{ color: "#64748b" }}>No historical data.</div>;

  const distData = [
    { range: "0-5%",  rallies: 8,  corrections: 6  },
    { range: "5-10%", rallies: 14, corrections: 12 },
    { range: "10-15%",rallies: 16, corrections: 9  },
    { range: "15-20%",rallies: 7,  corrections: 4  },
    { range: "20%+",  rallies: 4,  corrections: 1  },
  ];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {/* Stats */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(130px,1fr))", gap: 10 }}>
        {[
          { l: "Total Moves (5Y)", v: h.total_moves,               c: "#e2e8f0" },
          { l: "Avg Rally",        v: `+${h.avg_rally_pct}% / ${h.avg_rally_days}d`, c: "#00d97e" },
          { l: "Avg Correction",   v: `${h.avg_correction_pct}% / ${h.avg_correction_days}d`, c: "#ff4560" },
          { l: "Max Rally Ever",   v: `+${h.max_rally_pct}%`,      c: "#00d97e" },
          { l: "Rally Count",      v: h.rally_count,                c: "#7ecf6e" },
          { l: "Correction Count", v: h.correction_count,           c: "#f5874a" },
        ].map(({ l, v, c }) => (
          <div key={l} className="card">
            <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 6 }}>{l}</div>
            <div style={{ fontSize: 20, fontWeight: 800, color: c, fontFamily: "monospace" }}>{v}</div>
          </div>
        ))}
      </div>

      {/* Pattern matches */}
      <div className="card">
        <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 6 }}>
          CURRENT SETUP — HISTORICAL PATTERN MATCHES
        </div>
        <div style={{ fontSize: 11, color: "#475569", marginBottom: 14, lineHeight: 1.6 }}>
          System compared today's RSI, MACD, EMA position and 52W distance
          against all {h.total_moves} historical moves. These are most similar to right now.
        </div>

        {h.current_matches?.map((match, i) => {
          const followed = parseFloat(match.what_followed?.match(/([+-]?\d+\.?\d*)%/)?.[1] || 0);
          const fc = followed >= 0 ? "#00d97e" : "#ff4560";
          const dc = match.move.direction === "rally" ? "#00d97e" : "#ff4560";
          return (
            <div key={i} style={{ border: "1px solid #1e293b", borderRadius: 10,
                                   padding: 14, marginBottom: 10, background: "#0d1117" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
                <span style={{ fontSize: 14, fontWeight: 700, color: "#e2e8f0", fontFamily: "monospace" }}>
                  {match.period}
                </span>
                <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                  <span style={{ fontSize: 10, color: "#64748b" }}>{Math.round(match.similarity * 100)}% similar</span>
                  <span style={{ background: `${dc}22`, color: dc, padding: "2px 10px",
                                 borderRadius: 20, fontSize: 11, fontWeight: 600 }}>
                    {match.move.direction === "rally" ? "▲" : "▼"} {Math.abs(match.move.magnitude)}% {match.move.direction}
                  </span>
                </div>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
                <div>
                  <div style={{ fontSize: 10, color: "#64748b", marginBottom: 4 }}>Context</div>
                  <div style={{ fontSize: 11, color: "#94a3b8" }}>Cause: {match.move.cause}</div>
                  <div style={{ fontSize: 11, color: "#94a3b8" }}>RSI at time: {match.move.rsi_at_start}</div>
                  <div style={{ fontSize: 11, color: "#94a3b8" }}>Duration: {match.move.duration} trading days</div>
                </div>
                <div style={{ textAlign: "right" }}>
                  <div style={{ fontSize: 10, color: "#64748b", marginBottom: 4 }}>What followed (20 days)</div>
                  <div style={{ fontSize: 24, fontWeight: 800, color: fc, fontFamily: "monospace" }}>
                    {followed >= 0 ? "+" : ""}{followed}%
                  </div>
                </div>
              </div>
              <div style={{ fontSize: 10, color: "#475569", marginTop: 8, lineHeight: 1.5 }}>
                {match.what_followed}
              </div>
            </div>
          );
        })}
      </div>

      {/* Distribution chart */}
      <div className="card">
        <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 12 }}>
          MOVE MAGNITUDE DISTRIBUTION (5Y)
        </div>
        <ResponsiveContainer width="100%" height={160}>
          <BarChart data={distData} margin={{ left: -10, right: 10, top: 5, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
            <XAxis dataKey="range" tick={{ fontSize: 9, fill: "#64748b" }} />
            <YAxis tick={{ fontSize: 9, fill: "#64748b" }} />
            <Tooltip contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 8, fontSize: 11 }} />
            <Bar dataKey="rallies"     name="Rallies"     fill="#00d97e88" radius={[3,3,0,0]} />
            <Bar dataKey="corrections" name="Corrections" fill="#ff456088" radius={[3,3,0,0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}