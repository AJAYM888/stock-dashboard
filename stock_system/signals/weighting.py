# signals/weighting.py
# Contextual weighting engine.
# Detects current market context and dynamically assigns
# weights to each signal layer — rather than fixed 40/35/25.

from dataclasses import dataclass, field
from datetime import date, timedelta
from database import get_session, CorporateEvent, MacroData


@dataclass
class Context:
    """Everything the engine knows about the current situation."""
    # Event proximity
    days_to_next_event: int | None    # None = no known event
    next_event_type:    str | None    # "quarterly_result", "board_meeting" etc.

    # Market state
    vix:          float | None
    vix_regime:   str              # "calm" / "normal" / "elevated" / "fear"
    nifty_trend:  str              # "uptrend" / "downtrend" / "sideways"

    # Stock-level state
    trend_strength:   str          # "strong" / "moderate" / "weak"  (from ADX)
    rsi_extreme:      str          # "oversold" / "overbought" / "neutral"
    near_52w_high:    bool         # within 5% of 52W high
    near_52w_low:     bool         # within 10% of 52W low

    # User intent (default: medium term)
    time_horizon: str              # "short" / "medium" / "long"


@dataclass
class WeightSet:
    """Weights for each signal layer — must sum to 1.0."""
    technical:   float
    fundamental: float
    macro:       float
    historical:  float

    # Human-readable explanation of why these weights were chosen
    dominant_context: str
    reasoning:        list[str] = field(default_factory=list)

    def validate(self):
        total = self.technical + self.fundamental + self.macro + self.historical
        assert abs(total - 1.0) < 0.01, f"Weights must sum to 1.0, got {total}"


# ── Predefined weight profiles ────────────────────────────────────
# Each profile is a named scenario with its weight set.
# The engine blends between profiles based on context strength.

PROFILES = {
    "results_imminent": WeightSet(
        technical=0.20, fundamental=0.15, macro=0.30, historical=0.35,
        dominant_context="Event imminent",
        reasoning=[
            "Results in <3 days — event risk dominates",
            "Historical analogues most predictive near earnings",
            "Macro context matters more than trend in event windows",
            "Fundamentals de-weighted (already known, priced in)",
        ]
    ),
    "results_near": WeightSet(
        technical=0.25, fundamental=0.20, macro=0.25, historical=0.30,
        dominant_context="Event approaching",
        reasoning=[
            "Results in 3–7 days — positioning phase",
            "Historical pattern matches highly relevant",
            "Technical levels (S/R) key for entry/exit",
        ]
    ),
    "high_vix": WeightSet(
        technical=0.20, fundamental=0.15, macro=0.50, historical=0.15,
        dominant_context="Market fear (VIX elevated)",
        reasoning=[
            "VIX elevated — macro dominates all other signals",
            "Stock-specific signals unreliable in fear environments",
            "Everything falls in a market crash — beta matters most",
        ]
    ),
    "strong_trend": WeightSet(
        technical=0.55, fundamental=0.20, macro=0.15, historical=0.10,
        dominant_context="Strong directional trend",
        reasoning=[
            "ADX > 30 — momentum and trend signals most reliable",
            "Strong trends tend to persist — technicals lead",
            "Fundamentals already reflected in trend",
        ]
    ),
    "near_52w_high": WeightSet(
        technical=0.35, fundamental=0.30, macro=0.20, historical=0.15,
        dominant_context="Near 52-week high",
        reasoning=[
            "Near 52W high — valuation and fundamentals matter more",
            "Technical resistance heavy at 52W high",
            "Sustainability depends on earnings quality",
        ]
    ),
    "near_52w_low": WeightSet(
        technical=0.30, fundamental=0.15, macro=0.20, historical=0.35,
        dominant_context="Near 52-week low",
        reasoning=[
            "Near 52W low — historical bounces most predictive",
            "Fundamentals less useful when sentiment is broken",
            "Technical support levels critical",
        ]
    ),
    "long_term": WeightSet(
        technical=0.15, fundamental=0.55, macro=0.20, historical=0.10,
        dominant_context="Long-term horizon",
        reasoning=[
            "Long horizon — business fundamentals dominate",
            "Short-term technical noise irrelevant over months",
            "Valuation vs growth is the primary decision factor",
        ]
    ),
    "short_term": WeightSet(
        technical=0.55, fundamental=0.10, macro=0.20, historical=0.15,
        dominant_context="Short-term trade",
        reasoning=[
            "Short horizon — technicals and momentum dominate",
            "Fundamentals move too slowly to matter short-term",
            "Entry/exit precision critical",
        ]
    ),
    "default": WeightSet(
        technical=0.40, fundamental=0.25, macro=0.20, historical=0.15,
        dominant_context="Balanced — no dominant context",
        reasoning=[
            "No single dominant context detected",
            "Balanced weights across all signal layers",
        ]
    ),
}


