# reasoning/state.py
# LangGraph state — passed between every agent node

from typing import TypedDict


class ReasoningState(TypedDict):
    # Input
    symbol:       str
    horizon:      str
    bundle_data:  dict        # serialized SignalBundle

    # Each agent writes to its own field
    technical_analysis:   str
    fundamental_analysis: str
    macro_analysis:       str
    historical_analysis:  str

    # Synthesis
    bull_case:  str
    bear_case:  str

    # Final output
    decision_brief: str
    price_targets:  dict     # entry, stop_loss, target1, target2, risk_reward