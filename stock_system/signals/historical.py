# signals/historical.py
# Detects significant moves over 5Y, tags causes,
# builds pattern library, matches current setup.

import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from datetime import date
from database import get_session, PriceData, MacroData, CorporateEvent


@dataclass
class Move:
    start_date:   date
    end_date:     date
    start_price:  float
    end_price:    float
    magnitude:    float      # % change
    duration:     int        # trading days
    direction:    str        # "rally" or "correction"
    cause:        str        # "event" / "technical" / "macro" / "market_wide" / "unknown"
    cause_detail: str
    rsi_at_start: float | None
    nifty_move:   float | None   # Nifty % move in same period


@dataclass
class PatternMatch:
    period:       str        # "Apr 2022"
    similarity:   float      # 0 to 1
    move:         Move
    what_followed: str       # description of what happened after


@dataclass
class HistoricalProfile:
    symbol: str
    moves:  list[Move]

    # Rally stats
    avg_rally_pct:      float
    avg_rally_days:     int
    max_rally_pct:      float
    rally_count:        int

    # Correction stats
    avg_correction_pct: float
    avg_correction_days:int
    max_correction_pct: float
    correction_count:   int

    # Recovery
    avg_recovery_days:  int

    # Current pattern matches
    current_matches:    list[PatternMatch]


def _load_price_df(session, symbol: str) -> pd.DataFrame:
    rows = (session.query(PriceData)
            .filter_by(symbol=symbol)
            .order_by(PriceData.date)
            .all())
    df = pd.DataFrame([{
        "date": r.date, "close": r.close,
        "high": r.high, "low": r.low, "volume": r.volume
    } for r in rows]).set_index("date")
    return df


def _load_macro_df(session, metric: str) -> pd.Series:
    rows = (session.query(MacroData)
            .filter_by(metric=metric)
            .order_by(MacroData.date)
            .all())
    if not rows:
        return pd.Series(dtype=float)
    s = pd.Series({r.date: r.value for r in rows})
    return s


def _detect_moves(df: pd.DataFrame, threshold_pct: float = 8.0,
                  window: int = 15) -> list[dict]:
    """
    Sliding window move detection.
    For each day, check if price moves >threshold% in next `window` days.
    """
    closes = df["close"].values
    dates  = df.index.tolist()
    n      = len(closes)
    moves  = []
    i      = 0

    while i < n - window:
        start_price = closes[i]
        # Find max gain and max loss in next `window` days
        window_prices = closes[i+1 : i+window+1]
        max_price = window_prices.max()
        min_price = window_prices.min()
        max_gain  = (max_price - start_price) / start_price * 100
        max_loss  = (min_price - start_price) / start_price * 100

        if max_gain >= threshold_pct:
            peak_idx = i + 1 + int(np.argmax(window_prices))
            moves.append({
                "start_idx": i, "end_idx": peak_idx,
                "magnitude": round(max_gain, 2), "direction": "rally"
            })
            i = peak_idx + 1   # skip past this move

        elif max_loss <= -threshold_pct:
            trough_idx = i + 1 + int(np.argmin(window_prices))
            moves.append({
                "start_idx": i, "end_idx": trough_idx,
                "magnitude": round(max_loss, 2), "direction": "correction"
            })
            i = trough_idx + 1
        else:
            i += 1

    return moves


def _tag_cause(start_date, end_date, symbol: str, session,
               nifty_move: float | None) -> tuple[str, str]:
    """Attribute a move to its most likely cause."""

    # 1. Was there a corporate event within ±5 days of start?
    from datetime import timedelta
    window_start = start_date - timedelta(days=5)
    window_end   = start_date + timedelta(days=5)

    event = (session.query(CorporateEvent)
             .filter(CorporateEvent.symbol == symbol,
                     CorporateEvent.event_date >= window_start,
                     CorporateEvent.event_date <= window_end)
             .first())
    if event:
        return "event", event.event_type or "corporate_event"

    # 2. Did Nifty move similarly? (market-wide)
    if nifty_move is not None and abs(nifty_move) > 4:
        return "market_wide", f"Nifty moved {nifty_move:+.1f}% in same period"

    # 3. Default to technical
    return "technical", "technical_breakout_or_breakdown"


def _compute_current_features(df: pd.DataFrame) -> dict:
    """Extract current technical state as a feature vector for pattern matching."""
    from signals.technical import _rsi, _macd
    close = df["close"]

    rsi    = _rsi(close)
    _, _, macdh = _macd(close)
    ema50  = close.ewm(span=50, adjust=False).mean()
    ema200 = close.ewm(span=200, adjust=False).mean()

    cl     = float(close.iloc[-1])
    hi52   = float(df["high"].tail(252).max())

    return {
        "rsi":           float(rsi.iloc[-1]),
        "macd_hist":     float(macdh.iloc[-1]),
        "pct_from_52wh": (cl - hi52) / hi52 * 100,
        "above_ema50":   1.0 if cl > float(ema50.iloc[-1]) else 0.0,
        "above_ema200":  1.0 if cl > float(ema200.iloc[-1]) else 0.0,
    }


