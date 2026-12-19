from sqlalchemy.orm import Session
from app.agents.base import AgentResult
from app.models.entities import MarketIndex
from app.services.providers.registry import provider_registry

BENCHMARKS = [
    ("^NSEI", "NIFTY 50"),
    ("^BSESN", "SENSEX"),
    ("^NSEBANK", "BANK NIFTY"),
    ("^INDIAVIX", "INDIA VIX"),
    ("^CNXIT", "NIFTY IT"),
    ("^CNXAUTO", "NIFTY AUTO"),
    ("^GSPC", "S&P 500"),
    ("^IXIC", "NASDAQ"),
]


def run_market_agent(db: Session, symbol: str, stock_pct_change: float) -> AgentResult:
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=len(BENCHMARKS)) as pool:
        quotes_map = dict(zip([b[0] for b in BENCHMARKS], pool.map(lambda b: provider_registry.get_quote(b[0]), BENCHMARKS)))

    indices_data = []
    freshness = "demo"

    for idx_sym, label in BENCHMARKS:
        q = quotes_map.get(idx_sym)
        if q and q.previous_close:
            chg = round(q.current_price - q.previous_close, 2)
            chg_pct = round((chg / q.previous_close) * 100.0, 2)
            freshness = q.data_mode
            row = db.query(MarketIndex).filter(MarketIndex.symbol == idx_sym).first()
            if row:
                row.value = round(q.current_price, 2)
                row.previous_close = round(q.previous_close, 2)
                row.change = chg
                row.change_pct = chg_pct
                row.data_mode = q.data_mode
                row.source = q.data_source
                row.last_updated = q.timestamp
            indices_data.append({
                "symbol": idx_sym, "name": label, "value": round(q.current_price, 2),
                "change_pct": chg_pct, "source": q.data_source, "data_mode": q.data_mode,
            })
        else:
            row = db.query(MarketIndex).filter(MarketIndex.symbol == idx_sym).first()
            if row:
                indices_data.append({
                    "symbol": row.symbol, "name": row.name, "value": row.value,
                    "change_pct": row.change_pct, "source": row.source, "data_mode": row.data_mode,
                })

    db.commit()

    is_us = not symbol.endswith((".NS", ".BO"))
    primary_bench_sym = "^GSPC" if is_us else "^NSEI"
    primary_bench = next((i for i in indices_data if i["symbol"] == primary_bench_sym), None)
    bench_chg = primary_bench["change_pct"] if primary_bench else 0.0
    bench_name = primary_bench["name"] if primary_bench else ("S&P 500" if is_us else "NIFTY 50")

    vix = next((i for i in indices_data if i["symbol"] == "^INDIAVIX"), None)
    alpha_vs_market = round(stock_pct_change - bench_chg, 2)

    if abs(bench_chg) >= 1.2 and (bench_chg * stock_pct_change) > 0 and abs(alpha_vs_market) < 2.0:
        market_regime = "Broad Market Trend Alignment"
    elif abs(alpha_vs_market) >= 2.0:
        market_regime = "Idiosyncratic Outperformance / Divergence"
    else:
        market_regime = "Neutral Broad Market Backdrop"

    summary = (
        f"Benchmark {bench_name} moved {bench_chg:+.2f}% vs {symbol} {stock_pct_change:+.2f}% "
        f"(relative alpha {alpha_vs_market:+.2f}%). {market_regime}."
    )

    return AgentResult(
        agent_key="market",
        agent_name="Market Analysis Agent",
        status="Completed",
        confidence_score=0.90 if freshness != "demo" else 0.68,
        data_freshness=freshness,
        summary=summary,
        payload={
            "primary_benchmark": bench_name,
            "benchmark_symbol": primary_bench_sym,
            "benchmark_change_pct": bench_chg,
            "stock_vs_benchmark_alpha_pct": alpha_vs_market,
            "india_vix": vix["value"] if vix else None,
            "market_regime": market_regime,
            "indices": indices_data,
        },
        evidence=[
            {
                "factor_title": f"Broad Market Benchmark ({bench_name}: {bench_chg:+.2f}%)",
                "explanation": summary,
                "impact_direction": "Positive" if bench_chg > 0.4 else "Negative" if bench_chg < -0.4 else "Neutral",
                "evidence_strength": "Strong" if market_regime == "Broad Market Trend Alignment" else "Moderate",
                "fact_classification": "Confirmed Fact" if freshness != "demo" else "Market Observation",
                "source": primary_bench["source"] if primary_bench else "Market Index Feed",
                "published_at": "Session Comparison",
                "confidence_score": 0.88 if freshness != "demo" else 0.65,
            }
        ],
    )
