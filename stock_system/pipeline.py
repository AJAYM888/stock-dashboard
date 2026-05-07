# ─────────────────────────────────────────────
#  pipeline.py — main orchestrator
#  Run this directly for the first time to do
#  a full 5-year historical data load.
#  The scheduler calls it daily after that.
# ─────────────────────────────────────────────

import time
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from datetime import datetime

from database import init_db
from config import WATCHLIST
from collectors.price       import collect_price
from collectors.fundamentals import collect_fundamentals
from collectors.derivatives  import collect_derivatives, collect_fii_dii
from collectors.macro        import collect_macro
from collectors.news         import collect_news

console = Console()


def run_full_pipeline(symbols: list[str] = None, historical: bool = True):
    """
    Full pipeline run.
    historical=True  → fetch 5 years of data (first-time setup)
    historical=False → fetch recent data only (daily scheduler run)
    """
    symbols = symbols or WATCHLIST
    start   = datetime.now()

    console.print(Panel.fit(
        f"[bold]Stock Decision System — Data Pipeline[/bold]\n"
        f"Mode: {'[yellow]Historical (5Y)[/yellow]' if historical else '[green]Daily Update[/green]'}\n"
        f"Symbols: {', '.join(symbols)}\n"
        f"Started: {start.strftime('%Y-%m-%d %H:%M:%S')}",
        border_style="blue"
    ))

    # ── Step 1: DB initialisation ─────────────
    console.print("\n[bold cyan]Step 1/5[/bold cyan] — Initialising database...")
    init_db()

    # ── Step 2: Price & delivery data ─────────
    console.print("\n[bold cyan]Step 2/5[/bold cyan] — Collecting price & delivery data...")
    for symbol in symbols:
        try:
            collect_price(symbol, years=5 if historical else 0)
            time.sleep(1)   # polite pause between symbols
        except Exception as e:
            console.print(f"  [red]✗[/red] {symbol} price error: {e}")

    # ── Step 3: Macro data ────────────────────
    console.print("\n[bold cyan]Step 3/5[/bold cyan] — Collecting macro indicators...")
    try:
        collect_macro(years=5 if historical else 1)
    except Exception as e:
        console.print(f"  [red]✗[/red] Macro error: {e}")

    # ── Step 4: Derivatives + FII/DII ─────────
    console.print("\n[bold cyan]Step 4/5[/bold cyan] — Collecting derivatives & flows...")
    for symbol in symbols:
        try:
            collect_derivatives(symbol)
            time.sleep(1)
        except Exception as e:
            console.print(f"  [red]✗[/red] {symbol} derivatives error: {e}")

    try:
        collect_fii_dii()
    except Exception as e:
        console.print(f"  [red]✗[/red] FII/DII error: {e}")

    # ── Step 5: Fundamentals + News ───────────
    console.print("\n[bold cyan]Step 5/5[/bold cyan] — Collecting fundamentals & news...")
    for symbol in symbols:
        try:
            from collectors.fundamentals import collect_fundamentals
            collect_fundamentals(symbol)
            time.sleep(1)
        except Exception as e:
            console.print(f"  [red]✗[/red] {symbol} fundamentals error: {e}")

    try:
        collect_news(symbols)
    except Exception as e:
        console.print(f"  [red]✗[/red] News error: {e}")

    # ── Summary ───────────────────────────────
    elapsed = (datetime.now() - start).total_seconds()
    console.print(Panel.fit(
        f"[bold green]Pipeline complete![/bold green]\n"
        f"Elapsed: {elapsed:.1f}s\n"
        f"Database: stock_system.db",
        border_style="green"
    ))


def run_daily_update():
    """Lightweight version — called by scheduler every evening."""
    run_full_pipeline(historical=False)


def verify_data():
    """Quick sanity check — print row counts for all tables."""
    from database import get_session, PriceData, MacroData, FIIDIIFlow, NewsItem, QuarterlyResult, DerivativesSnapshot

    session = get_session()
    try:
        console.print("\n[bold]── Database Contents ──[/bold]")
        tables = [
            ("Price data",       PriceData),
            ("Macro data",       MacroData),
            ("FII/DII flows",    FIIDIIFlow),
            ("News articles",    NewsItem),
            ("Quarterly results",QuarterlyResult),
            ("Derivatives",      DerivativesSnapshot),
        ]
        for name, model in tables:
            count = session.query(model).count()
            console.print(f"  {name:<22} {count:>6,} rows")
    finally:
        session.close()


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "verify":
        verify_data()
    elif len(sys.argv) > 1 and sys.argv[1] == "daily":
        run_daily_update()
    else:
        # Default: full historical load
        run_full_pipeline(historical=True)
        verify_data()
