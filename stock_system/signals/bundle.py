# signals/bundle.py
from dataclasses import dataclass, field
from datetime import date
from signals.technical   import TechnicalSignals,   compute_technical
from signals.fundamental import FundamentalSignals, compute_fundamental
from signals.macro       import MacroSignals,        compute_macro
from signals.historical  import HistoricalProfile,  compute_historical
from signals.weighting   import detect_context, compute_weights, apply_weights, print_weights


@dataclass
class SignalBundle:
    symbol:      str
    as_of:       date
    technical:   TechnicalSignals   | None
    fundamental: FundamentalSignals | None
    macro:       MacroSignals       | None
    historical:  HistoricalProfile  | None
    overall_score:       float
    recommendation:      str
    primary_risk:        str
    primary_opportunity: str
    confidence:          str
    context_summary:     str
    weights_used:        dict


def _recommendation(score: float) -> str:
    if score >= 50:    return "BUY"
    elif score >= 20:  return "ADD"
    elif score >= -20: return "HOLD"
    elif score >= -50: return "REDUCE"
    else:              return "SELL"


def _primary_risk(tech, fund, macro) -> str:
    risks = []
    if tech  and tech.rsi_signal == "overbought":
        risks.append("RSI overbought — momentum stretched")
    if tech  and tech.trend_signal in ("downtrend", "strong_downtrend"):
        risks.append("Price below key moving averages")
    if fund  and (fund.pat_growth_yoy or 0) < -10:
        risks.append("Earnings declining YoY")
    if fund  and fund.valuation_signal == "expensive":
        risks.append("Valuation stretched vs historical average")
    if macro and macro.vix_regime in ("elevated", "fear"):
        vix_str = f"{macro.india_vix:.1f}" if macro.india_vix else "N/A"
        risks.append(f"India VIX elevated ({vix_str}) — market uncertainty")
    if macro and macro.fii_trend == "selling":
        risks.append("FIIs net selling — institutional outflows")
    return risks[0] if risks else "No significant risks identified"


def _primary_opportunity(tech, fund, macro) -> str:
    opps = []
    if tech  and tech.rsi_signal == "oversold":
        opps.append("RSI oversold — potential bounce zone")
    if tech  and tech.pct_from_52w_high < -20:
        opps.append(f"{abs(tech.pct_from_52w_high):.1f}% below 52W high — deep discount")
    if fund  and fund.valuation_signal == "cheap":
        opps.append(f"PE {(fund.pe_vs_avg_pct or 0):.1f}% below 3Y average — historically cheap")
    if fund  and (fund.pat_growth_yoy or 0) > 20:
        opps.append(f"Strong earnings growth {fund.pat_growth_yoy:.1f}% YoY")
    if macro and macro.fii_trend == "buying":
        opps.append("FIIs net buying — institutional confidence")
    if macro and macro.market_regime == "risk_on":
        opps.append("Broad market in risk-on mode")
    return opps[0] if opps else "No strong opportunity at current levels"


def build_bundle(symbol: str, time_horizon: str = "medium") -> SignalBundle:
    print(f"\n[Bundle] Building signal bundle for {symbol} (horizon: {time_horizon})...")

    tech  = compute_technical(symbol)
    fund  = compute_fundamental(symbol)
    macro = compute_macro()
    hist  = compute_historical(symbol)

    # Phase 4: Contextual weighting
    context = detect_context(symbol, technical=tech, macro=macro,
                             time_horizon=time_horizon)
    weights = compute_weights(context)
    print_weights(context, weights)

    # Historical score
    hist_score = None
    if hist:
        recent_moves = [m for m in hist.moves if m.start_date.year >= date.today().year - 1]
        rallies     = sum(1 for m in recent_moves if m.direction == "rally")
        corrections = sum(1 for m in recent_moves if m.direction == "correction")
        hist_score  = (rallies - corrections) / max(len(recent_moves), 1) * 100

    overall = apply_weights(
        weights,
        tech_score  = tech.overall_score  if tech  else None,
        fund_score  = fund.overall_score  if fund  else None,
        macro_score = macro.overall_score if macro else None,
        hist_score  = hist_score,
    )

    rec        = _recommendation(overall)
    risk       = _primary_risk(tech, fund, macro)
    opp        = _primary_opportunity(tech, fund, macro)
    layers     = sum([tech is not None, fund is not None,
                      macro is not None, hist is not None])
    confidence = "high" if layers == 4 else "medium" if layers >= 2 else "low"

    bundle = SignalBundle(
        symbol=symbol, as_of=date.today(),
        technical=tech, fundamental=fund, macro=macro, historical=hist,
        overall_score=overall, recommendation=rec,
        primary_risk=risk, primary_opportunity=opp,
        confidence=confidence,
        context_summary=weights.dominant_context,
        weights_used={
            "technical":   weights.technical,
            "fundamental": weights.fundamental,
            "macro":       weights.macro,
            "historical":  weights.historical,
        }
    )

    _print_bundle(bundle)
    return bundle


