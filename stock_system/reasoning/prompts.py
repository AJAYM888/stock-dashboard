# reasoning/prompts.py
# All LLM prompts — kept here so they're easy to tune

SYSTEM_PROMPT = """You are a senior equity research analyst at a top Indian 
brokerage with 15 years of experience covering NSE-listed stocks. 
You specialise in combining technical analysis with fundamental and 
macro context to make precise, actionable investment decisions.
Be direct, specific, and avoid generic advice. Use Indian market 
context — NSE, BSE, SEBI, FII/DII, India VIX, MCX volumes etc.
Always respond in plain text — no markdown, no bullet symbols."""


def technical_prompt(d: dict) -> str:
    t = d.get("technical", {})
    return f"""Analyse the technical picture for {d['symbol']} as of {d['as_of']}.

Data:
Close: ₹{t.get('close')}
RSI-14: {t.get('rsi_14')} → {t.get('rsi_signal')}
MACD: line={t.get('macd_line')}, histogram={t.get('macd_histogram')} → {t.get('macd_signal')}
ADX: {t.get('adx')} → trend strength: {t.get('trend_signal')}
EMA20: ₹{t.get('ema_20')}  EMA50: ₹{t.get('ema_50')}  EMA200: ₹{t.get('ema_200')}
Bollinger: upper ₹{t.get('bb_upper')} / lower ₹{t.get('bb_lower')} / position {t.get('bb_position')}
Stochastic K: {t.get('stoch_k')}  D: {t.get('stoch_d')}
ATR-14: ₹{t.get('atr_14')}
Pivots: S1 ₹{t.get('s1')}  S2 ₹{t.get('s2')}  S3 ₹{t.get('s3')}
        R1 ₹{t.get('r1')}  R2 ₹{t.get('r2')}  R3 ₹{t.get('r3')}
52W High: ₹{t.get('high_52w')} ({t.get('pct_from_52w_high')}% away)
52W Low:  ₹{t.get('low_52w')} ({t.get('pct_from_52w_low')}% away)
Delivery %: {t.get('delivery_pct')}
Technical score: {t.get('overall_score')} / 100

Write a focused 3-4 sentence technical analysis. Cover:
1. Overall trend and momentum state
2. Key support and resistance levels right now
3. Any divergences or warnings (RSI, MACD, volume)
4. What the technicals suggest for the next 2-4 weeks
Be specific with price levels."""


def fundamental_prompt(d: dict) -> str:
    f = d.get("fundamental", {})
    return f"""Analyse the fundamental picture for {d['symbol']}.

Data:
PE: {f.get('pe')}
PB: {f.get('pb')}
ROE: {f.get('roe')}
EV/EBITDA: {f.get('ev_ebitda')}
Market Cap: ₹{f.get('market_cap')} crores
PE vs 3Y average: {f.get('pe_vs_avg_pct')}% premium/discount
PAT growth YoY: {f.get('pat_growth_yoy')}%
Revenue growth YoY: {f.get('rev_growth_yoy')}%
EBITDA margin: {f.get('ebitda_margin')}%
Last quarter: {f.get('last_quarter')}
Consecutive growth quarters: {f.get('quarters_of_growth')}
EPS trend: {f.get('eps_trend')}
Valuation signal: {f.get('valuation_signal')}
Growth signal: {f.get('growth_signal')}
Fundamental score: {f.get('overall_score')} / 100

Write a focused 3-4 sentence fundamental analysis. Cover:
1. Valuation — is it cheap, fair, or expensive vs history?
2. Earnings quality and growth trajectory
3. Any red flags or strengths in the numbers
4. What fundamentals suggest for medium-term investors
Be specific. If data is limited, say so and focus on what is available."""


def macro_prompt(d: dict) -> str:
    m = d.get("macro", {})
    sym = d['symbol']
    return f"""Analyse the macro environment for {sym} as of {d['as_of']}.

Data:
India VIX: {m.get('india_vix')} → regime: {m.get('vix_regime')}
Nifty 50 trend: {m.get('nifty_trend')}
Nifty 1M return: {m.get('nifty_1m_ret')}%
FII net 7 days: ₹{m.get('fii_net_7d')} crores → {m.get('fii_trend')}
FII net 30 days: ₹{m.get('fii_net_30d')} crores
Crude oil 1M return: {m.get('crude_1m_ret')}%
Gold 1M return: {m.get('gold_1m_ret')}%
DXY (Dollar index): {m.get('dxy_value')}
Market regime: {m.get('market_regime')}
Macro score: {m.get('overall_score')} / 100

Special note: {sym} is an exchange stock — higher commodity volatility 
(gold, crude, silver) drives more trading volumes on MCX → directly 
boosts MCX revenue. Factor this in for MCX-specific analysis.

Write a focused 3-4 sentence macro analysis. Cover:
1. Broad market risk appetite right now
2. FII flow implications
3. Commodity market angle specifically for {sym}
4. Key macro risk or tailwind to watch"""


