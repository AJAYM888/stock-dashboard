# signals/fundamental.py
import pandas as pd
from dataclasses import dataclass
from database import get_session, QuarterlyResult, FundamentalSnapshot


@dataclass
class FundamentalSignals:
    # Latest ratios
    pe:          float | None
    pb:          float | None
    roe:         float | None
    ev_ebitda:   float | None
    market_cap:  float | None

    # Historical PE context
    pe_avg_3y:      float | None
    pe_vs_avg_pct:  float | None   # % premium (+) or discount (-)

    # Earnings quality
    pat_growth_yoy: float | None
    rev_growth_yoy: float | None
    ebitda_margin:  float | None
    eps_trend:      str            # "improving" / "stable" / "deteriorating"

    # Recent quarters summary
    last_quarter:   str
    quarters_of_growth: int        # consecutive quarters of PAT growth

    # Score
    overall_score: float
    valuation_signal: str          # "cheap" / "fair" / "expensive"
    growth_signal:    str          # "accelerating" / "stable" / "slowing"


def compute_fundamental(symbol: str) -> FundamentalSignals | None:
    session = get_session()
    try:
        # ── Ratios snapshot ───────────────────
        snap = (
            session.query(FundamentalSnapshot)
            .filter_by(symbol=symbol)
            .order_by(FundamentalSnapshot.date.desc())
            .first()
        )

        pe = pb = roe = ev_ebitda = market_cap = None
        if snap:
            pe         = snap.pe
            pb         = snap.pb
            roe        = snap.roe
            ev_ebitda  = snap.ev_ebitda
            market_cap = snap.market_cap

        # ── Quarterly results ─────────────────
        results = (
            session.query(QuarterlyResult)
            .filter_by(symbol=symbol)
            .order_by(QuarterlyResult.period.desc())
            .limit(12)
            .all()
        )

        if not results:
            return FundamentalSignals(
                pe=pe, pb=pb, roe=roe, ev_ebitda=ev_ebitda, market_cap=market_cap,
                pe_avg_3y=None, pe_vs_avg_pct=None,
                pat_growth_yoy=None, rev_growth_yoy=None, ebitda_margin=None,
                eps_trend="unknown", last_quarter="N/A", quarters_of_growth=0,
                overall_score=0.0, valuation_signal="unknown", growth_signal="unknown"
            )

        latest = results[0]

        # ── PE history (compute avg from price + eps) ──
        # Since we store PE as daily snapshot, compute a simple trailing avg
        snaps = (
            session.query(FundamentalSnapshot)
            .filter_by(symbol=symbol)
            .order_by(FundamentalSnapshot.date.desc())
            .limit(252 * 3)   # ~3 years
            .all()
        )
        pe_history = [s.pe for s in snaps if s.pe and s.pe > 0 and s.pe < 200]
        pe_avg_3y  = round(sum(pe_history) / len(pe_history), 2) if pe_history else None
        pe_vs_avg  = None
        if pe and pe_avg_3y:
            pe_vs_avg = round((pe - pe_avg_3y) / pe_avg_3y * 100, 2)

        # ── EPS trend ─────────────────────────
        eps_vals = [r.eps for r in results[:6] if r.eps is not None]
        if len(eps_vals) >= 3:
            # Compare first half vs second half of last 6 quarters
            recent = sum(eps_vals[:3]) / 3
            older  = sum(eps_vals[3:]) / max(len(eps_vals[3:]), 1)
            if older and recent > older * 1.05:   eps_trend = "improving"
            elif older and recent < older * 0.95: eps_trend = "deteriorating"
            else:                                  eps_trend = "stable"
        else:
            eps_trend = "insufficient_data"

        # ── Consecutive growth quarters ────────
        consec = 0
        for r in results:
            if r.pat_yoy is not None and r.pat_yoy > 0:
                consec += 1
            else:
                break

        # ── Scoring ───────────────────────────
        score = 0.0

        # Valuation (max ±40)
        if pe_vs_avg is not None:
            if pe_vs_avg < -20:   score += 30    # deeply cheap
            elif pe_vs_avg < -10: score += 15
            elif pe_vs_avg < 10:  score += 0     # fair
            elif pe_vs_avg < 20:  score -= 15
            else:                  score -= 30    # expensive

        # Growth (max ±40)
        pat_yoy = latest.pat_yoy
        if pat_yoy is not None:
            if pat_yoy > 30:    score += 40
            elif pat_yoy > 15:  score += 25
            elif pat_yoy > 0:   score += 10
            elif pat_yoy > -10: score -= 10
            else:               score -= 35

        # Consecutive growth (max +20)
        score += min(consec * 5, 20)

        score = max(-100, min(100, score))

        # ── Signals ───────────────────────────
        val_sig = ("cheap"     if (pe_vs_avg or 0) < -10 else
                   "expensive" if (pe_vs_avg or 0) > 15  else "fair")

        growth_sig = ("accelerating" if eps_trend == "improving" else
                      "slowing"      if eps_trend == "deteriorating" else "stable")

        return FundamentalSignals(
            pe=pe, pb=pb, roe=roe, ev_ebitda=ev_ebitda, market_cap=market_cap,
            pe_avg_3y=pe_avg_3y, pe_vs_avg_pct=pe_vs_avg,
            pat_growth_yoy=latest.pat_yoy,
            rev_growth_yoy=latest.revenue_yoy,
            ebitda_margin=latest.ebitda_margin,
            eps_trend=eps_trend,
            last_quarter=latest.period,
            quarters_of_growth=consec,
            overall_score=round(score, 1),
            valuation_signal=val_sig,
            growth_signal=growth_sig,
        )
    finally:
        session.close()