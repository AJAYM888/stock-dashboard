import yfinance as yf
import pandas as pd
import requests
import io
from datetime import date, timedelta
from database import get_session, PriceData, upsert
from config import HISTORICAL_YEARS


def fetch_ohlcv(symbol: str, years: int = HISTORICAL_YEARS) -> pd.DataFrame:
    ticker = f"{symbol}.NS"
    df = yf.download(ticker, period=f"{years}y", interval="1d", progress=False, auto_adjust=True)

    if df.empty:
        print(f"[Price] No yfinance data for {symbol}")
        return pd.DataFrame()

    # yfinance 1.x returns MultiIndex columns like ('Close', 'MCX.NS') — flatten
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df.rename(columns={"Open": "open", "High": "high", "Low": "low",
                             "Close": "close", "Volume": "volume"})
    df.index = pd.to_datetime(df.index).date
    df = df[["open", "high", "low", "close", "volume"]].dropna()
    return df


def fetch_bhavcopy(target_date: date) -> pd.DataFrame | None:
    date_str = target_date.strftime("%d%m%Y")
    url = f"https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{date_str}.csv"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        resp = requests.get(url, headers=headers, timeout=20)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        df = pd.read_csv(io.StringIO(resp.text))
        df.columns = df.columns.str.strip().str.upper()
        keep = {"SYMBOL": "symbol", "DELIV_QTY": "delivery_qty", "DELIV_PER": "delivery_pct"}
        available = {k: v for k, v in keep.items() if k in df.columns}
        df = df.rename(columns=available)[list(available.values())]
        df["symbol"] = df["symbol"].str.strip()
        return df
    except Exception as e:
        print(f"[Bhavcopy] Error for {target_date}: {e}")
        return None


def collect_price(symbol: str, years: int = HISTORICAL_YEARS):
    print(f"[Price] Collecting {symbol}...")
    ohlcv = fetch_ohlcv(symbol, years)
    if ohlcv.empty:
        return

    delivery_map: dict[date, dict] = {}
    today = date.today()
    for days_back in range(0, 30):
        d = today - timedelta(days=days_back)
        if d.weekday() >= 5:
            continue
        bhavcopy = fetch_bhavcopy(d)
        if bhavcopy is None:
            continue
        row = bhavcopy[bhavcopy["symbol"] == symbol]
        if not row.empty:
            delivery_map[d] = {
                "delivery_qty": row["delivery_qty"].values[0],
                "delivery_pct": row["delivery_pct"].values[0],
            }

    session = get_session()
    saved = 0
    try:
        for row_date, row in ohlcv.iterrows():
            data = {
                "open":         round(float(row["open"]), 2),
                "high":         round(float(row["high"]), 2),
                "low":          round(float(row["low"]), 2),
                "close":        round(float(row["close"]), 2),
                "volume":       int(row["volume"]),
                "delivery_qty": delivery_map.get(row_date, {}).get("delivery_qty"),
                "delivery_pct": delivery_map.get(row_date, {}).get("delivery_pct"),
            }
            upsert(session, PriceData, {"symbol": symbol, "date": row_date}, data)
            saved += 1
        session.commit()
        print(f"[Price] {symbol} — {saved} rows saved, {len(delivery_map)} days with delivery %")
    except Exception as e:
        session.rollback()
        print(f"[Price] DB error for {symbol}: {e}")
        raise
    finally:
        session.close()