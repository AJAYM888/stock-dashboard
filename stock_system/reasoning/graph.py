# reasoning/graph.py
# LangGraph multi-agent reasoning pipeline

import os
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage

from reasoning.state   import ReasoningState
from reasoning.prompts import (
    SYSTEM_PROMPT, technical_prompt, fundamental_prompt,
    macro_prompt, historical_prompt, synthesis_prompt, decision_prompt
)

load_dotenv()


def _get_llm():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY not found in .env file")
    return ChatGroq(
        model="llama-3.3-70b-versatile",   # ← changed from llama-3.1 to llama-3.3
        api_key=api_key,
        temperature=0.3,
        max_tokens=600,
    )


def _call(llm, user_prompt: str) -> str:
    """Single LLM call with system context."""
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=user_prompt),
    ]
    response = llm.invoke(messages)
    return response.content.strip()


# ── Agent nodes ───────────────────────────────────────────────────

def technical_agent(state: ReasoningState) -> ReasoningState:
    print("[Reasoning] Technical agent...")
    llm  = _get_llm()
    text = _call(llm, technical_prompt(state["bundle_data"]))
    return {**state, "technical_analysis": text}


def fundamental_agent(state: ReasoningState) -> ReasoningState:
    print("[Reasoning] Fundamental agent...")
    llm  = _get_llm()
    text = _call(llm, fundamental_prompt(state["bundle_data"]))
    return {**state, "fundamental_analysis": text}


def macro_agent(state: ReasoningState) -> ReasoningState:
    print("[Reasoning] Macro + historical agent...")
    llm   = _get_llm()
    macro = _call(llm, macro_prompt(state["bundle_data"]))
    hist  = _call(llm, historical_prompt(state["bundle_data"]))
    return {**state, "macro_analysis": macro, "historical_analysis": hist}


def synthesis_agent(state: ReasoningState) -> ReasoningState:
    print("[Reasoning] Synthesising bull/bear cases...")
    llm  = _get_llm()
    text = _call(llm, synthesis_prompt(
        symbol  = state["symbol"],
        horizon = state["horizon"],
        tech    = state["technical_analysis"],
        fund    = state["fundamental_analysis"],
        macro   = state["macro_analysis"],
        hist    = state["historical_analysis"],
    ))

    # Parse bull and bear from response
    bull = bear = ""
    if "BULL CASE:" in text and "BEAR CASE:" in text:
        parts = text.split("BEAR CASE:")
        bull  = parts[0].replace("BULL CASE:", "").strip()
        bear  = parts[1].strip()
    else:
        bull = text[:len(text)//2]
        bear = text[len(text)//2:]

    return {**state, "bull_case": bull, "bear_case": bear}


def decision_agent(state: ReasoningState) -> ReasoningState:
    print("[Reasoning] Generating decision brief...")
    llm = _get_llm()
    d   = state["bundle_data"]

    text = _call(llm, decision_prompt(
        symbol    = state["symbol"],
        horizon   = state["horizon"],
        score     = d.get("overall_score", 0),
        rec       = d.get("recommendation", "HOLD"),
        weights   = d.get("weights_used", {}),
        context   = d.get("context_summary", ""),
        bull      = state["bull_case"],
        bear      = state["bear_case"],
        tech_data = d.get("technical", {}),
        hist_data = d.get("historical", {}),
    ))

    # Parse price targets from the brief
    targets = _extract_targets(text, d.get("technical", {}))

    return {**state, "decision_brief": text, "price_targets": targets}


def _extract_targets(brief: str, tech: dict) -> dict:
    import re

    prices = []
    for match in re.finditer(r'[₹Rs\.]+\s*([\d,]{4,})', brief):
        try:
            val = float(match.group(1).replace(',', '').strip())
            if 100 < val < 100000:
                prices.append(val)
        except ValueError:
            continue

    cl     = tech.get('close', 0)
    s1     = tech.get('s1', 0)
    s2     = tech.get('s2', 0)
    r1     = tech.get('r1', 0)
    r2     = tech.get('r2', 0)
    r3     = tech.get('r3', 0)
    atr    = tech.get('atr_14', 0)
    h52w   = tech.get('high_52w', 0)

    # If price is above R1/R2, use R2/R3 and 52W high as targets instead
    t1 = r1 if r1 > cl else (r2 if r2 > cl else h52w)
    t2 = r2 if r2 > cl else (r3 if r3 > cl else round(h52w * 1.05, 2))

    # If both Rs are below price (already broken out), use 52W high and 5% above
    if t1 <= cl:
        t1 = h52w
    if t2 <= cl:
        t2 = round(h52w * 1.05, 2)

    stop = round(s2 - atr * 0.5, 2) if s2 and atr else round(s2, 2)

    targets = {
        "entry_zone_low":  round(s1, 2),
        "entry_zone_high": round(cl, 2),
        "stop_loss":       stop,
        "target_1":        round(t1, 2),
        "target_2":        round(t2, 2),
        "risk":            round((cl - stop) / cl * 100, 2) if cl and stop else None,
        "reward_t1":       round((t1 - cl)   / cl * 100, 2) if cl and t1 else None,
        "reward_t2":       round((t2 - cl)   / cl * 100, 2) if cl and t2 else None,
    }

    if targets["risk"] and targets["reward_t1"] and targets["risk"] > 0:
        targets["risk_reward_ratio"] = round(targets["reward_t1"] / targets["risk"], 2)

    return targets

# ── Build the graph ───────────────────────────────────────────────

def build_graph():
    graph = StateGraph(ReasoningState)

    # Add nodes
    graph.add_node("technical_agent",   technical_agent)
    graph.add_node("fundamental_agent", fundamental_agent)
    graph.add_node("macro_agent",       macro_agent)
    graph.add_node("synthesis_agent",   synthesis_agent)
    graph.add_node("decision_agent",    decision_agent)

    # Sequential flow
    # Technical → Fundamental → Macro (includes historical) → Synthesis → Decision
    graph.set_entry_point("technical_agent")
    graph.add_edge("technical_agent",   "fundamental_agent")
    graph.add_edge("fundamental_agent", "macro_agent")
    graph.add_edge("macro_agent",       "synthesis_agent")
    graph.add_edge("synthesis_agent",   "decision_agent")
    graph.add_edge("decision_agent",    END)

    return graph.compile()


# Singleton
_graph = None

def get_graph():
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph