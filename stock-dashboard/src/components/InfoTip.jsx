const GLOSSARY = {
  RSI:      "Relative Strength Index — momentum 0-100. Above 70 = overbought (may fall soon), below 30 = oversold (may bounce)",
  MACD:     "Moving Average Convergence Divergence — trend momentum. Positive histogram = bullish momentum building",
  ADX:      "Average Directional Index — trend STRENGTH (not direction). Above 25 = strong trend, below 20 = ranging sideways",
  EMA20:    "20-day Exponential Moving Average — short-term trend. Price above = short-term bullish",
  EMA50:    "50-day Exponential Moving Average — medium-term trend direction",
  EMA200:   "200-day EMA — the most watched moving average. Price above = structural bull market",
  ATR:      "Average True Range — expected daily price swing in ₹. Used to size stop losses intelligently",
  VIX:      "India VIX — market fear gauge. Below 12 = calm, 12-17 = normal, 17-22 = elevated, 22+ = fear",
  FII:      "Foreign Institutional Investors — their net buy/sell has outsized impact on Indian markets",
  PE:       "Price-to-Earnings — how much you pay per ₹1 of profit. Compare vs stock's own 3Y average, not Nifty PE",
  PB:       "Price-to-Book — stock price vs net asset value. High PB = market paying quality premium",
  ROE:      "Return on Equity — profit per ₹100 of shareholder money. Above 15% is generally good",
  S1:       "Support 1 — first price floor below current price. Buyers typically step in here",
  S2:       "Support 2 — second, stronger price floor. Break below S2 is a bearish signal",
  S3:       "Support 3 — deep support. Break below S3 signals serious trend reversal",
  R1:       "Resistance 1 — first price ceiling above current price. Sellers typically appear here",
  R2:       "Resistance 2 — stronger resistance. Break above R2 is a bullish breakout signal",
  R3:       "Resistance 3 — extended resistance target. Break = major breakout",
  CMP:      "Current Market Price — today's closing price",
  PCR:      "Put-Call Ratio — ratio of put to call options OI. Above 1.2 = bullish, below 0.7 = bearish",
  "52W High":"Highest price in the last 52 weeks. Major psychological resistance level",
  "52W Low": "Lowest price in the last 52 weeks. Major psychological support level",
};

export default function InfoTip({ term, children }) {
  return (
    <span style={{ position: "relative", display: "inline-flex", alignItems: "center", gap: 3, cursor: "help" }}
          className="tip-host">
      {children}
      <span style={{ color: "#475569", fontSize: 10 }}>ⓘ</span>
      <span style={{
        display: "none", position: "absolute", bottom: "calc(100% + 8px)",
        left: "50%", transform: "translateX(-50%)",
        background: "#1e293b", border: "1px solid #334155", borderRadius: 8,
        padding: "8px 12px", fontSize: 11, color: "#cbd5e1", lineHeight: 1.6,
        width: 220, zIndex: 9999, textAlign: "left",
        boxShadow: "0 4px 20px rgba(0,0,0,.7)", pointerEvents: "none",
        whiteSpace: "normal",
      }} className="tip-box">
        <strong style={{ color: "#e2e8f0", display: "block", marginBottom: 3 }}>{term}</strong>
        {GLOSSARY[term] || term}
      </span>
      <style>{`.tip-host:hover .tip-box { display: block !important; }`}</style>
    </span>
  );
}