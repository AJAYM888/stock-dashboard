# verify.py — run this to spot-check all data layers
import yfinance as yf
from database import get_session, PriceData, MacroData, QuarterlyResult
from signals.technical import compute_technical
from datetime import date, timedelta

def verify_price(symbol: str):
    print(f"\n{'='*50}")
    print(f"PRICE VERIFICATION — {symbol}")
    print(f"{'='*50}")

    # From our database
    session = get_session()
    try:
        latest = (session.query(PriceData)
                  .filter_by(symbol=symbol)
                  .order_by(PriceData.date.desc())
                  .first())
        print(f"\nOur DB (latest row):")
        print(f"  Date:   {latest.date}")
        print(f"  Close:  ₹{latest.close:,.2f}")
        print(f"  Volume: {latest.volume:,.0f}")
    finally:
        session.close()

    # Direct from yfinance right now
    ticker = yf.Ticker(f"{symbol}.NS")
    live   = yf.download(f"{symbol}.NS", period="5d", progress=False)

    if isinstance(live.columns, __import__('pandas').MultiIndex):
        live.columns = live.columns.get_level_values(0)

    print(f"\nYahoo Finance (live):")
    print(live[["Open","High","Low","Close","Volume"]].tail(3).to_string())

    print(f"\nInfo from yfinance:")
    info = ticker.info
    print(f"  Current Price: ₹{info.get('currentPrice') or info.get('regularMarketPrice')}")
    print(f"  52W High:      ₹{info.get('fiftyTwoWeekHigh')}")
    print(f"  52W Low:       ₹{info.get('fiftyTwoWeekLow')}")
    print(f"  PE (trailing): {info.get('trailingPE')}")
    print(f"  PB:            {info.get('priceToBook')}")
    print(f"  Market Cap:    ₹{(info.get('marketCap') or 0)/1e7:,.0f} Cr")


def verify_technicals(symbol: str):
    print(f"\n{'='*50}")
    print(f"TECHNICAL VERIFICATION — {symbol}")
    print(f"{'='*50}")
    print("Compare these with TradingView (1D chart):")

    t = compute_technical(symbol)
    if not t:
        print("No data")
        return

    print(f"\n  RSI-14:  {t.rsi_14:.2f}  ← check TradingView RSI(14)")
    print(f"  EMA 20:  ₹{t.ema_20:,.2f}  ← check TradingView EMA(20)")
    print(f"  EMA 50:  ₹{t.ema_50:,.2f}  ← check TradingView EMA(50)")
    print(f"  EMA 200: ₹{t.ema_200:,.2f}  ← check TradingView EMA(200)")
    print(f"  MACD:    {t.macd_histogram:+.4f} ({'bullish' if t.macd_histogram > 0 else 'bearish'})")
    print(f"  ADX:     {t.adx:.2f}")
    print(f"  BB Upper:₹{t.bb_upper:,.2f}")
    print(f"  BB Lower:₹{t.bb_lower:,.2f}")
    print(f"\n  Pivots (based on yesterday's candle):")
    print(f"  R1: ₹{t.r1:,.2f}  R2: ₹{t.r2:,.2f}  R3: ₹{t.r3:,.2f}")
    print(f"  S1: ₹{t.s1:,.2f}  S2: ₹{t.s2:,.2f}  S3: ₹{t.s3:,.2f}")
    print(f"\n  52W High: ₹{t.high_52w:,.2f}  ({t.pct_from_52w_high:+.1f}% from CMP)")
    print(f"  52W Low:  ₹{t.low_52w:,.2f}  ({t.pct_from_52w_low:+.1f}% from CMP)")


def verify_macro():
    print(f"\n{'='*50}")
    print(f"MACRO VERIFICATION")
    print(f"{'='*50}")
    print("Compare these with live sources:\n")

    checks = [
        ("india_vix",  "^INDIAVIX", "NSE website → Market Data → India VIX"),
        ("nifty50",    "^NSEI",     "NSE website → Nifty 50 index"),
        ("crude_oil",  "CL=F",      "investing.com → Crude Oil WTI"),
        ("gold",       "GC=F",      "investing.com → Gold Futures"),
    ]

    session = get_session()
    try:
        for metric, ticker, source in checks:
            row = (session.query(MacroData)
                   .filter_by(metric=metric)
                   .order_by(MacroData.date.desc())
                   .first())

            live_df = yf.download(ticker, period="2d", progress=False)
            if isinstance(live_df.columns, __import__('pandas').MultiIndex):
                live_df.columns = live_df.columns.get_level_values(0)

            live_val = float(live_df["Close"].iloc[-1]) if not live_df.empty else None
            db_val   = row.value if row else None

            match = "✅" if (live_val and db_val and abs(live_val - db_val) / live_val < 0.02) else "⚠️ CHECK"
            print(f"  {metric:<15} DB: {db_val:.2f}  Live: {live_val:.2f}  {match}")
            print(f"  {'':15} Verify at: {source}")
            print()
    finally:
        session.close()


def verify_historical_moves(symbol: str):
    print(f"\n{'='*50}")
    print(f"HISTORICAL MOVES VERIFICATION — {symbol}")
    print(f"{'='*50}")

    from signals.historical import compute_historical
    h = compute_historical(symbol)
    if not h:
        print("No data")
        return

    print(f"\n  Total moves detected: {len(h.moves)}")
    print(f"  Rallies: {h.rally_count}  Corrections: {h.correction_count}")
    print(f"\n  5 largest rallies:")
    top_rallies = sorted([m for m in h.moves if m.direction=="rally"],
                          key=lambda x: x.magnitude, reverse=True)[:5]
    for m in top_rallies:
        print(f"    {m.start_date} → {m.end_date}:  +{m.magnitude:.1f}%  ({m.duration}d)  cause: {m.cause}")

    print(f"\n  5 largest corrections:")
    top_corr = sorted([m for m in h.moves if m.direction=="correction"],
                       key=lambda x: x.magnitude)[:5]
    for m in top_corr:
        print(f"    {m.start_date} → {m.end_date}:  {m.magnitude:.1f}%  ({m.duration}d)  cause: {m.cause}")

    print(f"\n  Cross-check: go to TradingView → MCX 1D chart")
    print(f"  Verify the dates of big moves match what you see on the chart")


if __name__ == "__main__":
    for sym in ["MCX", "KAYNES"]:
        verify_price(sym)
        verify_technicals(sym)
    verify_macro()
    verify_historical_moves("MCX")
    print(f"\n{'='*50}")
    print("VERIFICATION COMPLETE")
    print("Any ⚠️ items need manual cross-check")
    print(f"{'='*50}")