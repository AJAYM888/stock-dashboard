# collectors/fundamentals.py
# Uses yfinance Ticker — no NSE session needed, works reliably

import yfinance as yf
import pandas as pd
from datetime import date, datetime
from database import get_session, QuarterlyResult, FundamentalSnapshot, upsert


def _safe(val) -> float | None:
    try:
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return None
        return float(val)
    except (TypeError, ValueError):
        return None


def _quarter_label(dt: datetime) -> str:
    m, y = dt.month, dt.year
    if m in (4, 5, 6):   q, fy = 1, y + 1
    elif m in (7, 8, 9): q, fy = 2, y + 1
    elif m in (10,11,12):q, fy = 3, y + 1
    else:                 q, fy = 4, y
    return f"Q{q}FY{str(fy)[2:]}"


def collect_quarterly_results(symbol: str):
    print(f"[Fundamentals] Fetching quarterly results for {symbol} via yfinance...")
    ticker = yf.Ticker(f"{symbol}.NS")

    try:
        # quarterly_income_stmt gives Revenue, EBITDA, Net Income, EPS
        df = ticker.quarterly_income_stmt
        if df is None or df.empty:
            print(f"[Fundamentals] No quarterly data for {symbol}")
            return

        # yfinance returns columns as Timestamps (quarter end dates)
        # Rows are financial line items
        session = get_session()
        saved = 0

        try:
            for col in df.columns:
                # col is a Timestamp like 2025-12-31
                dt = pd.to_datetime(col)
                period = _quarter_label(dt)

                revenue = _safe(df.loc["Total Revenue", col]         if "Total Revenue"         in df.index else None)
                ebitda  = _safe(df.loc["EBITDA", col]                if "EBITDA"                in df.index else None)
                pat     = _safe(df.loc["Net Income", col]            if "Net Income"            in df.index else
                               df.loc["Net Income Common Stockholders", col] if "Net Income Common Stockholders" in df.index else None)
                eps     = _safe(df.loc["Diluted EPS", col]           if "Diluted EPS"           in df.index else
                               df.loc["Basic EPS", col]              if "Basic EPS"             in df.index else None)

                # Convert from absolute to crores (yfinance returns in native currency units)
                if revenue: revenue = round(revenue / 1e7, 2)  # to crores
                if ebitda:  ebitda  = round(ebitda  / 1e7, 2)
                if pat:     pat     = round(pat     / 1e7, 2)

                upsert(session, QuarterlyResult,
                       {"symbol": symbol, "period": period},
                       {
                           "revenue":     revenue,
                           "ebitda":      ebitda,
                           "pat":         pat,
                           "eps":         eps,
                           "result_date": dt.date(),
                       })
                saved += 1

            session.commit()
            print(f"[Fundamentals] {symbol} — {saved} quarters saved")

        except Exception as e:
            session.rollback()
            print(f"[Fundamentals] DB error for {symbol}: {e}")
        finally:
            session.close()

        _compute_yoy_growth(symbol)

    except Exception as e:
        print(f"[Fundamentals] Error fetching {symbol}: {e}")


def collect_fundamental_snapshot(symbol: str):
    """
    Fetches current PE, PB, ROE, market cap etc. from yfinance .info
    Stores as today's snapshot.
    """
    print(f"[Fundamentals] Fetching ratios snapshot for {symbol}...")
    ticker = yf.Ticker(f"{symbol}.NS")

    try:
        info = ticker.info
        if not info:
            print(f"[Fundamentals] No info for {symbol}")
            return

        market_cap = _safe(info.get("marketCap"))
        if market_cap:
            market_cap = round(market_cap / 1e7, 2)  # to crores

        snapshot = {
            "pe":            _safe(info.get("trailingPE") or info.get("forwardPE")),
            "pb":            _safe(info.get("priceToBook")),
            "roe":           _safe(info.get("returnOnEquity")),
            "roce":          None,  # not in yfinance, computed later
            "ev_ebitda":     _safe(info.get("enterpriseToEbitda")),
            "debt_equity":   _safe(info.get("debtToEquity")),
            "div_yield":     _safe(info.get("dividendYield")),
            "market_cap":    market_cap,
            "promoter_hold": None,  # from NSE shareholding (skipping for now)
            "fii_hold":      None,
            "dii_hold":      None,
        }

        session = get_session()
        try:
            upsert(session, FundamentalSnapshot,
                   {"symbol": symbol, "date": date.today()},
                   snapshot)
            session.commit()
            print(f"[Fundamentals] {symbol} snapshot — PE: {snapshot['pe']}, "
                  f"PB: {snapshot['pb']}, ROE: {snapshot['roe']}")
        except Exception as e:
            session.rollback()
            print(f"[Fundamentals] Snapshot DB error: {e}")
        finally:
            session.close()

    except Exception as e:
        print(f"[Fundamentals] Snapshot error for {symbol}: {e}")


def _compute_yoy_growth(symbol: str):
    session = get_session()
    try:
        results = (
            session.query(QuarterlyResult)
            .filter_by(symbol=symbol)
            .order_by(QuarterlyResult.period)
            .all()
        )
        lookup = {r.period: r for r in results}
        for r in results:
            try:
                quarter  = r.period[:2]
                fy_year  = int(r.period[3:]) - 1
                prior    = lookup.get(f"{quarter}FY{fy_year:02d}")
                if prior:
                    if r.revenue and prior.revenue and prior.revenue != 0:
                        r.revenue_yoy = round((r.revenue - prior.revenue) / abs(prior.revenue) * 100, 2)
                    if r.pat and prior.pat and prior.pat != 0:
                        r.pat_yoy = round((r.pat - prior.pat) / abs(prior.pat) * 100, 2)
                    if r.ebitda and r.revenue and r.revenue != 0:
                        r.ebitda_margin = round(r.ebitda / r.revenue * 100, 2)
            except (ValueError, AttributeError):
                continue
        session.commit()
    except Exception as e:
        session.rollback()
        print(f"[Fundamentals] YoY error: {e}")
    finally:
        session.close()


def collect_fundamentals(symbol: str):
    collect_quarterly_results(symbol)
    collect_fundamental_snapshot(symbol)