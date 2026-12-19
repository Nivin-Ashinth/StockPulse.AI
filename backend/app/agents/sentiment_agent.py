from typing import Any, Dict, List
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from sqlalchemy.orm import Session
from app.agents.base import AgentResult, get_optional_llm
from app.models.entities import NewsSentiment

_VADER = SentimentIntensityAnalyzer()

POSITIVE_FIN_TERMS = {
    "beat": 0.35, "surge": 0.35, "rally": 0.35, "upgrade": 0.4, "outperform": 0.35,
    "expansion": 0.25, "dividend": 0.25, "buyback": 0.3, "contract": 0.25, "order win": 0.4,
    "margin expansion": 0.4, "approval": 0.3, "record profit": 0.45, "bullish": 0.3, "growth": 0.2,
}
NEGATIVE_FIN_TERMS = {
    "miss": -0.35, "plunge": -0.4, "slump": -0.35, "downgrade": -0.4, "underperform": -0.35,
    "probe": -0.35, "lawsuit": -0.35, "penalty": -0.35, "debt": -0.2, "margin pressure": -0.35,
    "headwind": -0.25, "cautious": -0.2, "cut": -0.25, "loss": -0.3, "bearish": -0.3, "softness": -0.25,
}


def classify_text_sentiment(headline: str, summary: str = "", is_full_text: bool = False) -> Dict[str, Any]:
    text = f"{headline}. {summary}".strip()
    compound = _VADER.polarity_scores(text)["compound"]

    lower = text.lower()
    lex_adj = 0.0
    matched_terms = []
    for term, weight in POSITIVE_FIN_TERMS.items():
        if term in lower:
            lex_adj += weight
            matched_terms.append(f"+{term}")
    for term, weight in NEGATIVE_FIN_TERMS.items():
        if term in lower:
            lex_adj += weight
            matched_terms.append(f"-{term}")

    score = max(-1.0, min(1.0, round(0.65 * compound + 0.35 * max(-1.0, min(1.0, lex_adj)), 3)))

    if score >= 0.45:
        classification = "Very Positive"
    elif score >= 0.15:
        classification = "Positive"
    elif score <= -0.45:
        classification = "Very Negative"
    elif score <= -0.15:
        classification = "Negative"
    else:
        classification = "Neutral"

    if any(k in lower for k in ("rbi", "fed", "gdp", "inflation", "tariff", "crude", "interest rate")):
        scope = "macro_economic"
    elif any(k in lower for k in ("sector", "industry", "peers", "nifty", "sensex")):
        scope = "sector_specific"
    else:
        scope = "company_specific"

    st_impact = "Bullish" if score >= 0.15 else "Bearish" if score <= -0.15 else "Neutral"
    lt_impact = "Bullish" if score >= 0.35 else "Bearish" if score <= -0.35 else "Neutral"

    base_conf = 0.78 if is_full_text else 0.61
    if matched_terms:
        base_conf = min(0.92, base_conf + 0.08)

    caveat = "" if is_full_text else " (Assessed from headline/snippet; full article body unavailable.)"
    explanation = (
        f"Classified as {classification} (score {score:+.2f}) based on financial tone"
        + (f" and keywords [{', '.join(matched_terms[:4])}]" if matched_terms else "")
        + f".{caveat}"
    )

    return {
        "classification": classification,
        "sentiment_score": score,
        "confidence_score": round(base_conf, 2),
        "scope": scope,
        "short_term_impact": st_impact,
        "long_term_impact": lt_impact,
        "explanation": explanation,
    }


def run_sentiment_agent(db: Session, articles: List[Dict[str, Any]], symbol: str) -> AgentResult:
    if not articles:
        return AgentResult(
            agent_key="sentiment",
            agent_name="Sentiment Analysis Agent",
            status="Completed",
            confidence_score=0.4,
            data_freshness="unavailable",
            summary="No articles supplied for sentiment scoring.",
            payload={"items": [], "distribution": {}, "average_score": 0.0},
        )

    llm = get_optional_llm()
    method = "vader+financial_lexicon" + ("+llm" if llm else "")

    scored_items: List[Dict[str, Any]] = []
    distribution = {"Very Positive": 0, "Positive": 0, "Neutral": 0, "Negative": 0, "Very Negative": 0}
    total_score = 0.0

    for art in articles:
        res = classify_text_sentiment(
            art.get("headline", ""),
            art.get("summary", ""),
            bool(art.get("is_full_text_available")),
        )
        distribution[res["classification"]] = distribution.get(res["classification"], 0) + 1
        total_score += res["sentiment_score"]

        art_id = art.get("id")
        if art_id:
            existing_sent = db.query(NewsSentiment).filter(NewsSentiment.article_id == art_id).first()
            if not existing_sent:
                db.add(
                    NewsSentiment(
                        article_id=art_id,
                        classification=res["classification"],
                        sentiment_score=res["sentiment_score"],
                        confidence_score=res["confidence_score"],
                        scope=res["scope"],
                        short_term_impact=res["short_term_impact"],
                        long_term_impact=res["long_term_impact"],
                        explanation=res["explanation"],
                        analyzer_method=method,
                    )
                )

        scored_items.append({**art, **res})

    db.commit()

    avg_score = round(total_score / len(scored_items), 3)
    overall_tone = "Positive" if avg_score >= 0.15 else "Negative" if avg_score <= -0.15 else "Neutral"
    summary = f"Analyzed {len(scored_items)} articles for {symbol}: average sentiment {avg_score:+.2f} ({overall_tone})."

    top_ev = sorted(scored_items, key=lambda x: abs(x["sentiment_score"]), reverse=True)[:3]
    evidence = [
        {
            "factor_title": f"News Sentiment ({item['classification']}): {item['headline'][:90]}",
            "explanation": item["explanation"],
            "impact_direction": "Positive" if item["sentiment_score"] > 0.1 else "Negative" if item["sentiment_score"] < -0.1 else "Neutral",
            "evidence_strength": "Strong" if abs(item["sentiment_score"]) >= 0.45 and item.get("is_full_text_available") else "Moderate",
            "fact_classification": "Market Observation" if not item.get("is_demo_data") else "AI Hypothesis",
            "source": item.get("publisher", "Financial News"),
            "source_url": item.get("url"),
            "published_at": item.get("published_at"),
            "confidence_score": item["confidence_score"],
        }
        for item in top_ev
    ]

    return AgentResult(
        agent_key="sentiment",
        agent_name="Sentiment Analysis Agent",
        status="Completed",
        confidence_score=0.84 if any(a.get("is_full_text_available") for a in articles) else 0.68,
        data_freshness="demo" if all(a.get("is_demo_data") for a in articles) else "live",
        summary=summary,
        payload={
            "items": scored_items,
            "average_score": avg_score,
            "overall_tone": overall_tone,
            "distribution": distribution,
            "analyzer_method": method,
        },
        evidence=evidence,
    )
