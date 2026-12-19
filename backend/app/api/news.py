from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.agents.sentiment_agent import classify_text_sentiment
from app.database.session import get_db
from app.models.entities import MacroeconomicEvent, NewsArticle, NewsSentiment
from app.services.embedding_service import compute_content_hash, compute_text_embedding
from app.services.macro_providers.macro_service import fetch_live_macro_snapshot
from app.services.news_providers.news_service import fetch_company_news

router = APIRouter(tags=["News & Macro"])


@router.get("/news")
def list_news(
    symbol: str = Query(default=""),
    sector: str = Query(default=""),
    sentiment: str = Query(default=""),
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    if refresh and symbol:
        items = fetch_company_news(symbol.upper(), symbol.upper(), limit=10)
        for item in items:
            if not db.query(NewsArticle).filter(NewsArticle.url == item.url).first():
                art = NewsArticle(
                    url=item.url,
                    content_hash=item.content_hash or compute_content_hash(item.headline, item.summary),
                    headline=item.headline[:490],
                    summary=item.summary,
                    publisher=item.publisher[:140],
                    published_at=item.published_at,
                    related_symbol=symbol.upper(),
                    sector_name=sector or "Equities",
                    category=item.category,
                    relevance_score=item.relevance_score,
                    is_full_text_available=item.is_full_text_available,
                    is_demo_data=item.is_demo_data,
                    embedding=item.embedding or compute_text_embedding(item.headline),
                )
                db.add(art)
                db.flush()
                s = classify_text_sentiment(item.headline, item.summary, item.is_full_text_available)
                db.add(NewsSentiment(article_id=art.id, **s, analyzer_method="vader+financial_lexicon"))
        db.commit()

    q = db.query(NewsArticle, NewsSentiment).outerjoin(NewsSentiment, NewsArticle.id == NewsSentiment.article_id)
    if symbol:
        q = q.filter(NewsArticle.related_symbol.ilike(f"%{symbol.strip()}%"))
    if sector:
        q = q.filter(NewsArticle.sector_name.ilike(f"%{sector.strip()}%"))
    if sentiment:
        q = q.filter(NewsSentiment.classification == sentiment)

    rows = q.order_by(NewsArticle.published_at.desc()).limit(50).all()

    dist = {"Very Positive": 0, "Positive": 0, "Neutral": 0, "Negative": 0, "Very Negative": 0}
    articles = []
    for art, sent in rows:
        if sent and sent.classification in dist:
            dist[sent.classification] += 1
        articles.append({
            "id": art.id,
            "headline": art.headline,
            "summary": art.summary,
            "publisher": art.publisher,
            "published_at": art.published_at.isoformat(),
            "url": art.url,
            "related_symbol": art.related_symbol,
            "sector_name": art.sector_name,
            "category": art.category,
            "relevance_score": art.relevance_score,
            "is_demo_data": art.is_demo_data,
            "sentiment": {
                "classification": sent.classification,
                "score": sent.sentiment_score,
                "confidence": sent.confidence_score,
                "scope": sent.scope,
                "short_term_impact": sent.short_term_impact,
                "long_term_impact": sent.long_term_impact,
                "explanation": sent.explanation,
            } if sent else None,
        })

    return {"articles": articles, "sentiment_distribution": dist}


@router.get("/macro")
def get_macro_overview(db: Session = Depends(get_db)):
    live = fetch_live_macro_snapshot()
    events = db.query(MacroeconomicEvent).order_by(MacroeconomicEvent.event_date.desc()).limit(10).all()
    return {
        "live_indicators": live,
        "events": [
            {
                "id": e.id,
                "title": e.title,
                "category": e.category,
                "region": e.region,
                "indicator_value": e.indicator_value,
                "impact_direction": e.impact_direction,
                "summary": e.summary,
                "source": e.source,
                "source_url": e.source_url,
                "event_date": e.event_date.isoformat(),
                "is_demo_data": e.is_demo_data,
            }
            for e in events
        ],
    }
