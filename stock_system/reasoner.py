# reasoner.py — run this to generate a full AI decision brief

from signals.bundle  import build_bundle
from reasoning.graph import get_graph
from rich.console    import Console
from rich.panel      import Panel
from rich.rule       import Rule
from config          import WATCHLIST
from datetime        import date


def _bundle_to_dict(bundle) -> dict:
    """Serialize SignalBundle to a plain dict for the LLM state."""
    d = {
        "symbol":          bundle.symbol,
        "as_of":           str(bundle.as_of),
        "overall_score":   bundle.overall_score,
        "recommendation":  bundle.recommendation,
        "context_summary": bundle.context_summary,
        "weights_used":    bundle.weights_used,
    }

    if bundle.technical:
        t = bundle.technical
        d["technical"] = {
            "close": t.close, "high": t.high, "low": t.low,
            "volume": t.volume, "delivery_pct": t.delivery_pct,
            "rsi_14": t.rsi_14, "rsi_signal": t.rsi_signal,
            "macd_line": t.macd_line, "macd_signal": t.macd_signal,
            "macd_histogram": t.macd_histogram,
            "stoch_k": t.stoch_k, "stoch_d": t.stoch_d,
            "ema_20": t.ema_20, "ema_50": t.ema_50, "ema_200": t.ema_200,
            "adx": t.adx, "trend_signal": t.trend_signal,
            "bb_upper": t.bb_upper, "bb_lower": t.bb_lower,
            "bb_position": t.bb_position, "atr_14": t.atr_14,
            "pivot": t.pivot,
            "s1": t.s1, "s2": t.s2, "s3": t.s3,
            "r1": t.r1, "r2": t.r2, "r3": t.r3,
            "high_52w": t.high_52w, "low_52w": t.low_52w,
            "pct_from_52w_high": t.pct_from_52w_high,
            "pct_from_52w_low":  t.pct_from_52w_low,
            "overall_score": t.overall_score,
        }

    if bundle.fundamental:
        f = bundle.fundamental
        d["fundamental"] = {
            "pe": f.pe, "pb": f.pb, "roe": f.roe,
            "ev_ebitda": f.ev_ebitda, "market_cap": f.market_cap,
            "pe_vs_avg_pct": f.pe_vs_avg_pct,
            "pat_growth_yoy": f.pat_growth_yoy,
            "rev_growth_yoy": f.rev_growth_yoy,
            "ebitda_margin": f.ebitda_margin,
            "last_quarter": f.last_quarter,
            "quarters_of_growth": f.quarters_of_growth,
            "eps_trend": f.eps_trend,
            "valuation_signal": f.valuation_signal,
            "growth_signal": f.growth_signal,
            "overall_score": f.overall_score,
        }

    if bundle.macro:
        m = bundle.macro
        d["macro"] = {
            "india_vix": m.india_vix, "vix_regime": m.vix_regime,
            "nifty_trend": m.nifty_trend, "nifty_1m_ret": m.nifty_1m_ret,
            "crude_1m_ret": m.crude_1m_ret, "gold_1m_ret": m.gold_1m_ret,
            "dxy_value": m.dxy_value,
            "fii_net_7d": m.fii_net_7d, "fii_net_30d": m.fii_net_30d,
            "fii_trend": m.fii_trend,
            "market_regime": m.market_regime,
            "overall_score": m.overall_score,
        }

    if bundle.historical:
        h = bundle.historical
        matches = []
        for match in (h.current_matches or []):
            matches.append({
                "period":       match.period,
                "similarity":   match.similarity,
                "what_followed":match.what_followed,
                "move": {
                    "direction":   match.move.direction,
                    "magnitude":   match.move.magnitude,
                    "cause":       match.move.cause,
                    "cause_detail":match.move.cause_detail,
                    "rsi_at_start":match.move.rsi_at_start,
                }
            })
        d["historical"] = {
            "rally_count":          h.rally_count,
            "correction_count":     h.correction_count,
            "avg_rally_pct":        h.avg_rally_pct,
            "avg_rally_days":       h.avg_rally_days,
            "avg_correction_pct":   h.avg_correction_pct,
            "avg_correction_days":  h.avg_correction_days,
            "max_rally_pct":        h.max_rally_pct,
            "max_correction_pct":   h.max_correction_pct,
            "current_matches":      matches,
        }

    return d


def run_reasoner(symbol: str, time_horizon: str = "medium"):
    c = Console()
    c.print(Rule(f"[bold cyan] AI Reasoner — {symbol} [/bold cyan]"))

    # Step 1: Build signal bundle
    bundle = build_bundle(symbol, time_horizon=time_horizon)
    bundle_dict = _bundle_to_dict(bundle)

    # Step 2: Run LangGraph pipeline
    c.print("\n[bold cyan]Running LangGraph reasoning pipeline...[/bold cyan]")
    c.print("  Technical agent → Fundamental agent → Macro agent → Synthesis → Decision\n")

    graph = get_graph()
    initial_state: dict = {
        "symbol":               symbol,
        "horizon":              time_horizon,
        "bundle_data":          bundle_dict,
        "technical_analysis":   "",
        "fundamental_analysis": "",
        "macro_analysis":       "",
        "historical_analysis":  "",
        "bull_case":            "",
        "bear_case":            "",
        "decision_brief":       "",
        "price_targets":        {},
    }

    final_state = graph.invoke(initial_state)

    # Step 3: Print the decision brief
    c.print(Panel(
        final_state["decision_brief"],
        title=f"[bold green]Decision Brief — {symbol} — {date.today()}[/bold green]",
        border_style="green",
        padding=(1, 2),
    ))

    # Step 4: Print price targets
    targets = final_state["price_targets"]
    if targets:
        c.print("\n[bold]Price Targets (auto-extracted)[/bold]")
        c.print(f"  Entry zone : ₹{targets.get('entry_zone_low')} – ₹{targets.get('entry_zone_high')}")
        c.print(f"  Stop loss  : ₹{targets.get('stop_loss')}")
        c.print(f"  Target 1   : ₹{targets.get('target_1')}  ({targets.get('reward_t1')}% upside)")
        c.print(f"  Target 2   : ₹{targets.get('target_2')}  ({targets.get('reward_t2')}% upside)")
        c.print(f"  Risk       : {targets.get('risk')}% downside to stop")
        c.print(f"  R/R ratio  : {targets.get('risk_reward_ratio')}:1")

    return final_state


if __name__ == "__main__":
    import sys
    symbol  = sys.argv[1] if len(sys.argv) > 1 else "MCX"
    horizon = sys.argv[2] if len(sys.argv) > 2 else "medium"
    run_reasoner(symbol, horizon)