def _feature_vector(move: Move, df: pd.DataFrame) -> dict:
    """Feature vector at the START of a historical move."""
    from signals.technical import _rsi, _macd
    close = df["close"]

    # Only use data up to move start
    if move.start_date not in df.index:
        return {}

    idx = df.index.get_loc(move.start_date)
    if idx < 30:
        return {}

    hist_close = close.iloc[:idx+1]
    rsi   = _rsi(hist_close)
    _, _, macdh = _macd(hist_close)
    ema50  = hist_close.ewm(span=50,  adjust=False).mean()
    ema200 = hist_close.ewm(span=200, adjust=False).mean()
    cl     = float(hist_close.iloc[-1])
    hi52   = float(df["high"].iloc[max(0,idx-252):idx+1].max())

    return {
        "rsi":           float(rsi.iloc[-1]),
        "macd_hist":     float(macdh.iloc[-1]),
        "pct_from_52wh": (cl - hi52) / hi52 * 100 if hi52 else 0,
        "above_ema50":   1.0 if cl > float(ema50.iloc[-1]) else 0.0,
        "above_ema200":  1.0 if cl > float(ema200.iloc[-1]) else 0.0,
    }


def _cosine_similarity(a: dict, b: dict) -> float:
    keys = set(a) & set(b)
    if not keys:
        return 0.0
    # Normalise and compute
    va = [a[k] for k in keys]
    vb = [b[k] for k in keys]
    dot  = sum(x*y for x,y in zip(va, vb))
    norm_a = sum(x**2 for x in va) ** 0.5
    norm_b = sum(x**2 for x in vb) ** 0.5
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return round(max(0, dot / (norm_a * norm_b)), 3)


def compute_historical(symbol: str) -> HistoricalProfile | None:
    session = get_session()
    try:
        df      = _load_price_df(session, symbol)
        nifty_s = _load_macro_df(session, "nifty50")

        if df.empty or len(df) < 60:
            print(f"[Historical] Not enough data for {symbol}")
            return None

        raw_moves = _detect_moves(df, threshold_pct=8.0, window=15)
        dates = df.index.tolist()

        move_objects: list[Move] = []

        for m in raw_moves:
            si, ei = m["start_idx"], m["end_idx"]
            sd, ed = dates[si], dates[ei]
            sp, ep = float(df["close"].iloc[si]), float(df["close"].iloc[ei])

            # Nifty move in same period
            nifty_move = None
            if not nifty_s.empty:
                nifty_in_period = nifty_s[
                    (nifty_s.index >= sd) & (nifty_s.index <= ed)
                ]
                if len(nifty_in_period) >= 2:
                    nifty_move = round(
                        (nifty_in_period.iloc[-1] - nifty_in_period.iloc[0])
                        / nifty_in_period.iloc[0] * 100, 2
                    )

            cause, detail = _tag_cause(sd, ed, symbol, session, nifty_move)

            # RSI at start
            rsi_at_start = None
            from signals.technical import _rsi
            idx = df.index.get_loc(sd)
            if idx >= 15:
                rsi_series = _rsi(df["close"].iloc[:idx+1])
                rsi_at_start = round(float(rsi_series.iloc[-1]), 1)

            move_objects.append(Move(
                start_date=sd, end_date=ed,
                start_price=round(sp, 2), end_price=round(ep, 2),
                magnitude=m["magnitude"], duration=ei-si,
                direction=m["direction"],
                cause=cause, cause_detail=detail,
                rsi_at_start=rsi_at_start,
                nifty_move=nifty_move,
            ))

        rallies     = [m for m in move_objects if m.direction == "rally"]
        corrections = [m for m in move_objects if m.direction == "correction"]

        # ── Stats ─────────────────────────────
        def safe_avg(lst, key): 
            vals = [getattr(x, key) for x in lst if getattr(x, key) is not None]
            return round(sum(vals)/len(vals), 2) if vals else 0.0

        avg_rally_pct    = safe_avg(rallies, "magnitude")
        avg_rally_days   = int(safe_avg(rallies, "duration"))
        max_rally_pct    = round(max((m.magnitude for m in rallies), default=0), 2)
        avg_corr_pct     = safe_avg(corrections, "magnitude")
        avg_corr_days    = int(safe_avg(corrections, "duration"))
        max_corr_pct     = round(min((m.magnitude for m in corrections), default=0), 2)

        # Avg recovery: days from correction trough to next rally start
        avg_recovery = 30  # default estimate

        # ── Pattern matching ──────────────────
        current_features = _compute_current_features(df)
        matches: list[PatternMatch] = []

        for move in move_objects:
            hist_features = _feature_vector(move, df)
            if not hist_features:
                continue
            sim = _cosine_similarity(current_features, hist_features)
            if sim > 0.85:
                # What followed this move?
                ei = df.index.get_loc(move.end_date)
                future_window = 20
                if ei + future_window < len(df):
                    future_price = float(df["close"].iloc[ei + future_window])
                    future_move  = (future_price - move.end_price) / move.end_price * 100
                    what_followed = (
                        f"After this {move.direction} of {move.magnitude:+.1f}%, "
                        f"price moved {future_move:+.1f}% over the next 20 trading days"
                    )
                else:
                    what_followed = "Recent — follow-through still unfolding"

                matches.append(PatternMatch(
                    period=move.start_date.strftime("%b %Y"),
                    similarity=sim,
                    move=move,
                    what_followed=what_followed,
                ))

        # Sort by similarity, keep top 3
        matches.sort(key=lambda x: x.similarity, reverse=True)
        matches = matches[:3]

        return HistoricalProfile(
            symbol=symbol,
            moves=move_objects,
            avg_rally_pct=avg_rally_pct,
            avg_rally_days=avg_rally_days,
            max_rally_pct=max_rally_pct,
            rally_count=len(rallies),
            avg_correction_pct=avg_corr_pct,
            avg_correction_days=avg_corr_days,
            max_correction_pct=max_corr_pct,
            correction_count=len(corrections),
            avg_recovery_days=avg_recovery,
            current_matches=matches,
        )
    finally:
        session.close()