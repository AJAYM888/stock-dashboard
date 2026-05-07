# ─────────────────────────────────────────────
#  collectors/derivatives.py
#  Fetches option chain data from NSE.
#  Computes: PCR, max pain, ATM IV, OI buildup.
# ─────────────────────────────────────────────

from datetime import date, datetime
from database import get_session, DerivativesSnapshot, FIIDIIFlow, upsert
from collectors.nse_session import nse


def _compute_max_pain(strikes: list[dict]) -> float | None:
    """
    Max pain = the strike price at which option writers (sellers)
    lose the least money on expiry.
    For each strike, compute total pain = sum of (intrinsic value × OI) for all other strikes.
    The minimum total pain strike is max pain.
    """
    if not strikes:
        return None

    all_strikes = sorted(set(s["strike"] for s in strikes))
    min_pain = float("inf")
    max_pain_strike = None

    for candidate in all_strikes:
        pain = 0.0
        for s in strikes:
            strike = s["strike"]
            ce_oi  = s.get("ce_oi", 0) or 0
            pe_oi  = s.get("pe_oi", 0) or 0
            # CE pain: calls expire worthless if candidate > strike
            if candidate > strike:
                pain += (candidate - strike) * ce_oi
            # PE pain: puts expire worthless if candidate < strike
            if candidate < strike:
                pain += (strike - candidate) * pe_oi

        if pain < min_pain:
            min_pain = pain
            max_pain_strike = candidate

    return max_pain_strike


def collect_derivatives(symbol: str):
    """
    Fetch NSE option chain for the symbol.
    Computes and stores: PCR, max pain, total OI, ATM IV.
    """
    print(f"[Derivatives] Fetching option chain for {symbol}...")

    data = nse.get(
        "/api/option-chain-equities",
        params={"symbol": symbol}
    )

    if not data or "records" not in data:
        print(f"[Derivatives] No option chain data for {symbol}")
        return

    records   = data["records"]
    chain_data = records.get("data", [])
    expiry_dates = records.get("expiryDates", [])

    if not chain_data:
        print(f"[Derivatives] Empty option chain for {symbol}")
        return

    # ── Identify nearest expiry ───────────────
    nearest_expiry = None
    if expiry_dates:
        for exp_str in expiry_dates:
            for fmt in ("%d-%b-%Y", "%d-%m-%Y"):
                try:
                    exp_dt = datetime.strptime(exp_str.strip(), fmt).date()
                    if exp_dt >= date.today():
                        nearest_expiry = exp_dt
                        break
                except ValueError:
                    continue
            if nearest_expiry:
                break

    # ── Parse strikes ─────────────────────────
    total_ce_oi = 0.0
    total_pe_oi = 0.0
    strikes = []
    spot_price = records.get("underlyingValue")

    for item in chain_data:
        strike = item.get("strikePrice")
        if strike is None:
            continue

        ce_oi = pe_oi = 0
        atm_iv = None

        if "CE" in item:
            ce_oi = item["CE"].get("openInterest", 0) or 0
            total_ce_oi += ce_oi
            # ATM IV — pick the strike closest to spot
            if spot_price and abs(strike - spot_price) < 50:
                atm_iv = item["CE"].get("impliedVolatility")

        if "PE" in item:
            pe_oi = item["PE"].get("openInterest", 0) or 0
            total_pe_oi += pe_oi

        strikes.append({
            "strike": strike,
            "ce_oi":  ce_oi,
            "pe_oi":  pe_oi,
        })

    # ── Compute aggregates ────────────────────
    pcr = round(total_pe_oi / total_ce_oi, 3) if total_ce_oi > 0 else None
    max_pain = _compute_max_pain(strikes)

    # ATM IV — find it from the strike nearest to spot
    atm_iv = None
    if spot_price:
        closest = min(chain_data, key=lambda x: abs((x.get("strikePrice") or 0) - spot_price))
        if "CE" in closest:
            atm_iv = closest["CE"].get("impliedVolatility")

    print(f"[Derivatives] {symbol} — PCR: {pcr}, Max pain: {max_pain}, "
          f"CE OI: {total_ce_oi:,.0f}, PE OI: {total_pe_oi:,.0f}, ATM IV: {atm_iv}%")

    # ── Save to DB ────────────────────────────
    session = get_session()
    try:
        upsert(session, DerivativesSnapshot,
               {"symbol": symbol, "date": date.today()},
               {
                   "pcr":            pcr,
                   "max_pain":       max_pain,
                   "total_ce_oi":    total_ce_oi,
                   "total_pe_oi":    total_pe_oi,
                   "atm_iv":         atm_iv,
                   "nearest_expiry": nearest_expiry,
               })
        session.commit()
        print(f"[Derivatives] {symbol} derivatives snapshot saved")

    except Exception as e:
        session.rollback()
        print(f"[Derivatives] DB error for {symbol}: {e}")
    finally:
        session.close()

def collect_fii_dii():
    print("[FII/DII] Fetching daily flows...")
    try:
        from nsepython import fii_dii_data
        data = fii_dii_data()
    except Exception:
        data = nse.get("/api/fiidiiTradeReact")

    if not data or not isinstance(data, list):
        print("[FII/DII] No flow data received")
        return

    session = get_session()
    saved = 0
    try:
        for item in data:
            date_str = item.get("date")
            if not date_str:
                continue
            flow_date = None
            for fmt in ("%d-%b-%Y", "%d-%m-%Y", "%Y-%m-%d"):
                try:
                    from datetime import datetime
                    flow_date = datetime.strptime(date_str.strip(), fmt).date()
                    break
                except ValueError:
                    continue
            if not flow_date:
                continue
            category = item.get("category", "").strip().upper()
            if category not in ("FII", "DII", "FPI"):
                continue
            buy_val  = _safe_float(item.get("buyValue"))
            sell_val = _safe_float(item.get("sellValue"))
            net_val  = _safe_float(item.get("netValue"))
            if net_val is None and buy_val and sell_val:
                net_val = buy_val - sell_val
            upsert(session, FIIDIIFlow,
                   {"date": flow_date, "category": category},
                   {"buy_value": buy_val, "sell_value": sell_val, "net_value": net_val})
            saved += 1
        session.commit()
        print(f"[FII/DII] {saved} flow records saved")
    except Exception as e:
        session.rollback()
        print(f"[FII/DII] DB error: {e}")
    finally:
        session.close()


def _safe_float(val) -> float | None:
    if val is None:
        return None
    try:
        return float(str(val).replace(",", "").strip())
    except (ValueError, TypeError):
        return None
