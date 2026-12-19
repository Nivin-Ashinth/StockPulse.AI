import json
from typing import Any, Dict, List
from app.agents.base import AgentResult, get_optional_llm


def run_financial_intelligence_agent(
    symbol: str,
    company_name: str,
    period: str,
    agent_results: Dict[str, AgentResult],
) -> AgentResult:
    """
    Agent 10: Synthesizes all 9 upstream agent reports, validates missing/conflicting evidence,
    ranks contributing factors, distinguishes Confirmed Facts vs Observations vs Hypotheses,
    and builds Bullish / Bearish / Neutral future scenarios.
    """
    mon = agent_results.get("stock_monitor")
    fund = agent_results.get("fundamental")
    news = agent_results.get("news_research")
    sent = agent_results.get("sentiment")
    sec = agent_results.get("sector")
    mkt = agent_results.get("market")
    tech = agent_results.get("technical")
    inst = agent_results.get("institutional")
    macro = agent_results.get("macro")

    mon_p = mon.payload if mon and mon.status == "Completed" else {}
    fund_p = fund.payload if fund and fund.status == "Completed" else {}
    sent_p = sent.payload if sent and sent.status == "Completed" else {}
    sec_p = sec.payload if sec and sec.status == "Completed" else {}
    mkt_p = mkt.payload if mkt and mkt.status == "Completed" else {}
    tech_p = tech.payload if tech and tech.status == "Completed" else {}
    inst_p = inst.payload if inst and inst.status == "Completed" else {}
    macro_p = macro.payload if macro and macro.status == "Completed" else {}

    pct_change = float(mon_p.get("pct_change") or 0.0)
    direction_word = "upward" if pct_change > 0 else "downward" if pct_change < 0 else "flat"
    vol_ratio = float(mon_p.get("volume_ratio") or 1.0)
    bench_chg = float(mkt_p.get("benchmark_change_pct") or 0.0)
    sec_chg = float(sec_p.get("sector_change_pct") or 0.0)
    avg_sent = float(sent_p.get("average_score") or 0.0)

    # Determine movement scope
    sec_class = sec_p.get("driver_classification", "")
    mkt_regime = mkt_p.get("market_regime", "")
    if mkt_regime == "Broad Market Trend Alignment" and sec_class == "Sector-Driven Move":
        movement_scope = "market-wide"
    elif sec_class == "Sector-Driven Move":
        movement_scope = "sector-wide"
    elif abs(pct_change - sec_chg) >= 1.5 and abs(pct_change - bench_chg) >= 1.5:
        movement_scope = "company-specific"
    else:
        movement_scope = "mixed"

    # Collect and rank all evidence across completed agents
    all_evidence: List[Dict[str, Any]] = []
    for res in agent_results.values():
        if res.status == "Completed" and res.evidence:
            all_evidence.extend(res.evidence)

    strength_weight = {"Strong": 3.0, "Moderate": 2.0, "Weak": 1.0}
    all_evidence.sort(
        key=lambda ev: (
            strength_weight.get(ev.get("evidence_strength", "Weak"), 1.0) * float(ev.get("confidence_score") or 0.5)
        ),
        reverse=True,
    )
    ranked_factors = []
    for idx, ev in enumerate(all_evidence[:8], start=1):
        ranked_factors.append({**ev, "rank": idx})

    # Identify conflicting evidence & missing information
    conflicts: List[str] = []
    if pct_change > 1.5 and avg_sent < -0.15:
        conflicts.append("Stock moved upward despite net negative average news sentiment; technical momentum or unindexed institutional flows may be offsetting headlines.")
    if pct_change < -1.5 and avg_sent > 0.15:
        conflicts.append("Stock declined despite positive headline sentiment; profit-taking, sector drag, or broader risk-off positioning may be weighing on price.")
    if pct_change * sec_chg < 0 and abs(sec_chg) >= 0.8:
        conflicts.append(f"{symbol} diverged ({pct_change:+.2f}%) from its sector benchmark ({sec_chg:+.2f}%), pointing away from a purely sector-wide driver.")

    missing_info: List[str] = []
    for key, res in agent_results.items():
        if res.status == "Failed":
            missing_info.append(f"{res.agent_name} failed or timed out: {res.error_message}")
        elif res.data_freshness in ("unavailable", "demo"):
            missing_info.append(f"{res.agent_name} operated on {res.data_freshness} data ({res.summary[:90]}).")
    if fund_p.get("missing_fields"):
        missing_info.append(f"Unavailable fundamental fields: {', '.join(fund_p['missing_fields'][:6])}.")

    # Build deterministic grounded main explanation
    top_news = (sent_p.get("items") or [])[:2]
    if abs(pct_change) < 0.5:
        main_reason = (
            f"{company_name} ({symbol}) traded relatively flat ({pct_change:+.2f}%) during the {period} window, "
            f"with {vol_ratio:.2f}x relative volume and {movement_scope} market alignment."
        )
    elif ranked_factors:
        lead = ranked_factors[0]
        main_reason = (
            f"{company_name} ({symbol}) recorded a {direction_word} move of {pct_change:+.2f}% on {vol_ratio:.2f}x average volume. "
            f"Available evidence points to a {movement_scope} move associated with: {lead['factor_title']}."
        )
    else:
        main_reason = f"{company_name} ({symbol}) moved {pct_change:+.2f}% ({movement_scope} pattern) with limited external catalyst disclosures."

    # Optional LLM narrative polish with strict anti-hallucination constraints
    llm = get_optional_llm()
    llm_note = None
    if llm is not None:
        try:
            prompt = (
                "You are a senior institutional equity research analyst. Summarize ONLY the verified JSON facts below into a crisp 3-sentence "
                "explanation of why the stock moved. Never invent numbers, dates, or catalysts not present in the JSON. Distinguish facts from hypotheses.\n"
                + json.dumps({
                    "symbol": symbol,
                    "pct_change": pct_change,
                    "volume_ratio": vol_ratio,
                    "movement_scope": movement_scope,
                    "sector_change_pct": sec_chg,
                    "benchmark_change_pct": bench_chg,
                    "avg_news_sentiment": avg_sent,
                    "top_headlines": [n.get("headline") for n in top_news],
                    "ranked_factors": [f.get("factor_title") for f in ranked_factors[:4]],
                })
            )
            resp = llm.invoke(prompt)
            if getattr(resp, "content", None):
                llm_note = str(resp.content).strip()
        except Exception:
            llm_note = None

    completed_count = sum(1 for r in agent_results.values() if r.status == "Completed")
    avg_conf = round(
        sum(r.confidence_score for r in agent_results.values() if r.status == "Completed") / max(1, completed_count),
        2,
    )
    conf_level = "High" if avg_conf >= 0.80 else "Moderate" if avg_conf >= 0.60 else "Low"

    executive_summary = llm_note or (
        f"During the {period} period, {company_name} ({symbol}) moved {pct_change:+.2f}% "
        f"(Benchmark {mkt_p.get('primary_benchmark', 'Index')}: {bench_chg:+.2f}%, Sector: {sec_chg:+.2f}%). "
        f"Trading volume was {vol_ratio:.2f}x average. Evidence classification indicates a {movement_scope} movement "
        f"with {conf_level.lower()} evidentiary confidence ({avg_conf:.0%}); correlation across signals does not establish proven single-factor causation."
    )

    alternative_explanations = [
        "Institutional portfolio rebalancing or index-weight adjustments not yet reflected in quarterly filings.",
        "Algorithmic or technical level triggers around support/resistance and VWAP amplifying intraday order flow.",
        "Broader cross-asset flows (FX, crude oil, or sovereign yield repricing) influencing sector risk appetite.",
    ]

    scenarios = {
        "bullish": {
            "title": "Bullish Continuation Scenario",
            "conditions": [
                "Sustained closing strength above near-term resistance with volume remaining above 1.2x 20-day average.",
                "Follow-through positive earnings revisions, contract announcements, or supportive sector momentum.",
            ],
            "supporting_observations": [
                f"Current relative volume at {vol_ratio:.2f}x" + (" and positive news sentiment." if avg_sent > 0 else "."),
                f"Sector benchmark performance ({sec_chg:+.2f}%) and broad index backdrop ({bench_chg:+.2f}%).",
            ],
            "risks": ["Overbought short-term momentum or broader market risk-off reversal."],
            "monitor": ["Daily volume follow-through", "Exchange corporate filings", "Sector benchmark relative strength"],
        },
        "bearish": {
            "title": "Bearish / Reversal Risk Scenario",
            "conditions": [
                "Failure to hold support levels accompanied by negative earnings/guidance updates or regulatory headwinds.",
                "Macro tightening (rising yields, adverse commodity or FX moves) triggering sector-wide de-rating.",
            ],
            "supporting_observations": [
                "Potential divergence if news sentiment or sector breadth weakens.",
                f"RSI(14) at {tech_p.get('rsi_14', 'N/A')} and ATR volatility regime.",
            ],
            "risks": ["Sharp multiple compression or institutional outflow acceleration."],
            "monitor": ["Support level breaches", "Negative analyst target revisions", "India VIX / global volatility spikes"],
        },
        "neutral": {
            "title": "Neutral / Range-Bound Consolidation Scenario",
            "conditions": [
                "Absence of fresh fundamental catalysts after initial news/volume absorption.",
                "Price oscillating between established support and resistance as market awaits next quarterly results.",
            ],
            "supporting_observations": [
                "Delayed quarterly fundamentals show no immediate structural change.",
                "Mixed macro and sector cues balancing directional conviction.",
            ],
            "risks": ["Low-volume whipsaws around key moving averages."],
            "monitor": ["Next quarterly earnings release date", "SMA-20 / SMA-50 convergence", "Macro policy calendar"],
        },
    }

    report_payload = {
        "movement_summary": mon_p,
        "primary_factors": ranked_factors,
        "fundamentals": fund_p,
        "news_and_sentiment": sent_p,
        "sector_impact": sec_p,
        "overall_market_impact": mkt_p,
        "technical_analysis": tech_p,
        "institutional_activity": inst_p,
        "macro_events": macro_p,
        "final_explanation": {
            "question": f"What caused {company_name} ({symbol}) to move?",
            "main_explanation": main_reason,
            "executive_summary": executive_summary,
            "supporting_evidence": ranked_factors[:5],
            "other_contributing_factors": [f["factor_title"] for f in ranked_factors[1:5]],
            "conflicting_evidence": conflicts,
            "missing_information": missing_info,
            "alternative_explanations": alternative_explanations,
            "confidence_assessment": {
                "level": conf_level,
                "score": avg_conf,
                "rationale": f"Computed across {completed_count}/{len(agent_results)} completed agents with explicit data-freshness weighting.",
            },
        },
        "future_scenarios": scenarios,
        "disclaimer": (
            "Research & Educational Disclaimer: StockPulse AI synthesizes market observations, public filings, and AI-assisted "
            "hypotheses for informational and educational research only. It does not prove causality and does not constitute "
            "personalized investment advice or buy/sell recommendations."
        ),
    }

    return AgentResult(
        agent_key="financial_intelligence",
        agent_name="Final Financial Intelligence Agent",
        status="Completed",
        confidence_score=avg_conf,
        data_freshness=mon.data_freshness if mon else "mixed",
        summary=executive_summary,
        payload={
            "movement_scope": movement_scope,
            "confidence_level": conf_level,
            "confidence_score": avg_conf,
            "main_reason": main_reason,
            "executive_summary": executive_summary,
            "report_payload": report_payload,
        },
        evidence=ranked_factors,
    )
