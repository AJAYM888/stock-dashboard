# ─────────────────────────────────────────────
#  config.py — edit this file to customise
# ─────────────────────────────────────────────

# Your watchlist — any NSE symbol
WATCHLIST = ["MCX", "KAYNES"]

# How many years of history to fetch on first run
HISTORICAL_YEARS = 5

# Where the SQLite database lives
DB_PATH = "stock_system.db"

# Scheduler — pulls data daily after market close (IST)
SCHEDULE_HOUR   = 18
SCHEDULE_MINUTE = 30

# ── NSE session headers ───────────────────────
# NSE needs a browser-like session to serve API responses.
# We hit the homepage first to get cookies, then use them.
NSE_HEADERS = {
    "User-Agent":      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept":          "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Referer":         "https://www.nseindia.com/",
    "Connection":      "keep-alive",
    "DNT":             "1",
}

# ── Macro symbols (via yfinance) ──────────────
MACRO_SYMBOLS = {
    "nifty50":   "^NSEI",
    "india_vix": "^INDIAVIX",
    "crude_oil": "CL=F",
    "gold":      "GC=F",
    "dxy":       "DX-Y.NYB",
    "us10y":     "^TNX",
    "silver":    "SI=F",
}

# ── News RSS feeds ────────────────────────────
NEWS_FEEDS = [
    {
        "name":   "Economic Times Markets",
        "url":    "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    },
    {
        "name":   "LiveMint Markets",
        "url":    "https://www.livemint.com/rss/markets",
    },
    {
        "name":   "Hindu BusinessLine",
        "url":    "https://www.thehindubusinessline.com/markets/?service=rss",
    },
    {
        "name":   "MoneyControl",
        "url":    "https://www.moneycontrol.com/rss/marketreports.xml",
    },
]