def historical_prompt(d: dict) -> str:
    h = d.get("historical", {})
    sym = d['symbol']
    matches = h.get("current_matches", [])

    match_text = ""
    for i, m in enumerate(matches[:3]):
        match_text += f"""
Match {i+1}: {m.get('period')} (similarity {m.get('similarity', 0)*100:.0f}%)
  What happened: {m.get('move', {}).get('direction')} of {m.get('move', {}).get('magnitude')}%
  Cause: {m.get('move', {}).get('cause')} — {m.get('move', {}).get('cause_detail')}
  RSI at that time: {m.get('move', {}).get('rsi_at_start')}
  What followed: {m.get('what_followed')}"""

    return f"""Analyse historical patterns for {sym}.

5-Year move statistics:
Total significant moves: {h.get('total_moves', len(h.get('moves', [])))}
Rallies: {h.get('rally_count')} — avg +{h.get('avg_rally_pct')}% over {h.get('avg_rally_days')} days
Corrections: {h.get('correction_count')} — avg {h.get('avg_correction_pct')}% over {h.get('avg_correction_days')} days
Max rally: +{h.get('max_rally_pct')}%
Max correction: {h.get('max_correction_pct')}%

Current setup matched against history:{match_text}

Write a focused 3-4 sentence historical analysis. Cover:
1. What the historical pattern matches suggest about next 20-30 days
2. Base rate — what percentage of similar setups led to rallies vs corrections
3. The stock's typical behaviour around this time of year or at this price level
4. One specific historical episode most relevant to today's decision"""


def synthesis_prompt(symbol: str, horizon: str,
                     tech: str, fund: str, macro: str, hist: str) -> str:
    return f"""You have four separate analyses for {symbol} (horizon: {horizon}):

TECHNICAL ANALYSIS:
{tech}

FUNDAMENTAL ANALYSIS:
{fund}

MACRO ANALYSIS:
{macro}

HISTORICAL ANALYSIS:
{hist}

Now write two things:

BULL CASE (2-3 sentences):
The strongest argument FOR holding or buying {symbol} right now.
Be specific — cite actual numbers, price levels, catalysts.

BEAR CASE (2-3 sentences):
The strongest argument AGAINST or for reducing {symbol} right now.
Be specific — cite actual risks, price levels, scenarios.

Format exactly as:
BULL CASE:
[your text]

BEAR CASE:
[your text]"""


def decision_prompt(symbol: str, horizon: str, score: float, rec: str,
                    weights: dict, context: str,
                    bull: str, bear: str,
                    tech_data: dict, hist_data: dict) -> str:

    t = tech_data
    return f"""You are writing a final investment decision brief for {symbol}.

SYSTEM ASSESSMENT:
Overall score: {score:+.1f}/100
Recommendation: {rec}
Context that drove this: {context}
Weights used: Technical {weights.get('technical',0):.0%} / Fundamental {weights.get('fundamental',0):.0%} / Macro {weights.get('macro',0):.0%} / Historical {weights.get('historical',0):.0%}

BULL CASE: {bull}
BEAR CASE: {bear}

CURRENT LEVELS:
Close: ₹{t.get('close')}
S1: ₹{t.get('s1')}  S2: ₹{t.get('s2')}  S3: ₹{t.get('s3')}
R1: ₹{t.get('r1')}  R2: ₹{t.get('r2')}  R3: ₹{t.get('r3')}
52W High: ₹{t.get('high_52w')}  52W Low: ₹{t.get('low_52w')}
ATR-14: ₹{t.get('atr_14')} (daily range expectation)
Historical avg rally: +{hist_data.get('avg_rally_pct')}% / Historical avg correction: {hist_data.get('avg_correction_pct')}%

Write a complete, actionable decision brief with these sections:

SITUATION SUMMARY (2 sentences):
What is the key situation facing an investor in {symbol} right now.

RECOMMENDATION:
State: [BUY / ADD / HOLD / REDUCE / SELL] — one word, then one sentence why.

ACTION PLAN:
For existing holders: specific action (hold all / book partial X% / exit)
Entry zone: specific price range to buy/add (if applicable)
Stop loss: specific price level and why
Target 1: specific price (conservative — next resistance)
Target 2: specific price (optimistic — if thesis plays out)
Time frame: expected duration for this trade/investment

RISK/REWARD:
Upside to Target 1: X%
Downside to Stop Loss: X%
Risk/Reward ratio: X:1
Verdict: favourable / unfavourable / neutral

KEY TRIGGER TO WATCH:
One specific event or price level that would change this view completely.

Be precise with all numbers. Use Indian market context."""