def _blend(w1: WeightSet, w2: WeightSet, alpha: float) -> WeightSet:
    """
    Blend two weight sets. alpha=0 → pure w1, alpha=1 → pure w2.
    """
    return WeightSet(
        technical   = round(w1.technical   * (1 - alpha) + w2.technical   * alpha, 3),
        fundamental = round(w1.fundamental * (1 - alpha) + w2.fundamental * alpha, 3),
        macro       = round(w1.macro       * (1 - alpha) + w2.macro       * alpha, 3),
        historical  = round(w1.historical  * (1 - alpha) + w2.historical  * alpha, 3),
        dominant_context=w2.dominant_context if alpha > 0.5 else w1.dominant_context,
        reasoning=w1.reasoning + w2.reasoning,
    )


# ── Context detection ─────────────────────────────────────────────

def detect_context(symbol: str, technical=None, macro=None,
                   time_horizon: str = "medium") -> Context:
    """
    Reads from DB + signal objects to build a full Context snapshot.
    """
    session = get_session()
    try:
        # ── Days to next event ────────────────
        today = date.today()
        next_event = (
            session.query(CorporateEvent)
            .filter(
                CorporateEvent.symbol == symbol,
                CorporateEvent.event_date >= today,
            )
            .order_by(CorporateEvent.event_date)
            .first()
        )

        days_to_event = None
        next_event_type = None
        if next_event:
            days_to_event   = (next_event.event_date - today).days
            next_event_type = next_event.event_type

        # ── VIX from macro signals ────────────
        vix        = macro.india_vix   if macro else None
        vix_regime = macro.vix_regime  if macro else "normal"
        nifty_trend= macro.nifty_trend if macro else "sideways"

        # ── Stock technical state ─────────────
        trend_strength = "moderate"
        rsi_extreme    = "neutral"
        near_high      = False
        near_low       = False

        if technical:
            adx = technical.adx
            trend_strength = ("strong"   if adx > 30 else
                              "weak"     if adx < 18 else "moderate")
            rsi_extreme    = technical.rsi_signal
            near_high      = technical.pct_from_52w_high > -5    # within 5% of high
            near_low       = technical.pct_from_52w_low  < 15    # within 15% of low

        return Context(
            days_to_next_event=days_to_event,
            next_event_type=next_event_type,
            vix=vix, vix_regime=vix_regime, nifty_trend=nifty_trend,
            trend_strength=trend_strength,
            rsi_extreme=rsi_extreme,
            near_52w_high=near_high,
            near_52w_low=near_low,
            time_horizon=time_horizon,
        )
    finally:
        session.close()


