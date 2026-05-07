# signals/macro.py
import pandas as pd
from dataclasses import dataclass
from datetime import date, timedelta
from database import get_session, MacroData, FIIDIIFlow


@dataclass
class MacroSignals:
    india_vix:     float | None
    vix_regime:    str              # "calm" / "normal" / "elevated" / "fear"
    nifty_trend:   str              # "uptrend" / "downtrend" / "sideways"
    nifty_1m_ret:  float | None     # 1-month return %
    crude_1m_ret:  float | None
    gold_1m_ret:   float | None
    dxy_value:     float | None
    fii_net_7d:    float | None     # net FII last 7 days (crores)
    fii_net_30d:   float | None
    fii_trend:     str              # "buying" / "selling" / "neutral"
    market_regime: str              # "risk_on" / "risk_off" / "neutral"
    overall_score: float


def _get_series(session, metric: str, days: int) -> list[float]:
    cutoff = date.today() - timedelta(days=days)
    rows = (
        session.query(MacroData)
        .filter(MacroData.metric == metric, MacroData.date >= cutoff)
        .order_by(MacroData.date)
        .all()
    )
    return [r.value for r in rows]


def _trend(values: list[float]) -> str:
    if len(values) < 5:
        return "sideways"
    # Simple linear regression slope
    n = len(values)
    x = list(range(n))
    mean_x = sum(x) / n
    mean_y = sum(values) / n
    num = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, values))
    den = sum((xi - mean_x) ** 2 for xi in x)
    slope = num / den if den != 0 else 0
    pct_slope = slope / mean_y * 100 if mean_y != 0 else 0
    if pct_slope > 0.15:   return "uptrend"
    elif pct_slope < -0.15: return "downtrend"
    return "sideways"


def compute_macro() -> MacroSignals:
    session = get_session()
    try:
        def latest(metric):
            row = (session.query(MacroData)
                   .filter_by(metric=metric)
                   .order_by(MacroData.date.desc())
                   .first())
            return row.value if row else None

        def ret_1m(metric):
            vals = _get_series(session, metric, 35)
            if len(vals) < 5:
                return None
            return round((vals[-1] - vals[0]) / vals[0] * 100, 2)

        vix     = latest("india_vix")
        dxy     = latest("dxy")
        crude_r = ret_1m("crude_oil")
        gold_r  = ret_1m("gold")
        nifty_r = ret_1m("nifty50")

        nifty_vals  = _get_series(session, "nifty50", 60)
        nifty_trend = _trend(nifty_vals)

        # ── FII flows ─────────────────────────
        cutoff_7  = date.today() - timedelta(days=7)
        cutoff_30 = date.today() - timedelta(days=30)

        fii_7 = (session.query(FIIDIIFlow)
                 .filter(FIIDIIFlow.category == "FII",
                         FIIDIIFlow.date >= cutoff_7)
                 .all())
        fii_30 = (session.query(FIIDIIFlow)
                  .filter(FIIDIIFlow.category == "FII",
                          FIIDIIFlow.date >= cutoff_30)
                  .all())

        fii_net_7d  = round(sum(f.net_value for f in fii_7  if f.net_value), 2) if fii_7  else None
        fii_net_30d = round(sum(f.net_value for f in fii_30 if f.net_value), 2) if fii_30 else None

        fii_trend = ("buying"  if (fii_net_7d or 0) > 500  else
                     "selling" if (fii_net_7d or 0) < -500 else "neutral")

        # ── VIX regime ────────────────────────
        vix_regime = ("calm"     if (vix or 15) < 12 else
                      "normal"   if (vix or 15) < 17 else
                      "elevated" if (vix or 15) < 22 else "fear")

        # ── Market regime ─────────────────────
        # Risk-on: low VIX + FII buying + Nifty uptrend
        # Risk-off: high VIX + FII selling + Nifty downtrend
        regime_score = 0
        if vix_regime in ("calm", "normal"):    regime_score += 1
        elif vix_regime in ("elevated", "fear"):regime_score -= 1
        if fii_trend == "buying":  regime_score += 1
        elif fii_trend == "selling": regime_score -= 1
        if nifty_trend == "uptrend":   regime_score += 1
        elif nifty_trend == "downtrend": regime_score -= 1

        market_regime = ("risk_on"  if regime_score >= 2 else
                         "risk_off" if regime_score <= -2 else "neutral")

        # ── Score ─────────────────────────────
        score = 0.0
        if vix_regime == "calm":       score += 25
        elif vix_regime == "normal":   score += 10
        elif vix_regime == "elevated": score -= 20
        elif vix_regime == "fear":     score -= 45

        if fii_trend == "buying":   score += 30
        elif fii_trend == "selling":score -= 30

        if nifty_trend == "uptrend":   score += 20
        elif nifty_trend == "downtrend": score -= 20

        score = max(-100, min(100, score))

        return MacroSignals(
            india_vix=vix, vix_regime=vix_regime,
            nifty_trend=nifty_trend, nifty_1m_ret=nifty_r,
            crude_1m_ret=crude_r, gold_1m_ret=gold_r,
            dxy_value=dxy,
            fii_net_7d=fii_net_7d, fii_net_30d=fii_net_30d,
            fii_trend=fii_trend,
            market_regime=market_regime,
            overall_score=round(score, 1),
        )
    finally:
        session.close()