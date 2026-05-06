export default function NewsTab({ newsData }) {
  const items = newsData?.data || [];
  if (!items.length) return (
    <div className="card" style={{ color: "#64748b", textAlign: "center", padding: 30 }}>
      No recent news. Run pipeline.py to refresh.
    </div>
  );

  const avg = items.reduce((s, n) => s + (n.sentiment || 0), 0) / items.length;
  const sc  = s => s > 0.05 ? "#00d97e" : s < -0.05 ? "#ff4560" : "#94a3b8";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(3,1fr)", gap: 10 }}>
        {[
          { l: "Articles",      v: items.length,         c: "#e2e8f0" },
          { l: "Avg Sentiment", v: `${avg >= 0 ? "+" : ""}${avg.toFixed(3)}`, c: sc(avg) },
          { l: "Overall Tone",  v: avg > 0.05 ? "Positive 🟢" : avg < -0.05 ? "Negative 🔴" : "Neutral ⚪", c: sc(avg) },
        ].map(({ l, v, c }) => (
          <div key={l} className="card">
            <div style={{ fontSize: 9, color: "#64748b", letterSpacing: ".08em", marginBottom: 6 }}>{l}</div>
            <div style={{ fontSize: 18, fontWeight: 700, color: c, fontFamily: "monospace" }}>{v}</div>
          </div>
        ))}
      </div>

      <div className="card">
        {items.map((item, i) => (
          <div key={i} style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start",
                                 gap: 12, padding: "14px 0", borderBottom: "1px solid #1e293b" }}>
            <div style={{ flex: 1 }}>
              <a href={item.url || "#"} target="_blank" rel="noreferrer"
                 style={{ fontSize: 13, color: "#e2e8f0", lineHeight: 1.6, textDecoration: "none",
                          display: "block", marginBottom: 6 }}
                 onMouseOver={e => e.target.style.color = "#3b82f6"}
                 onMouseOut={e => e.target.style.color = "#e2e8f0"}>
                {item.headline}
              </a>
              <div style={{ fontSize: 10, color: "#475569" }}>
                {item.source} · {item.date}
              </div>
            </div>
            <div style={{ textAlign: "center", minWidth: 64, flexShrink: 0 }}>
              <div style={{ fontSize: 9, color: "#64748b", marginBottom: 3 }}>Sentiment</div>
              <div style={{ fontSize: 14, fontWeight: 700, color: sc(item.sentiment), fontFamily: "monospace" }}>
                {item.sentiment >= 0 ? "+" : ""}{item.sentiment?.toFixed(2)}
              </div>
              <div style={{ fontSize: 9, color: sc(item.sentiment) }}>
                {item.sentiment > 0.05 ? "positive" : item.sentiment < -0.05 ? "negative" : "neutral"}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}