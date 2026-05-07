import { useMemo } from "react";
import {
  ComposedChart, Area, Line, Bar, XAxis, YAxis,
  CartesianGrid, Tooltip, ResponsiveContainer,
  ReferenceLine, Cell,
} from "recharts";
import InfoTip from "./InfoTip";

function addIndicators(raw) {
  if (!raw?.length) return [];
  const data = raw.map(d => ({ ...d }));
  const close = data.map(d => d.close);

  // EMAs
  const ema = (span) => {
    const k = 2 / (span + 1); let e = close[0];
    return close.map((c, i) => { if (i === 0) { e = c; return Math.round(e); } e = c * k + e * (1 - k); return Math.round(e); });
  };
  const e20 = ema(20), e50 = ema(50), e200 = ema(200);
  data.forEach((d, i) => { d.ema20 = e20[i]; d.ema50 = e50[i]; d.ema200 = e200[i]; });

  // RSI
  let ag = 0, al = 0;
  data.forEach((d, i) => {
    if (i === 0) { d.rsi = 50; return; }
    const diff = close[i] - close[i - 1];
    const g = diff > 0 ? diff : 0, l = diff < 0 ? -diff : 0;
    if (i < 14) { d.rsi = 50; return; }
    if (i === 14) {
      ag = 0; al = 0;
      for (let j = 1; j < 14; j++) {
        const df = close[j] - close[j - 1];
        ag += df > 0 ? df : 0; al += df < 0 ? -df : 0;
      }
      ag /= 13; al /= 13;
    }
    ag = (ag * 13 + g) / 14; al = (al * 13 + l) / 14;
    const rs = al === 0 ? 100 : ag / al;
    d.rsi = Math.round(100 - 100 / (1 + rs));
  });

  // MACD
  const e12 = ema(12), e26 = ema(26);
  const macdLine = data.map((_, i) => e12[i] - e26[i]);
  let sig = macdLine[0];
  data.forEach((d, i) => {
    sig = macdLine[i] * (2 / 10) + sig * (8 / 10);
    d.macd_hist = +(macdLine[i] - sig).toFixed(2);
  });

  return data;
}

const FmtTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  const d = payload[0]?.payload || {};
  return (
    <div style={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 8, padding: "8px 12px", fontSize: 11, fontFamily: "monospace" }}>
      <div style={{ color: "#94a3b8", marginBottom: 4 }}>{label}</div>
      <div style={{ color: "#e2e8f0" }}>Close: ₹{d.close?.toLocaleString("en-IN")}</div>
      {d.ema20 && <div style={{ color: "#ffeb3b" }}>EMA20: ₹{d.ema20?.toLocaleString("en-IN")}</div>}
      {d.ema50 && <div style={{ color: "#ff9800" }}>EMA50: ₹{d.ema50?.toLocaleString("en-IN")}</div>}
      {d.rsi   && <div style={{ color: "#ce93d8", marginTop: 4 }}>RSI: {d.rsi}</div>}
    </div>
  );
};

