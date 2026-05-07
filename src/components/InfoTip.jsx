import { useState, useRef } from "react";

const GLOSSARY = {
  RSI:       "Relative Strength Index — momentum 0-100. Above 70 = overbought (price may fall soon), below 30 = oversold (price may bounce). MCX is at 67 — approaching overbought.",
  MACD:      "Moving Average Convergence Divergence — trend momentum. Positive histogram = bullish momentum building. Negative = bearish. Watch for crossovers.",
  ADX:       "Average Directional Index — measures trend STRENGTH, not direction. Above 25 = strong trend, 18-25 = moderate, below 18 = ranging/sideways. MCX at 19.4 = moderate.",
  EMA20:     "20-day Exponential Moving Average — short-term trend. Price above EMA20 = short-term bullish. Price below = short-term bearish.",
  EMA50:     "50-day Exponential Moving Average — medium-term trend. More reliable than EMA20 for swing trading decisions.",
  EMA200:    "200-day EMA — the most important moving average. Price above = structural bull market. Price below = structural bear. MCX well above at ₹2,167.",
  ATR:       "Average True Range — expected daily price swing in ₹. MCX ATR of ₹86 means it typically moves ₹86 per day. Use for stop loss sizing.",
  VIX:       "India VIX — market fear gauge. Below 12 = very calm, 12-17 = normal, 17-22 = elevated anxiety, 22+ = fear. At 17.4 = market is nervous.",
  FII:       "Foreign Institutional Investors — large foreign funds buying/selling Indian stocks. Net buying = positive for market. Net selling = risk of decline.",
  PE:        "Price-to-Earnings ratio — how much you pay per ₹1 of profit. Always compare vs the stock's own 3-year average, not the Nifty PE.",
  PB:        "Price-to-Book ratio — stock price vs net asset value. High PB = market paying premium for quality. Low PB = potentially undervalued.",
  ROE:       "Return on Equity — profit earned per ₹100 of shareholder money. Above 15% is generally good. Higher = better quality business.",
  S1:        "Support Level 1 — first price floor below current price. Buyers typically step in here. Break below S1 = bearish signal.",
  S2:        "Support Level 2 — stronger price floor. Break below S2 = significant bearish signal. Often triggers stop losses.",
  S3:        "Support Level 3 — deep support zone. Break below S3 = serious trend reversal warning.",
  R1:        "Resistance Level 1 — first price ceiling above current price. Sellers typically appear here. Break above R1 = bullish signal.",
  R2:        "Resistance Level 2 — stronger resistance. Break above R2 = strong bullish breakout signal.",
  R3:        "Resistance Level 3 — extended resistance target. Break above R3 = major breakout.",
  CMP:       "Current Market Price — today's closing price of the stock.",
  PCR:       "Put-Call Ratio — ratio of put to call options open interest. Above 1.2 = market expects rise (bullish), below 0.7 = market expects fall (bearish).",
  "52W High":"52-Week High — highest price in the last year. Major psychological resistance. MCX at ₹3,041, current price just 2.5% away.",
  "52W Low": "52-Week Low — lowest price in the last year. Major psychological support.",
  "BB Pos":  "Bollinger Band Position — where price sits within the bands. 0% = at lower band (oversold), 100% = at upper band (overbought), 50% = middle.",
};

export default function InfoTip({ term, children }) {
  const [pos, setPos] = useState({ top: 0, left: 0 });
  const hostRef = useRef(null);

  const handleMouseEnter = () => {
    if (hostRef.current) {
      const rect = hostRef.current.getBoundingClientRect();
      setPos({
        top:  Math.max(8, rect.top - 10),
        left: Math.min(window.innerWidth - 260, rect.left),
      });
    }
  };

  return (
    <span ref={hostRef} className="tip-host" onMouseEnter={handleMouseEnter}>
      {children}
      <span style={{ color: "#475569", fontSize: 10 }}>ⓘ</span>
      <span className="tip-box" style={{ top: pos.top, left: pos.left }}>
        <strong style={{ color: "#e2e8f0", display: "block", marginBottom: 4 }}>
          {term}
        </strong>
        {GLOSSARY[term] || `Explanation for ${term} coming soon.`}
      </span>
    </span>
  );
}