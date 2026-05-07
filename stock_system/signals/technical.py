# signals/technical.py
# Computes all technical indicators from raw price data.
# Pure pandas/numpy — no pandas-ta needed.

import pandas as pd
import numpy as np
from dataclasses import dataclass
from database import get_session, PriceData


@dataclass
class TechnicalSignals:
    # Price
    close:        float
    high:         float
    low:          float
    volume:       float
    delivery_pct: float | None

    # Momentum
    rsi_14:           float
    macd_line:        float
    macd_signal_line: float
    macd_histogram:   float
    stoch_k:          float
    stoch_d:          float

    # Trend
    ema_20:  float
    ema_50:  float
    ema_200: float
    adx:     float

    # Volatility
    bb_upper:    float
    bb_middle:   float
    bb_lower:    float
    bb_position: float   # 0=at lower, 1=at upper
    atr_14:      float

    # Pivot levels (yesterday's candle → today's levels)
    pivot: float
    r1: float; r2: float; r3: float
    s1: float; s2: float; s3: float

    # 52-week
    high_52w: float
    low_52w:  float
    pct_from_52w_high: float
    pct_from_52w_low:  float

    # Scores (-100 to +100)
    momentum_score: float
    trend_score:    float
    volatility_score: float
    overall_score:  float

    # Human-readable signals
    rsi_signal:   str   # "oversold" / "neutral" / "overbought"
    trend_signal: str   # "strong_uptrend" / "uptrend" / "sideways" / "downtrend"
    macd_signal:  str   # "bullish" / "bearish" / "crossover_up" / "crossover_down"


def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain  = delta.clip(lower=0).ewm(com=period - 1, adjust=False).mean()
    loss  = (-delta.clip(upper=0)).ewm(com=period - 1, adjust=False).mean()
    rs    = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def _macd(close: pd.Series):
    ema12   = close.ewm(span=12, adjust=False).mean()
    ema26   = close.ewm(span=26, adjust=False).mean()
    line    = ema12 - ema26
    signal  = line.ewm(span=9, adjust=False).mean()
    hist    = line - signal
    return line, signal, hist


def _bollinger(close: pd.Series, period: int = 20, std: int = 2):
    mid   = close.rolling(period).mean()
    sigma = close.rolling(period).std()
    upper = mid + std * sigma
    lower = mid - std * sigma
    return upper, mid, lower


def _atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    tr = pd.concat([
        high - low,
        (high - close.shift()).abs(),
        (low  - close.shift()).abs()
    ], axis=1).max(axis=1)
    return tr.ewm(com=period - 1, adjust=False).mean()


def _adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    up   = high.diff()
    down = -low.diff()
    plus_dm  = up.where((up > down) & (up > 0), 0.0)
    minus_dm = down.where((down > up) & (down > 0), 0.0)
    tr_smooth     = _atr(high, low, close, period)
    plus_di  = 100 * plus_dm.ewm(com=period - 1, adjust=False).mean()  / tr_smooth
    minus_di = 100 * minus_dm.ewm(com=period - 1, adjust=False).mean() / tr_smooth
    dx  = (100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan))
    return dx.ewm(com=period - 1, adjust=False).mean()


def _stochastic(high, low, close, k_period=14, d_period=3):
    low_k  = low.rolling(k_period).min()
    high_k = high.rolling(k_period).max()
    k = 100 * (close - low_k) / (high_k - low_k).replace(0, np.nan)
    d = k.rolling(d_period).mean()
    return k, d


def _pivot_points(high: float, low: float, close: float):
    pivot = (high + low + close) / 3
    r1 = 2 * pivot - low
    s1 = 2 * pivot - high
    r2 = pivot + (high - low)
    s2 = pivot - (high - low)
    r3 = high  + 2 * (pivot - low)
    s3 = low   - 2 * (high - pivot)
    return pivot, r1, r2, r3, s1, s2, s3


def _score_momentum(rsi, macd_hist, stoch_k) -> float:
    score = 0.0
    # RSI contribution (max ±40)
    if rsi < 25:     score += 40
    elif rsi < 35:   score += 25
    elif rsi < 45:   score += 10
    elif rsi < 55:   score += 0
    elif rsi < 65:   score -= 10
    elif rsi < 75:   score -= 25
    else:            score -= 40

    # MACD histogram direction (max ±30)
    if macd_hist > 0:   score += 20
    else:               score -= 20

    # Stochastic (max ±30)
    if stoch_k < 20:    score += 30
    elif stoch_k < 40:  score += 10
    elif stoch_k > 80:  score -= 30
    elif stoch_k > 60:  score -= 10

    return max(-100, min(100, score))


def _score_trend(close, ema20, ema50, ema200, adx) -> float:
    score = 0.0
    # Price vs EMAs (max ±45)
    if close > ema200: score += 20
    else:              score -= 20
    if close > ema50:  score += 15
    else:              score -= 15
    if close > ema20:  score += 10
    else:              score -= 10
    # EMA alignment (max ±30)
    if ema20 > ema50 > ema200: score += 25   # perfect uptrend alignment
    elif ema20 < ema50 < ema200: score -= 25  # perfect downtrend alignment
    # ADX strength (only adds magnitude, not direction)
    if adx > 40:    score = score * 1.2
    elif adx < 20:  score = score * 0.7
    return max(-100, min(100, score))


def _score_volatility(bb_pos, atr_pct) -> float:
    # Near lower band = oversold territory = bullish signal
    # Near upper band = overbought = bearish signal
    score = (0.5 - bb_pos) * 100   # 0=lower(+50), 0.5=mid(0), 1=upper(-50)
    return max(-100, min(100, score))