export default function ChartTab({ priceData, bundle }) {
  const t = bundle?.technical;
  const data = useMemo(() => addIndicators(priceData?.data?.slice(-90) || []), [priceData]);

  const fmt = (d) => {
    const dt = new Date(d);
    return dt.toLocaleDateString("en-IN", { month: "short", day: "numeric" });
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {/* Main price chart */}
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
          <span style={{ fontSize: 12, color: "#94a3b8", fontWeight: 600 }}>Price — 90 days</span>
          <div style={{ display: "flex", gap: 14, fontSize: 10 }}>
            {[["EMA20","#ffeb3b"],["EMA50","#ff9800"],["EMA200","#f44336"]].map(([l,c]) => (
              <InfoTip key={l} term={l}>
                <span style={{ display: "flex", alignItems: "center", gap: 4, color: "#64748b" }}>
                  <span style={{ width: 14, height: 2, background: c, display: "inline-block" }} />{l}
                </span>
              </InfoTip>
            ))}
          </div>
        </div>
        <ResponsiveContainer width="100%" height={260}>
          <ComposedChart data={data} margin={{ left: -10, right: 70, top: 5, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
            <XAxis dataKey="date" tickFormatter={fmt} tick={{ fontSize: 9, fill: "#64748b" }} tickLine={false} interval={14} />
            <YAxis tick={{ fontSize: 9, fill: "#64748b", fontFamily: "monospace" }} tickLine={false}
                   domain={["auto","auto"]} tickFormatter={v => `₹${(v/1000).toFixed(1)}k`} />
            <Tooltip content={<FmtTooltip />} />
            {t && <>
              <ReferenceLine y={t.r1} stroke="#00d97e44" strokeDasharray="4 4"
                label={{ value: `R1 ₹${t.r1?.toLocaleString("en-IN")}`, fill: "#00d97e99", fontSize: 9, position: "right" }} />
              <ReferenceLine y={t.s1} stroke="#ff456044" strokeDasharray="4 4"
                label={{ value: `S1 ₹${t.s1?.toLocaleString("en-IN")}`, fill: "#ff456099", fontSize: 9, position: "right" }} />
              <ReferenceLine y={t.high_52w} stroke="#f5c84244" strokeDasharray="5 3"
                label={{ value: `52W ₹${t.high_52w?.toLocaleString("en-IN")}`, fill: "#f5c84299", fontSize: 9, position: "right" }} />
              <ReferenceLine y={t.ema_200} stroke="#f4433633" strokeDasharray="2 4"
                label={{ value: `EMA200`, fill: "#f4433699", fontSize: 9, position: "right" }} />
            </>}
            <Area type="monotone" dataKey="close" fill="#1d4ed820" stroke="#3b82f6" strokeWidth={1.5} dot={false} />
            <Line type="monotone" dataKey="ema20"  stroke="#ffeb3b" strokeWidth={1} dot={false} />
            <Line type="monotone" dataKey="ema50"  stroke="#ff9800" strokeWidth={1} dot={false} />
            <Line type="monotone" dataKey="ema200" stroke="#f44336" strokeWidth={1.5} dot={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      {/* RSI */}
      <div className="card">
        <InfoTip term="RSI">
          <span style={{ fontSize: 11, color: "#94a3b8", marginBottom: 8, display: "block" }}>RSI-14</span>
        </InfoTip>
        <ResponsiveContainer width="100%" height={90}>
          <ComposedChart data={data} margin={{ left: -10, right: 70, top: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
            <XAxis dataKey="date" hide />
            <YAxis domain={[0, 100]} tick={{ fontSize: 9, fill: "#64748b" }} tickLine={false} />
            <Tooltip formatter={v => [v?.toFixed(1), "RSI"]} />
            <ReferenceLine y={70} stroke="#ff456066" strokeDasharray="3 3" label={{ value: "70", fill: "#ff456066", fontSize: 9, position: "right" }} />
            <ReferenceLine y={30} stroke="#00d97e66" strokeDasharray="3 3" label={{ value: "30", fill: "#00d97e66", fontSize: 9, position: "right" }} />
            <Area type="monotone" dataKey="rsi" stroke="#ce93d8" fill="#ce93d820" strokeWidth={1.5} dot={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      {/* MACD */}
      <div className="card">
        <InfoTip term="MACD">
          <span style={{ fontSize: 11, color: "#94a3b8", marginBottom: 8, display: "block" }}>MACD</span>
        </InfoTip>
        <ResponsiveContainer width="100%" height={80}>
          <ComposedChart data={data} margin={{ left: -10, right: 70, top: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
            <XAxis dataKey="date" hide />
            <YAxis tick={{ fontSize: 9, fill: "#64748b" }} tickLine={false} />
            <Tooltip />
            <ReferenceLine y={0} stroke="#334155" />
            <Bar dataKey="macd_hist" radius={[2, 2, 0, 0]}>
              {data.map((d, i) => (
                <Cell key={i} fill={d.macd_hist >= 0 ? "#00d97e88" : "#ff456088"} />
              ))}
            </Bar>
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      {/* Volume */}
      <div className="card">
        <span style={{ fontSize: 11, color: "#94a3b8", display: "block", marginBottom: 8 }}>Volume</span>
        <ResponsiveContainer width="100%" height={70}>
          <ComposedChart data={data} margin={{ left: -10, right: 70, top: 0, bottom: 0 }}>
            <XAxis dataKey="date" hide />
            <YAxis hide />
            <Tooltip formatter={v => [`${(v / 100000).toFixed(1)}L`, "Vol"]} />
            <Bar dataKey="volume" radius={[2, 2, 0, 0]}>
              {data.map((d, i) => (
                <Cell key={i} fill={d.close >= d.open ? "#00d97e55" : "#ff456055"} />
              ))}
            </Bar>
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}