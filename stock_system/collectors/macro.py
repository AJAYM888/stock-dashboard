import yfinance as yf
import pandas as pd
from datetime import date
from database import get_session, MacroData, upsert
from config import MACRO_SYMBOLS, HISTORICAL_YEARS


def collect_macro(years: int = HISTORICAL_YEARS):
    print("[Macro] Fetching macro indicators...")
    period = f"{years}y"
    session = get_session()
    total_saved = 0
    try:
        for metric_name, ticker in MACRO_SYMBOLS.items():
            print(f"[Macro]   {metric_name} ({ticker})...")
            df = yf.download(ticker, period=period, interval="1d",
                             progress=False, auto_adjust=True)
            if df.empty:
                print(f"[Macro]   No data for {ticker}")
                continue

            # Flatten MultiIndex columns from yfinance 1.x
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)

            if "Close" not in df.columns:
                print(f"[Macro]   No Close column for {ticker}")
                continue

            series = df["Close"].dropna()
            saved = 0
            for row_date, value in series.items():
                d = row_date.date() if hasattr(row_date, "date") else row_date
                upsert(session, MacroData,
                       {"date": d, "metric": metric_name},
                       {"value": round(float(value), 4)})
                saved += 1
            total_saved += saved
            print(f"[Macro]   {metric_name} — {saved} rows saved")

        session.commit()
        print(f"[Macro] Total: {total_saved} macro data points saved")
    except Exception as e:
        session.rollback()
        print(f"[Macro] DB error: {e}")
        raise
    finally:
        session.close()


def collect_macro_recent():
    collect_macro(years=1)


def get_macro_summary(session, as_of: date = None) -> dict:
    from config import MACRO_SYMBOLS
    as_of = as_of or date.today()
    result = {}
    for metric in MACRO_SYMBOLS.keys():
        row = (
            session.query(MacroData)
            .filter(MacroData.metric == metric, MacroData.date <= as_of)
            .order_by(MacroData.date.desc())
            .first()
        )
        if row:
            result[metric] = row.value
    return result