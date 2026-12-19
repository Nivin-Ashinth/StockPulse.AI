import re
from typing import Any, Dict, List
from sqlalchemy.orm import Session
from app.agents.base import get_optional_llm
from app.models.entities import (
    Company,
    CompanyFundamental,
    Investigation,
    MarketIndex,
    NewsArticle,
    NewsSentiment,
    Stock,
)


def _match_stocks(db: Session, query: str) -> List[Stock]:
    q_low = query.lower()
    all_stocks = db.query(Stock).join(Company).all()
    matched: List[Stock] = []
    for st in all_stocks:
        root = st.symbol.split(".")[0].lower()
        comp_words = [w.lower() for w in st.company.name.split() if len(w) > 2 and w.lower() not in ("limited", "ltd", "inc.", "corp")]
        if root in q_low or st.symbol.lower() in q_low or any(re.search(rf"\b{re.escape(w)}\b", q_low) for w in comp_words[:2]):
            matched.append(st)
    return matched


def answer_financial_query(db: Session, question: str) -> Dict[str, Any]:
    q_low = question.lower().strip()
    matched_stocks = _match_stocks(db, question)
    citations: List[Dict[str, Any]] = []
    facts: List[str] = []
    interpretations: List[str] = []

    if len(matched_stocks) >= 2 and ("compare" in q_low or "vs" in q_low or "versus" in q_low):
        s1, s2 = matched_stocks[0], matched_stocks[1]
        for st in (s1, s2):
            chg = ((st.current_price - st.previous_close) / st.previous_close * 100.0) if (st.current_price and st.previous_close) else 0.0
            fund = db.query(CompanyFundamental).filter(CompanyFundamental.company_id == st.company_id).order_by(CompanyFundamental.id.desc()).first()
            pe_txt = f"P/E {fund.pe_ratio:.1f}x" if fund and fund.pe_ratio else "P/E N/A"
            roe_txt = f"ROE {fund.roe:.1f}%" if fund and fund.roe else "ROE N/A"
            facts.append(
                f"{st.company.name} ({st.symbol}): Price {st.current_price} ({chg:+.2f}%), Volume {st.volume or 0:,.0f}, {pe_txt}, {roe_txt} [Source: {st.data_source}, mode={st.data_mode}]."
            )
            citations.append({"label": f"{st.symbol} Quote & Fundamentals", "source": st.data_source, "type": "market_data"})
        interpretations.append(
            f"Comparison reflects the latest recorded session quotes and delayed fundamentals; inspect each stock's AI Investigation report for full sector and news attribution."
        )
    elif matched_stocks:
        st = matched_stocks[0]
        chg = ((st.current_price - st.previous_close) / st.previous_close * 100.0) if (st.current_price and st.previous_close) else 0.0
        facts.append(
            f"{st.company.name} ({st.symbol}) is at {st.current_price} ({chg:+.2f}% vs previous close {st.previous_close}), data mode: {st.data_mode}."
        )
        citations.append({"label": f"{st.symbol} Market Quote", "source": st.data_source, "type": "market_data"})

        latest_inv = (
            db.query(Investigation)
            .filter(Investigation.symbol == st.symbol, Investigation.status == "completed")
            .order_by(Investigation.id.desc())
            .first()
        )
        if latest_inv:
            facts.append(f"Latest Investigation (#{latest_inv.id}, scope={latest_inv.movement_scope}): {latest_inv.main_reason}")
            citations.append({"label": f"Investigation #{latest_inv.id}", "source": "StockPulse Multi-Agent Orchestrator", "type": "investigation", "investigation_id": latest_inv.id})
            interpretations.append(latest_inv.executive_summary or "")
        else:
            interpretations.append(f"No completed AI Investigation report is stored yet for {st.symbol}. Run 'Investigate Price Movement' to synthesize all 10 agents.")

        fund = db.query(CompanyFundamental).filter(CompanyFundamental.company_id == st.company_id).order_by(CompanyFundamental.id.desc()).first()
        if fund:
            pe_s = f"{fund.pe_ratio:.2f}" if fund.pe_ratio is not None else "N/A"
            pb_s = f"{fund.pb_ratio:.2f}" if fund.pb_ratio is not None else "N/A"
            roe_s = f"{fund.roe:.2f}%" if fund.roe is not None else "N/A"
            de_s = f"{fund.debt_to_equity:.2f}" if fund.debt_to_equity is not None else "N/A"
            pm_s = f"{fund.profit_margin:.2f}%" if fund.profit_margin is not None else "N/A"
            facts.append(
                f"Fundamentals ({fund.period_label}): P/E={pe_s}, P/B={pb_s}, "
                f"ROE={roe_s}, Debt/Equity={de_s}, Profit Margin={pm_s}."
            )
            citations.append({"label": f"{st.symbol} Fundamentals", "source": fund.source, "type": "fundamentals"})

        news_rows = (
            db.query(NewsArticle)
            .filter(NewsArticle.related_symbol == st.symbol)
            .order_by(NewsArticle.published_at.desc())
            .limit(4)
            .all()
        )
        for art in news_rows:
            sent = db.query(NewsSentiment).filter(NewsSentiment.article_id == art.id).first()
            sent_tag = f"[{sent.classification} {sent.sentiment_score:+.2f}]" if sent else ""
            facts.append(f"News {sent_tag}: {art.headline} ({art.publisher})")
            citations.append({"label": art.headline[:70], "source": art.publisher, "url": art.url, "type": "news"})
    else:
        # Broad market summary
        indices = db.query(MarketIndex).limit(6).all()
        idx_summary = ", ".join(f"{i.name}: {i.value} ({i.change_pct:+.2f}%)" for i in indices)
        facts.append(f"Benchmark Indices: {idx_summary}.")
        citations.append({"label": "Market Indices Snapshot", "source": "StockPulse Market Feed", "type": "indices"})

        recent_invs = db.query(Investigation).filter(Investigation.status == "completed").order_by(Investigation.id.desc()).limit(3).all()
        for inv in recent_invs:
            facts.append(f"Investigation #{inv.id} ({inv.symbol} {inv.pct_change or 0:+.2f}%): {inv.main_reason}")
            citations.append({"label": f"{inv.symbol} Investigation #{inv.id}", "source": "StockPulse Orchestrator", "type": "investigation", "investigation_id": inv.id})

        recent_news = db.query(NewsArticle).order_by(NewsArticle.published_at.desc()).limit(4).all()
        for art in recent_news:
            facts.append(f"Headline: {art.headline} ({art.publisher})")
            citations.append({"label": art.headline[:70], "source": art.publisher, "url": art.url, "type": "news"})
        interpretations.append("Summary is strictly grounded in currently indexed market snapshots, news feeds, and completed investigations.")

    llm = get_optional_llm()
    answer_text = ""
    if llm is not None and facts:
        try:
            prompt = (
                "Answer the user's financial research question using ONLY the verified facts and interpretations below. "
                "Never invent prices, news, or numbers. Separate Confirmed Facts from AI Interpretations.\n"
                f"Question: {question}\nFacts:\n" + "\n".join(facts) + "\nInterpretations:\n" + "\n".join(interpretations)
            )
            resp = llm.invoke(prompt)
            if getattr(resp, "content", None):
                answer_text = str(resp.content).strip()
        except Exception:
            answer_text = ""

    if not answer_text:
        facts_block = "\n".join(f"- {f}" for f in facts) if facts else "- No matching records found in current database."
        interp_block = "\n".join(f"- {i}" for i in interpretations if i) or "- Run a multi-agent investigation for deeper cross-agent synthesis."
        answer_text = f"**Verified Facts & Recorded Data**\n{facts_block}\n\n**Analytical Interpretation**\n{interp_block}"

    return {
        "question": question,
        "answer": answer_text,
        "citations": citations,
        "disclaimer": "Grounded strictly in StockPulse AI stored & live provider data. Not investment advice.",
    }