def compute_technical(symbol: str) -> TechnicalSignals | None:
    session = get_session()
    try:
        rows = (
            session.query(PriceData)
            .filter_by(symbol=symbol)
            .order_by(PriceData.date)
            .all()
        )
        if len(rows) < 30:
            print(f"[Technical] Not enough data for {symbol}")
            return None

        df = pd.DataFrame([{
            "date":         r.date,
            "open":         r.open,
            "high":         r.high,
            "low":          r.low,
            "close":        r.close,
            "volume":       r.volume,
            "delivery_pct": r.delivery_pct,
        } for r in rows]).set_index("date")

        close  = df["close"]
        high   = df["high"]
        low    = df["low"]
        volume = df["volume"]

        # ── Compute indicators ─────────────────
        rsi          = _rsi(close)
        macd_l, macd_s, macd_h = _macd(close)
        bb_u, bb_m, bb_l = _bollinger(close)
        atr          = _atr(high, low, close)
        adx_series   = _adx(high, low, close)
        stoch_k, stoch_d = _stochastic(high, low, close)
        ema20  = close.ewm(span=20,  adjust=False).mean()
        ema50  = close.ewm(span=50,  adjust=False).mean()
        ema200 = close.ewm(span=200, adjust=False).mean()

        # ── Latest values ──────────────────────
        last  = df.iloc[-1]
        prev  = df.iloc[-2]   # yesterday for pivots

        rsi_v   = float(rsi.iloc[-1])
        macdl_v = float(macd_l.iloc[-1])
        macds_v = float(macd_s.iloc[-1])
        macdh_v = float(macd_h.iloc[-1])
        stk_v   = float(stoch_k.iloc[-1])
        std_v   = float(stoch_d.iloc[-1])
        bbu_v   = float(bb_u.iloc[-1])
        bbm_v   = float(bb_m.iloc[-1])
        bbl_v   = float(bb_l.iloc[-1])
        atr_v   = float(atr.iloc[-1])
        adx_v   = float(adx_series.iloc[-1])
        e20_v   = float(ema20.iloc[-1])
        e50_v   = float(ema50.iloc[-1])
        e200_v  = float(ema200.iloc[-1])
        cl_v    = float(last["close"])

        # BB position (0 = at lower, 1 = at upper)
        bb_range = bbu_v - bbl_v
        bb_pos   = ((cl_v - bbl_v) / bb_range) if bb_range > 0 else 0.5

        # Pivot points from yesterday's candle
        pivot, r1, r2, r3, s1, s2, s3 = _pivot_points(
            float(prev["high"]), float(prev["low"]), float(prev["close"])
        )

        # 52-week stats
        year_data    = df.tail(252)
        high_52w     = float(year_data["high"].max())
        low_52w      = float(year_data["low"].min())
        pct_52w_high = (cl_v - high_52w) / high_52w * 100
        pct_52w_low  = (cl_v - low_52w)  / low_52w  * 100

        # ── Scores ────────────────────────────
        mom_score  = _score_momentum(rsi_v, macdh_v, stk_v)
        trnd_score = _score_trend(cl_v, e20_v, e50_v, e200_v, adx_v)
        vol_score  = _score_volatility(bb_pos, atr_v / cl_v * 100)
        overall    = round(mom_score * 0.4 + trnd_score * 0.4 + vol_score * 0.2, 1)

        # ── Human-readable signals ─────────────
        rsi_sig = ("oversold" if rsi_v < 35 else
                   "overbought" if rsi_v > 65 else "neutral")

        trend_sig = ("strong_uptrend"  if cl_v > e20_v > e50_v > e200_v else
                     "uptrend"         if cl_v > e50_v and cl_v > e200_v else
                     "strong_downtrend"if cl_v < e20_v < e50_v < e200_v else
                     "downtrend"       if cl_v < e50_v and cl_v < e200_v else
                     "sideways")

        prev_macdh = float(macd_h.iloc[-2])
        macd_sig = ("crossover_up"   if macdh_v > 0 and prev_macdh <= 0 else
                    "crossover_down" if macdh_v < 0 and prev_macdh >= 0 else
                    "bullish"        if macdh_v > 0 else "bearish")

        return TechnicalSignals(
            close=cl_v, high=float(last["high"]), low=float(last["low"]),
            volume=float(last["volume"]),
            delivery_pct=last["delivery_pct"] if last["delivery_pct"] else None,
            rsi_14=round(rsi_v, 2),
            macd_line=round(macdl_v, 4), macd_signal_line=round(macds_v, 4),
            macd_histogram=round(macdh_v, 4),
            stoch_k=round(stk_v, 2), stoch_d=round(std_v, 2),
            ema_20=round(e20_v, 2), ema_50=round(e50_v, 2), ema_200=round(e200_v, 2),
            adx=round(adx_v, 2),
            bb_upper=round(bbu_v, 2), bb_middle=round(bbm_v, 2), bb_lower=round(bbl_v, 2),
            bb_position=round(bb_pos, 3), atr_14=round(atr_v, 2),
            pivot=round(pivot, 2),
            r1=round(r1,2), r2=round(r2,2), r3=round(r3,2),
            s1=round(s1,2), s2=round(s2,2), s3=round(s3,2),
            high_52w=round(high_52w, 2), low_52w=round(low_52w, 2),
            pct_from_52w_high=round(pct_52w_high, 2),
            pct_from_52w_low=round(pct_52w_low, 2),
            momentum_score=round(mom_score, 1),
            trend_score=round(trnd_score, 1),
            volatility_score=round(vol_score, 1),
            overall_score=overall,
            rsi_signal=rsi_sig, trend_signal=trend_sig, macd_signal=macd_sig,
        )
    finally:
        session.close()