def _print_bundle(b: SignalBundle):
    from rich.console import Console
    c = Console()
    c.print(f"\n{'─'*55}")
    c.print(f"[bold] Signal Bundle — {b.symbol} | {b.as_of}[/bold]")
    c.print(f"{'─'*55}")

    score = b.overall_score
    color = "green" if score > 20 else "red" if score < -20 else "yellow"
    c.print(f"Overall score  : [{color}]{score:+.1f}[/{color}] / 100")
    c.print(f"Recommendation : [bold {color}]{b.recommendation}[/bold {color}]")
    c.print(f"Confidence     : {b.confidence}")
    c.print(f"Context        : {b.context_summary}")
    c.print(f"Weights applied: T={b.weights_used['technical']:.0%}  "
            f"F={b.weights_used['fundamental']:.0%}  "
            f"M={b.weights_used['macro']:.0%}  "
            f"H={b.weights_used['historical']:.0%}")

    if b.technical:
        t = b.technical
        adx_label = 'strong' if t.adx > 30 else 'moderate' if t.adx > 18 else 'weak'
        c.print(f"\n[cyan]Technical[/cyan]  score={t.overall_score:+.1f}")
        c.print(f"  Close ₹{t.close:,.2f}  RSI {t.rsi_14:.1f} ({t.rsi_signal})  ADX {t.adx:.1f} ({adx_label})")
        c.print(f"  Trend: {t.trend_signal}  MACD: {t.macd_signal}")
        c.print(f"  EMA20 ₹{t.ema_20:,.2f}  EMA50 ₹{t.ema_50:,.2f}  EMA200 ₹{t.ema_200:,.2f}")
        c.print(f"  S1 ₹{t.s1:,.2f}  S2 ₹{t.s2:,.2f}  |  R1 ₹{t.r1:,.2f}  R2 ₹{t.r2:,.2f}")
        c.print(f"  52W: High ₹{t.high_52w:,.2f} ({t.pct_from_52w_high:+.1f}%)  "
                f"Low ₹{t.low_52w:,.2f} ({t.pct_from_52w_low:+.1f}%)")

    if b.fundamental:
        f = b.fundamental
        c.print(f"\n[cyan]Fundamental[/cyan]  score={f.overall_score:+.1f}")
        pe_str  = f"{f.pe:.1f}"  if f.pe  else "N/A"
        pb_str  = f"{f.pb:.1f}"  if f.pb  else "N/A"
        roe_str = f"{f.roe:.1f}" if f.roe else "N/A"
        c.print(f"  PE {pe_str}  PB {pb_str}  ROE {roe_str}")
        if f.pat_growth_yoy is not None:
            c.print(f"  PAT YoY: {f.pat_growth_yoy:+.1f}%")
        else:
            c.print(f"  PAT growth: building history...")
        c.print(f"  Last quarter: {f.last_quarter}  Earnings: {f.growth_signal}")

    if b.macro:
        m = b.macro
        c.print(f"\n[cyan]Macro[/cyan]  score={m.overall_score:+.1f}")
        vix_str   = f"{m.india_vix:.1f}"    if m.india_vix    else "N/A"
        crude_str = f"{m.crude_1m_ret:+.1f}%" if m.crude_1m_ret else "N/A"
        gold_str  = f"{m.gold_1m_ret:+.1f}%"  if m.gold_1m_ret  else "N/A"
        c.print(f"  VIX {vix_str} ({m.vix_regime})  Nifty: {m.nifty_trend}")
        if m.fii_net_7d is not None:
            c.print(f"  FII 7D: ₹{m.fii_net_7d:+,.0f}Cr ({m.fii_trend})")
        else:
            c.print(f"  FII: limited data")
        c.print(f"  Crude 1M: {crude_str}  Gold 1M: {gold_str}")

    if b.historical:
        h = b.historical
        c.print(f"\n[cyan]Historical (5Y)[/cyan]  {len(h.moves)} moves")
        c.print(f"  Rallies: {h.rally_count} avg +{h.avg_rally_pct:.1f}% / {h.avg_rally_days}d")
        c.print(f"  Corrections: {h.correction_count} avg {h.avg_correction_pct:.1f}% / {h.avg_correction_days}d")
        if h.current_matches:
            c.print(f"  Pattern matches:")
            for m in h.current_matches:
                c.print(f"    {m.period} ({m.similarity:.0%}) → {m.what_followed}")

    c.print(f"\n[red]Risk:[/red]  {b.primary_risk}")
    c.print(f"[green]Opp:[/green]   {b.primary_opportunity}")
    c.print(f"{'─'*55}\n")