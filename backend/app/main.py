import asyncio
from contextlib import asynccontextmanager
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from app.api import agents, alerts, auth, chat, investigations, market, news, sectors, stocks, watchlist
from app.core.cache import cache_client
from app.core.config import get_settings
from app.core.logging_config import setup_logging
from app.database.seed import seed_database
from app.database.session import SessionLocal, init_db
from app.websocket.manager import ws_manager
from app.workers.monitor_worker import scheduled_monitor_job

setup_logging()
logger = logging.getLogger("stockpulse.main")
settings = get_settings()
limiter = Limiter(key_func=get_remote_address)
scheduler = BackgroundScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    ws_manager.set_loop(asyncio.get_running_loop())
    init_db()
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()

    if not scheduler.running:
        scheduler.add_job(
            scheduled_monitor_job,
            "interval",
            seconds=max(60, settings.MONITOR_INTERVAL_SECONDS),
            id="movement_monitor_job",
            replace_existing=True,
        )
        scheduler.start()
        logger.info("Background movement detector scheduled every %ss", settings.MONITOR_INTERVAL_SECONDS)

    yield

    if scheduler.running:
        scheduler.shutdown(wait=False)


app = FastAPI(
    title="StockPulse AI API",
    description="Intelligent Stock Price Movement Analysis Platform — Multi-Agent LangGraph Orchestration API",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (
    auth.router,
    market.router,
    stocks.router,
    investigations.router,
    agents.router,
    sectors.router,
    watchlist.router,
    alerts.router,
    news.router,
    chat.router,
):
    app.include_router(router, prefix="/api")


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "data_mode": settings.DATA_MODE,
        "cache_backend": cache_client.backend_name,
        "cache_ok": cache_client.ping(),
        "llm_provider": settings.LLM_PROVIDER,
    }


@app.websocket("/ws/live")
async def websocket_live(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        await websocket.send_json({"event": "connected", "data": {"message": "StockPulse AI Live Stream Ready"}})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)
