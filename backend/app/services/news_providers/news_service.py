from dataclasses import dataclass
from datetime import datetime, timezone
import logging
from typing import List, Optional
from urllib.parse import quote_plus
import feedparser
import httpx
import yfinance as yf
from app.core.cache import cache_client
from app.core.config import get_settings
from app.services.embedding_service import compute_content_hash, compute_text_embedding, cosine_similarity

logger = logging.getLogger("stockpulse.news")
settings = get_settings()


@dataclass
class FetchedNewsItem:
    headline: str
    summary: str
    publisher: str
    published_at: datetime
    url: str
    related_symbol: Optional[str]
    category: str
    relevance_score: float
    is_full_text_available: bool
    is_demo_data: bool = False
    embedding: Optional[List[float]] = None
    content_hash: str = ""


def _parse_dt(val: Optional[str]) -> datetime:
    if not val:
        return datetime.now(timezone.utc)
    try:
        from email.utils import parsedate_to_datetime
        dt = parsedate_to_datetime(val)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        try:
            dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except Exception:
            return datetime.now(timezone.utc)


def deduplicate_news_items(items: List[FetchedNewsItem], similarity_threshold: float = 0.85) -> List[FetchedNewsItem]:
    """Deduplicate articles by canonical URL, content hash, and embedding cosine similarity."""
    unique: List[FetchedNewsItem] = []
    seen_urls = set()
    seen_hashes = set()

    for item in items:
        norm_url = item.url.split("?")[0].rstrip("/").lower()
        if norm_url in seen_urls:
            continue
        if not item.content_hash:
            item.content_hash = compute_content_hash(item.headline, item.summary)
        if item.content_hash in seen_hashes:
            continue
        if item.embedding is None:
            item.embedding = compute_text_embedding(f"{item.headline}. {item.summary}")

        is_near_dup = False
        for existing in unique:
            if existing.embedding and cosine_similarity(item.embedding, existing.embedding) >= similarity_threshold:
                is_near_dup = True
                break
        if is_near_dup:
            continue

        seen_urls.add(norm_url)
        seen_hashes.add(item.content_hash)
        unique.append(item)

    return unique


def _categorize_headline(headline: str) -> str:
    h = headline.lower()
    if any(k in h for k in ("quarter", "q1", "q2", "q3", "q4", "earnings", "profit", "revenue", "results")):
        return "earnings"
    if any(k in h for k in ("merger", "acquire", "acquisition", "stake", "deal", "buyout")):
        return "m_and_a"
    if any(k in h for k in ("rbi", "sebi", "fed", "tariff", "policy", "regulation", "government", "court", "lawsuit")):
        return "regulatory_policy"
    if any(k in h for k in ("launch", "partnership", "contract", "order", "approval")):
        return "corporate_action"
    if any(k in h for k in ("ceo", "cfo", "board", "resign", "appoint")):
        return "management"
    return "market_news"


