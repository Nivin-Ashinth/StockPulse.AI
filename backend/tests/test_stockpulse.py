from datetime import datetime, timezone
import os
from fastapi.testclient import TestClient
import pytest

os.environ["DATA_MODE"] = "demo"
os.environ["USE_SQLITE_FALLBACK"] = "true"
os.environ["USE_FAKEREDIS_FALLBACK"] = "true"

from app.agents.base import AgentResult, execute_agent_safely
from app.agents.sentiment_agent import classify_text_sentiment
from app.analytics.indicators import compute_technical_indicators
from app.analytics.movement_detector import classify_movement
from app.database.seed import seed_database
from app.database.session import SessionLocal, init_db
from app.main import app
from app.services.news_providers.news_service import FetchedNewsItem, deduplicate_news_items


@pytest.fixture(scope="module")
def client():
    init_db()
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    with TestClient(app) as c:
        yield c


def test_movement_detection_and_volume_anomaly():
    up = classify_movement(
        symbol="RELIANCE.NS",
        current_price=1318.4,
        previous_close=1253.2,
        volume=18450000,
        avg_volume=8200000,
        pct_threshold=3.0,
        volume_multiplier=2.0,
    )
    assert up.is_significant is True
    assert up.pct_change > 5.0
    assert up.volume_ratio > 2.0
    assert "Sudden Upward Movement" in up.movement_type

    flat = classify_movement(
        symbol="TCS.NS",
        current_price=4095.0,
        previous_close=4088.1,
        volume=2100000,
        avg_volume=2100000,
    )
    assert flat.is_significant is False
    assert flat.movement_type == "Normal Session"


def test_technical_indicators_calculation():
    bars = [
        {"open": 100 + i, "high": 102 + i, "low": 99 + i, "close": 101 + i, "volume": 1000 + i * 50}
        for i in range(35)
    ]
    res = compute_technical_indicators(bars)
    assert res["insufficient_data"] is False
    assert res["rsi_14"] is not None
    assert res["sma_20"] is not None
    assert res["support_level"] < res["resistance_level"]


def test_sentiment_classification():
    pos = classify_text_sentiment("Company reports record profit beat and margin expansion", "", True)
    assert pos["classification"] in ("Positive", "Very Positive")
    assert pos["sentiment_score"] > 0

    neg = classify_text_sentiment("Company faces regulatory penalty and earnings miss", "", False)
    assert neg["classification"] in ("Negative", "Very Negative")
    assert neg["sentiment_score"] < 0
    assert "headline/snippet" in neg["explanation"].lower()


def test_news_deduplication():
    now = datetime.now(timezone.utc)
    items = [
        FetchedNewsItem("Reliance rallies 5% on refining margins", "Strong refining margins boost stock", "Wire A", now, "https://a.com/1?utm=1", "RELIANCE.NS", "market_news", 0.9, True),
        FetchedNewsItem("Reliance rallies 5% on refining margins", "Strong refining margins boost stock", "Wire A", now, "https://a.com/1", "RELIANCE.NS", "market_news", 0.9, True),
        FetchedNewsItem("Reliance rallies 5% on refining margins today", "Strong refining margins boost stock", "Wire B", now, "https://b.com/2", "RELIANCE.NS", "market_news", 0.85, True),
        FetchedNewsItem("RBI keeps repo rate steady at 6.5%", "Central bank maintains policy stance", "Wire C", now, "https://c.com/3", "RELIANCE.NS", "regulatory_policy", 0.8, True),
    ]
    deduped = deduplicate_news_items(items, similarity_threshold=0.80)
    assert len(deduped) == 2


def test_agent_retry_and_failure_isolation():
    def broken():
        raise RuntimeError("Upstream feed timeout")

    res = execute_agent_safely("test_agent", "Test Agent", broken, timeout_seconds=5, max_retries=1)
    assert res.status == "Failed"
    assert res.attempts == 2
    assert "Upstream feed timeout" in (res.error_message or "")


def test_api_endpoints_and_end_to_end_investigation(client: TestClient):
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    ov = client.get("/api/market/overview")
    assert ov.status_code == 200
    assert len(ov.json()["indices"]) >= 6

    search = client.get("/api/stocks/search?q=RELIANCE")
    assert search.status_code == 200
    assert any(r["symbol"] == "RELIANCE.NS" for r in search.json()["results"])

    # Run synchronous 10-agent LangGraph investigation
    inv_resp = client.post("/api/investigations/create?sync=true", json={"symbol": "RELIANCE.NS", "period": "1D"})
    assert inv_resp.status_code == 200
    inv = inv_resp.json()
    assert inv["status"] == "completed"
    assert len(inv["agent_executions"]) == 10
    assert all(a["status"] == "Completed" for a in inv["agent_executions"])
    assert "future_scenarios" in inv["report_payload"]
    assert "bullish" in inv["report_payload"]["future_scenarios"]

    # PDF export
    pdf_resp = client.get(f"/api/investigations/{inv['id']}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content[:4] == b"%PDF"

    # Chat assistant grounded retrieval
    chat_resp = client.post("/api/chat", json={"question": "Why did Reliance increase today?"})
    assert chat_resp.status_code == 200
    assert "RELIANCE.NS" in chat_resp.json()["answer"]

    # Watchlist & Alerts CRUD
    wl_add = client.post("/api/watchlist", json={"symbol": "NVDA"})
    assert wl_add.status_code == 200
    wl_get = client.get("/api/watchlist")
    assert any(i["symbol"] == "NVDA" for i in wl_get.json()["items"])

    al_add = client.post("/api/alerts", json={"symbol": "NVDA", "alert_type": "pct_move", "threshold_value": 4.0})
    assert al_add.status_code == 200

    # Auth login with seeded analyst
    login = client.post("/api/auth/login", json={"email": "analyst@stockpulse.ai", "password": "StockPulse@2026"})
    assert login.status_code == 200
    token = login.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "analyst@stockpulse.ai"
