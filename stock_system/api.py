# api.py
import sys, os
from fastapi import FastAPI, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from datetime import date, timedelta
from typing import Optional
import math

app = FastAPI(title="Stock Decision System API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000",
                   "https://*.vercel.app", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Health ────────────────────────────────────────────────────────
@app.get("/api/health")
def health():
    return {"status": "ok", "date": str(date.today())}


# ── Watchlist ─────────────────────────────────────────────────────
@app.get("/api/watchlist")
def watchlist():
    from config import WATCHLIST
    return {"symbols": WATCHLIST}


# ── Price data ────────────────────────────────────────────────────
@app.get("/api/price/{symbol}")
def price(symbol: str, days: int = 365):
    from database import get_session, PriceData
    session = get_session()
    try:
        cutoff = date.today() - timedelta(days=days)
        rows = (session.query(PriceData)
                .filter(PriceData.symbol == symbol, PriceData.date >= cutoff)
                .order_by(PriceData.date).all())
        return {"data": [{
            "date":         str(r.date),
            "open":         r.open,
            "high":         r.high,
            "low":          r.low,
            "close":        r.close,
            "volume":       r.volume,
            "delivery_pct": r.delivery_pct,
        } for r in rows]}
    finally:
        session.close()


# ── Macro data ────────────────────────────────────────────────────
@app.get("/api/macro/{metric}")
def macro_metric(metric: str, days: int = 90):
    from database import get_session, MacroData
    session = get_session()
    try:
        cutoff = date.today() - timedelta(days=days)
        rows = (session.query(MacroData)
                .filter(MacroData.metric == metric, MacroData.date >= cutoff)
                .order_by(MacroData.date).all())
        return {"data": [{"date": str(r.date), "value": r.value} for r in rows]}
    finally:
        session.close()


# ── News ──────────────────────────────────────────────────────────
@app.get("/api/news/{symbol}")
def news(symbol: str):
    from database import get_session, NewsItem
    session = get_session()
    try:
        cutoff = date.today() - timedelta(days=14)
        rows = (session.query(NewsItem)
                .filter(NewsItem.symbol == symbol, NewsItem.date >= cutoff)
                .order_by(NewsItem.date.desc()).limit(20).all())
        return {"data": [{
            "date":      str(r.date),
            "headline":  r.headline,
            "source":    r.source,
            "sentiment": r.sentiment,
            "url":       r.url,
        } for r in rows]}
    finally:
        session.close()


# ── Quarterly results ─────────────────────────────────────────────
@app.get("/api/quarterly/{symbol}")
def quarterly(symbol: str):
    from database import get_session, QuarterlyResult
    session = get_session()
    try:
        rows = (session.query(QuarterlyResult)
                .filter_by(symbol=symbol)
                .order_by(QuarterlyResult.period).all())
        return {"data": [{
            "period":        r.period,
            "revenue":       r.revenue,
            "pat":           r.pat,
            "eps":           r.eps,
            "pat_yoy":       r.pat_yoy,
            "ebitda_margin": r.ebitda_margin,
        } for r in rows]}
    finally:
        session.close()


# ── Signal bundle ─────────────────────────────────────────────────
@app.get("/api/bundle/{symbol}")
def bundle(symbol: str, horizon: str = "medium"):
    from signals.bundle import build_bundle
    b = build_bundle(symbol, time_horizon=horizon)
    return _serialize_bundle(b)


# ── Full AI analysis ──────────────────────────────────────────────
@app.post("/api/analyze/{symbol}")
def analyze(symbol: str, horizon: str = "medium"):
    from reasoner import run_reasoner
    state = run_reasoner(symbol, horizon)
    return {
        "bull_case":          state.get("bull_case", ""),
        "bear_case":          state.get("bear_case", ""),
        "decision_brief":     state.get("decision_brief", ""),
        "price_targets":      state.get("price_targets", {}),
        "technical_analysis": state.get("technical_analysis", ""),
        "macro_analysis":     state.get("macro_analysis", ""),
        "historical_analysis":state.get("historical_analysis", ""),
    }


# ── Serializer ────────────────────────────────────────────────────
import math

def _s(v):
    """Safely convert a value to JSON-safe type, handling NaN and numpy types."""
    if v is None:
        return None
    # Handle numpy scalars (np.float64, np.int64 etc)
    if hasattr(v, 'item'):
        v = v.item()
    # Handle NaN and Inf
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return None
        return round(v, 4)
    if isinstance(v, (int, str, bool)):
        return v
    return None


def _serialize_bundle(b) -> dict:
    out = {
        "symbol":          b.symbol,
        "as_of":           str(b.as_of),
        "overall_score":   _s(b.overall_score),
        "recommendation":  b.recommendation,
        "confidence":      b.confidence,
        "context_summary": b.context_summary,
        "weights_used":    b.weights_used,
        "primary_risk":    b.primary_risk,
        "primary_opp":     b.primary_opportunity,
    }

    if b.technical:
        t = b.technical
        out["technical"] = {
            "score":            _s(t.overall_score),
            "close":            _s(t.close),
            "high":             _s(t.high),
            "low":              _s(t.low),
            "volume":           _s(t.volume),
            "delivery_pct":     _s(t.delivery_pct),
            "rsi_14":           _s(t.rsi_14),
            "rsi_signal":       t.rsi_signal,
            "macd_line":        _s(t.macd_line),
            "macd_signal_line": _s(t.macd_signal_line),
            "macd_histogram":   _s(t.macd_histogram),
            "macd_signal":      t.macd_signal,
            "stoch_k":          _s(t.stoch_k),
            "stoch_d":          _s(t.stoch_d),
            "ema_20":           _s(t.ema_20),
            "ema_50":           _s(t.ema_50),
            "ema_200":          _s(t.ema_200),
            "adx":              _s(t.adx),
            "trend_signal":     t.trend_signal,
            "bb_upper":         _s(t.bb_upper),
            "bb_middle":        _s(t.bb_middle),
            "bb_lower":         _s(t.bb_lower),
            "bb_position":      _s(t.bb_position),
            "atr_14":           _s(t.atr_14),
            "pivot":            _s(t.pivot),
            "s1": _s(t.s1), "s2": _s(t.s2), "s3": _s(t.s3),
            "r1": _s(t.r1), "r2": _s(t.r2), "r3": _s(t.r3),
            "high_52w":          _s(t.high_52w),
            "low_52w":           _s(t.low_52w),
            "pct_from_52w_high": _s(t.pct_from_52w_high),
            "pct_from_52w_low":  _s(t.pct_from_52w_low),
            "momentum_score":    _s(t.momentum_score),
            "trend_score":       _s(t.trend_score),
            "volatility_score":  _s(t.volatility_score),
        }

    if b.fundamental:
        f = b.fundamental
        out["fundamental"] = {
            "score":            _s(f.overall_score),
            "pe":               _s(f.pe),
            "pb":               _s(f.pb),
            "roe":              _s(f.roe),
            "ev_ebitda":        _s(f.ev_ebitda),
            "market_cap":       _s(f.market_cap),
            "pe_avg_3y":        _s(f.pe_avg_3y),
            "pe_vs_avg_pct":    _s(f.pe_vs_avg_pct),
            "pat_growth_yoy":   _s(f.pat_growth_yoy),
            "rev_growth_yoy":   _s(f.rev_growth_yoy),
            "ebitda_margin":    _s(f.ebitda_margin),
            "last_quarter":     f.last_quarter,
            "quarters_growth":  f.quarters_of_growth,
            "eps_trend":        f.eps_trend,
            "valuation_signal": f.valuation_signal,
            "growth_signal":    f.growth_signal,
        }

    if b.macro:
        m = b.macro
        out["macro"] = {
            "score":        _s(m.overall_score),
            "india_vix":    _s(m.india_vix),
            "vix_regime":   m.vix_regime,
            "nifty_trend":  m.nifty_trend,
            "nifty_1m_ret": _s(m.nifty_1m_ret),
            "crude_1m_ret": _s(m.crude_1m_ret),
            "gold_1m_ret":  _s(m.gold_1m_ret),
            "dxy_value":    _s(m.dxy_value),
            "fii_net_7d":   _s(m.fii_net_7d),
            "fii_net_30d":  _s(m.fii_net_30d),
            "fii_trend":    m.fii_trend,
            "market_regime":m.market_regime,
        }

    if b.historical:
        h = b.historical
        matches = []
        for match in (h.current_matches or []):
            matches.append({
                "period":       match.period,
                "similarity":   _s(match.similarity),
                "what_followed":match.what_followed,
                "move": {
                    "direction":    match.move.direction,
                    "magnitude":    _s(match.move.magnitude),
                    "duration":     match.move.duration,
                    "cause":        match.move.cause,
                    "cause_detail": match.move.cause_detail,
                    "rsi_at_start": _s(match.move.rsi_at_start),
                    "start_date":   str(match.move.start_date),
                }
            })
        out["historical"] = {
            "rally_count":        h.rally_count,
            "correction_count":   h.correction_count,
            "avg_rally_pct":      _s(h.avg_rally_pct),
            "avg_rally_days":     h.avg_rally_days,
            "avg_correction_pct": _s(h.avg_correction_pct),
            "avg_correction_days":h.avg_correction_days,
            "max_rally_pct":      _s(h.max_rally_pct),
            "max_correction_pct": _s(h.max_correction_pct),
            "total_moves":        len(h.moves),
            "current_matches":    matches,
            "all_moves": [{
                "start_date": str(mv.start_date),
                "magnitude":  _s(mv.magnitude),
                "direction":  mv.direction,
                "duration":   mv.duration,
                "cause":      mv.cause,
            } for mv in h.moves],
        }

    return out


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)