def fetch_company_news(symbol: str, company_name: str, limit: int = 12) -> List[FetchedNewsItem]:
    if settings.DATA_MODE == "demo":
        return []

    cache_key = f"news:{symbol}"
    cached = cache_client.get_json(cache_key)
    if cached:
        return [
            FetchedNewsItem(
                **{
                    **item,
                    "published_at": datetime.fromisoformat(item["published_at"]),
                }
            )
            for item in cached
        ]

    collected: List[FetchedNewsItem] = []

    # 1. Yahoo Finance Ticker News
    try:
        ticker = yf.Ticker(symbol)
        raw_news = ticker.news or []
        for entry in raw_news[:limit]:
            content = entry.get("content") if isinstance(entry, dict) and "content" in entry else entry
            if not isinstance(content, dict):
                continue
            title = content.get("title") or entry.get("title")
            if not title:
                continue
            link = (
                (content.get("canonicalUrl") or {}).get("url")
                or (content.get("clickThroughUrl") or {}).get("url")
                or entry.get("link")
                or ""
            )
            if not link:
                continue
            publisher = (content.get("provider") or {}).get("displayName") or entry.get("publisher") or "Yahoo Finance"
            pub_date_raw = content.get("pubDate") or entry.get("providerPublishTime")
            if isinstance(pub_date_raw, (int, float)):
                pub_dt = datetime.fromtimestamp(pub_date_raw, tz=timezone.utc)
            else:
                pub_dt = _parse_dt(str(pub_date_raw) if pub_date_raw else None)
            summary = content.get("summary") or content.get("description") or ""
            collected.append(
                FetchedNewsItem(
                    headline=title.strip(),
                    summary=summary.strip(),
                    publisher=str(publisher),
                    published_at=pub_dt,
                    url=str(link),
                    related_symbol=symbol,
                    category=_categorize_headline(title),
                    relevance_score=0.88,
                    is_full_text_available=bool(summary and len(summary) > 120),
                )
            )
    except Exception as exc:
        logger.warning("yfinance news fetch error for %s: %s", symbol, exc)

    # 2. Public Google News Finance RSS feed (no API key required)
    try:
        clean_name = company_name.replace("Limited", "").replace("Inc.", "").strip()
        q = quote_plus(f"{clean_name} stock OR share")
        rss_url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
        with httpx.Client(timeout=6.0, follow_redirects=True) as client:
            resp = client.get(rss_url)
            if resp.status_code == 200:
                feed = feedparser.parse(resp.text)
                for entry in feed.entries[:limit]:
                    title = getattr(entry, "title", "").strip()
                    link = getattr(entry, "link", "").strip()
                    if not title or not link:
                        continue
                    source_obj = getattr(entry, "source", None)
                    pub_name = getattr(source_obj, "title", None) or "Google News RSS"
                    pub_dt = _parse_dt(getattr(entry, "published", None))
                    summary_raw = getattr(entry, "summary", "")
                    collected.append(
                        FetchedNewsItem(
                            headline=title,
                            summary=summary_raw[:400] if summary_raw else "",
                            publisher=str(pub_name),
                            published_at=pub_dt,
                            url=link,
                            related_symbol=symbol,
                            category=_categorize_headline(title),
                            relevance_score=0.78,
                            is_full_text_available=False,
                        )
                    )
    except Exception as exc:
        logger.warning("Google News RSS fetch failed for %s: %s", symbol, exc)

    # 3. Optional NewsAPI
    if settings.NEWSAPI_KEY:
        try:
            q = company_name.split()[0]
            with httpx.Client(timeout=6.0) as client:
                resp = client.get(
                    "https://newsapi.org/v2/everything",
                    params={"q": q, "language": "en", "sortBy": "publishedAt", "pageSize": 8, "apiKey": settings.NEWSAPI_KEY},
                )
                if resp.status_code == 200:
                    for art in resp.json().get("articles", []):
                        if not art.get("title") or not art.get("url"):
                            continue
                        collected.append(
                            FetchedNewsItem(
                                headline=art["title"],
                                summary=art.get("description") or "",
                                publisher=(art.get("source") or {}).get("name") or "NewsAPI",
                                published_at=_parse_dt(art.get("publishedAt")),
                                url=art["url"],
                                related_symbol=symbol,
                                category=_categorize_headline(art["title"]),
                                relevance_score=0.85,
                                is_full_text_available=bool(art.get("content")),
                            )
                        )
        except Exception as exc:
            logger.warning("NewsAPI fetch failed: %s", exc)

    # 4. Optional GNews
    if settings.GNEWS_API_KEY:
        try:
            q = company_name.split()[0]
            with httpx.Client(timeout=6.0) as client:
                resp = client.get(
                    "https://gnews.io/api/v4/search",
                    params={"q": q, "lang": "en", "max": 8, "apikey": settings.GNEWS_API_KEY},
                )
                if resp.status_code == 200:
                    for art in resp.json().get("articles", []):
                        if not art.get("title") or not art.get("url"):
                            continue
                        collected.append(
                            FetchedNewsItem(
                                headline=art["title"],
                                summary=art.get("description") or "",
                                publisher=(art.get("source") or {}).get("name") or "GNews",
                                published_at=_parse_dt(art.get("publishedAt")),
                                url=art["url"],
                                related_symbol=symbol,
                                category=_categorize_headline(art["title"]),
                                relevance_score=0.84,
                                is_full_text_available=bool(art.get("content")),
                            )
                        )
        except Exception as exc:
            logger.warning("GNews fetch failed: %s", exc)

    deduped = deduplicate_news_items(collected)[:limit]
    if deduped:
        cache_client.set_json(
            cache_key,
            [{**item.__dict__, "published_at": item.published_at.isoformat()} for item in deduped],
            ttl_seconds=300,
        )
    return deduped
