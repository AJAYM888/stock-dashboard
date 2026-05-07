# signal_processor.py — run this to generate signal bundles

from signals.bundle import build_bundle
from config import WATCHLIST

if __name__ == "__main__":
    for symbol in WATCHLIST:
        bundle = build_bundle(symbol)