def compute_weights(context: Context) -> WeightSet:
    """
    Core engine. Maps context → weight set.
    Priority order (highest to lowest):
      1. Time horizon (user intent — always respected)
      2. Event proximity (most time-sensitive)
      3. Market fear (VIX) — overrides everything in fear regime
      4. Technical state (trend strength, extremes)
      5. Price level (52W extremes)
      6. Default
    """
    reasoning = []

    # ── Priority 1: Explicit time horizon ────
    if context.time_horizon == "long":
        base = PROFILES["long_term"]
        reasoning.append("Long-term horizon set — fundamentals weighted highest")
    elif context.time_horizon == "short":
        base = PROFILES["short_term"]
        reasoning.append("Short-term horizon set — technicals weighted highest")
    else:
        base = PROFILES["default"]

    # ── Priority 2: Fear regime — overrides everything ──
    if context.vix_regime == "fear":
        weights = _blend(base, PROFILES["high_vix"], alpha=0.85)
        weights.reasoning = [f"VIX extreme ({context.vix:.1f}) — macro signal overrides all others"] + reasoning
        weights.dominant_context = "Market fear — macro dominates"
        return weights

    if context.vix_regime == "elevated":
        base = _blend(base, PROFILES["high_vix"], alpha=0.45)
        reasoning.append(f"VIX elevated ({context.vix:.1f}) — macro weight boosted")

    # ── Priority 3: Event proximity ───────────
    days = context.days_to_next_event
    if days is not None:
        if days <= 3:
            event_weight = _blend(base, PROFILES["results_imminent"], alpha=0.85)
            event_weight.reasoning = [
                f"Results in {days} day(s) — event risk is the dominant factor",
                f"Event type: {context.next_event_type}",
            ] + reasoning
            event_weight.dominant_context = f"Results imminent ({days}d)"
            return event_weight

        elif days <= 7:
            alpha = 0.6 - (days - 3) * 0.05   # smoothly decreases 3→7 days
            base  = _blend(base, PROFILES["results_near"], alpha=alpha)
            reasoning.append(f"Results in {days} days — positioning window, historical patterns boosted")

        elif days <= 14:
            base  = _blend(base, PROFILES["results_near"], alpha=0.25)
            reasoning.append(f"Results in {days} days — mild pre-event adjustment")

    # ── Priority 4: Trend strength ────────────
    if context.trend_strength == "strong" and context.time_horizon != "long":
        base = _blend(base, PROFILES["strong_trend"], alpha=0.40)
        reasoning.append("Strong trend (ADX > 30) — technical signals reliable, weight boosted")

    # ── Priority 5: 52W extremes ──────────────
    if context.near_52w_high and context.time_horizon != "short":
        base = _blend(base, PROFILES["near_52w_high"], alpha=0.35)
        reasoning.append("Near 52W high — valuation sustainability becomes the key question")

    if context.near_52w_low:
        base = _blend(base, PROFILES["near_52w_low"], alpha=0.40)
        reasoning.append("Near 52W low — historical bounce patterns most predictive here")

    # ── RSI extreme nudge ─────────────────────
    if context.rsi_extreme == "oversold":
        # Oversold → boost historical (bounce patterns) + technical (support levels)
        base.historical  = round(min(base.historical  + 0.05, 0.40), 3)
        base.fundamental = round(max(base.fundamental - 0.05, 0.10), 3)
        reasoning.append("RSI oversold — historical bounce patterns and support levels prioritised")

    elif context.rsi_extreme == "overbought":
        # Overbought → boost fundamental (can valuation sustain this?)
        base.fundamental = round(min(base.fundamental + 0.05, 0.45), 3)
        base.technical   = round(max(base.technical   - 0.05, 0.15), 3)
        reasoning.append("RSI overbought — valuation sustainability check boosted")

    # Re-normalise to ensure sum = 1.0
    total = base.technical + base.fundamental + base.macro + base.historical
    if abs(total - 1.0) > 0.01:
        base.technical   = round(base.technical   / total, 3)
        base.fundamental = round(base.fundamental / total, 3)
        base.macro       = round(base.macro       / total, 3)
        base.historical  = round(base.historical  / total, 3)

    base.reasoning = reasoning
    return base


def apply_weights(weights: WeightSet,
                  tech_score:  float | None,
                  fund_score:  float | None,
                  macro_score: float | None,
                  hist_score:  float | None) -> float:
    """
    Compute final weighted score.
    If a layer has no data, redistribute its weight proportionally.
    """
    available = {
        "technical":   (weights.technical,   tech_score),
        "fundamental": (weights.fundamental, fund_score),
        "macro":       (weights.macro,        macro_score),
        "historical":  (weights.historical,   hist_score),
    }

    # Filter out layers with no score
    valid   = {k: v for k, v in available.items() if v[1] is not None}
    missing = {k: v for k, v in available.items() if v[1] is None}

    if not valid:
        return 0.0

    # Redistribute missing weights proportionally to valid layers
    missing_weight = sum(w for w, _ in missing.values())
    valid_total    = sum(w for w, _ in valid.values())

    final_score = 0.0
    for k, (w, score) in valid.items():
        adjusted_w = w + (w / valid_total * missing_weight)
        final_score += adjusted_w * score

    return round(final_score, 1)


def print_weights(context: Context, weights: WeightSet):
    """Print a clear explanation of the weighting decision."""
    from rich.console import Console
    from rich.table import Table
    from rich import box

    c = Console()
    c.print(f"\n[bold cyan]Contextual Weights — {weights.dominant_context}[/bold cyan]")

    # Context summary
    if context.days_to_next_event is not None:
        c.print(f"  Event: {context.next_event_type} in {context.days_to_next_event} day(s)")
    c.print(f"  VIX: {context.vix:.1f} ({context.vix_regime})" if context.vix else "  VIX: N/A")
    c.print(f"  Horizon: {context.time_horizon}  |  Trend: {context.trend_strength}  |  RSI: {context.rsi_extreme}")

    # Weight table
    t = Table(box=box.SIMPLE, show_header=True)
    t.add_column("Signal Layer",  style="white")
    t.add_column("Weight",        style="cyan", justify="right")
    t.add_column("Bar",           style="green")

    for layer, w in [
        ("Technical",   weights.technical),
        ("Fundamental", weights.fundamental),
        ("Macro",       weights.macro),
        ("Historical",  weights.historical),
    ]:
        bar = "█" * int(w * 30)
        t.add_row(layer, f"{w:.0%}", bar)

    c.print(t)

    if weights.reasoning:
        c.print("  [dim]Why:[/dim]")
        for r in weights.reasoning[:4]:
            c.print(f"    [dim]· {r}[/dim]")