from sqlalchemy.orm import Session
from app.agents.base import AgentResult
from app.models.entities import NewsArticle, Stock
from app.services.embedding_service import compute_content_hash, compute_text_embedding
from app.services.news_providers.news_service import fetch_company_news


def run_news_research_agent(db: Session, symbol: str, company_name: str, sector_name: str) -> AgentResult:
    live_items = fetch_company_news(symbol, company_name, limit=10)
    articles_payload = []

    if live_items:
        for item in live_items:
            existing = db.query(NewsArticle).filter(NewsArticle.url == item.url).first()
            if not existing:
                art = NewsArticle(
                    url=item.url,
                    content_hash=item.content_hash or compute_content_hash(item.headline, item.summary),
                    headline=item.headline[:490],
                    summary=item.summary,
                    publisher=item.publisher[:140],
                    published_at=item.published_at,
                    related_symbol=symbol,
                    sector_name=sector_name,
                    category=item.category,
                    relevance_score=item.relevance_score,
                    is_full_text_available=item.is_full_text_available,
                    is_demo_data=item.is_demo_data,
                    embedding=item.embedding or compute_text_embedding(f"{item.headline}. {item.summary}"),
                )
                db.add(art)
                db.flush()
                article_id = art.id
            else:
                article_id = existing.id

            articles_payload.append({
                "id": article_id,
                "headline": item.headline,
                "summary": item.summary,
                "publisher": item.publisher,
                "published_at": item.published_at.isoformat(),
                "url": item.url,
                "category": item.category,
                "relevance_score": item.relevance_score,
                "is_full_text_available": item.is_full_text_available,
                "is_demo_data": item.is_demo_data,
            })
        db.commit()
        freshness = "live"
    else:
        db_articles = (
            db.query(NewsArticle)
            .filter((NewsArticle.related_symbol == symbol) | (NewsArticle.sector_name == sector_name))
            .order_by(NewsArticle.published_at.desc())
            .limit(8)
            .all()
        )
        for art in db_articles:
            articles_payload.append({
                "id": art.id,
                "headline": art.headline,
                "summary": art.summary or "",
                "publisher": art.publisher,
                "published_at": art.published_at.isoformat(),
                "url": art.url,
                "category": art.category,
                "relevance_score": art.relevance_score,
                "is_full_text_available": art.is_full_text_available,
                "is_demo_data": art.is_demo_data,
            })
        freshness = "demo" if any(a["is_demo_data"] for a in articles_payload) else "historical"

    if not articles_payload:
        return AgentResult(
            agent_key="news_research",
            agent_name="News Research Agent",
            status="Completed",
            confidence_score=0.45,
            data_freshness="unavailable",
            summary=f"No recent company-specific news items found for {company_name} ({symbol}).",
            payload={"articles": [], "count": 0, "freshness": "unavailable"},
            evidence=[],
        )

    categories = {}
    for a in articles_payload:
        categories[a["category"]] = categories.get(a["category"], 0) + 1

    summary = f"Collected {len(articles_payload)} deduplicated news articles for {symbol} ({freshness} sources)."

    return AgentResult(
        agent_key="news_research",
        agent_name="News Research Agent",
        status="Completed",
        confidence_score=0.88 if freshness == "live" else 0.62,
        data_freshness=freshness,
        summary=summary,
        payload={
            "articles": articles_payload,
            "count": len(articles_payload),
            "category_breakdown": categories,
            "freshness": freshness,
        },
    )
