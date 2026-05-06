# ─────────────────────────────────────────────
#  collectors/news.py
#  Fetches news from RSS feeds.
#  Tags articles by stock symbol.
#  Scores sentiment using TextBlob.
# ─────────────────────────────────────────────

import feedparser
from datetime import date, datetime
from textblob import TextBlob
from database import get_session, NewsItem
from config import NEWS_FEEDS, WATCHLIST


def _score_sentiment(text: str) -> float:
    """
    Returns a sentiment score between -1.0 (very negative) and +1.0 (very positive).
    TextBlob uses a lexicon-based approach — fast, no model needed.
    """
    if not text:
        return 0.0
    blob = TextBlob(text)
    return round(blob.sentiment.polarity, 3)


def _detect_symbol(text: str, watchlist: list[str]) -> str | None:
    """
    Check if the article mentions any stock in our watchlist.
    Returns the first matched symbol, or None for a market-wide article.
    """
    text_upper = text.upper()
    for symbol in watchlist:
        if symbol.upper() in text_upper:
            return symbol
    return None


def _parse_date(entry) -> date:
    """Extract and normalise date from an RSS entry."""
    for attr in ("published_parsed", "updated_parsed"):
        parsed = getattr(entry, attr, None)
        if parsed:
            try:
                return datetime(*parsed[:6]).date()
            except Exception:
                pass
    return date.today()


def collect_news(watchlist: list[str] = None):
    """
    Fetch all configured RSS feeds.
    Tag each article with a stock symbol if it mentions one.
    Score sentiment. Store in DB (deduplicates by headline).
    """
    watchlist = watchlist or WATCHLIST
    print(f"[News] Fetching RSS feeds for: {watchlist}...")

    session = get_session()
    total_saved = 0

    try:
        for feed_cfg in NEWS_FEEDS:
            name = feed_cfg["name"]
            url  = feed_cfg["url"]
            print(f"[News]   {name}...")

            try:
                feed = feedparser.parse(url)
            except Exception as e:
                print(f"[News]   Error parsing {name}: {e}")
                continue

            saved = 0
            for entry in feed.entries:
                headline = getattr(entry, "title", "").strip()
                if not headline:
                    continue

                # Dedup by headline text
                existing = session.query(NewsItem).filter_by(headline=headline).first()
                if existing:
                    continue

                summary   = getattr(entry, "summary", "") or ""
                full_text = f"{headline}. {summary}"
                link      = getattr(entry, "link", "")
                pub_date  = _parse_date(entry)
                symbol    = _detect_symbol(full_text, watchlist)
                sentiment = _score_sentiment(full_text)

                item = NewsItem(
                    date      = pub_date,
                    symbol    = symbol,
                    headline  = headline,
                    source    = name,
                    sentiment = sentiment,
                    url       = link,
                )
                session.add(item)
                saved += 1

            session.commit()
            total_saved += saved
            print(f"[News]   {name} — {saved} new articles")

    except Exception as e:
        session.rollback()
        print(f"[News] DB error: {e}")
    finally:
        session.close()

    print(f"[News] Total: {total_saved} new articles saved")


def get_recent_sentiment(session, symbol: str, days: int = 7) -> dict:
    """
    Helper for signal processing layer.
    Returns sentiment summary for a symbol over the last N days.
    """
    from datetime import timedelta
    cutoff = date.today() - timedelta(days=days)

    articles = (
        session.query(NewsItem)
        .filter(
            NewsItem.symbol == symbol,
            NewsItem.date >= cutoff
        )
        .order_by(NewsItem.date.desc())
        .all()
    )

    if not articles:
        return {"count": 0, "avg_sentiment": 0.0, "positive": 0, "negative": 0}

    sentiments = [a.sentiment for a in articles]
    positive = sum(1 for s in sentiments if s > 0.1)
    negative = sum(1 for s in sentiments if s < -0.1)

    return {
        "count":         len(articles),
        "avg_sentiment": round(sum(sentiments) / len(sentiments), 3),
        "positive":      positive,
        "negative":      negative,
        "latest":        articles[0].headline if articles else "",
    }
