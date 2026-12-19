import json
import logging
from typing import Any, Optional
import redis
import fakeredis
from app.core.config import get_settings

logger = logging.getLogger("stockpulse.cache")
settings = get_settings()


class CacheClient:
    """Unified Redis cache wrapper with automatic FakeRedis fallback for local dev."""

    def __init__(self) -> None:
        self._client: Any = None
        self.backend_name: str = "uninitialized"
        self._connect()

    def _connect(self) -> None:
        try:
            client = redis.from_url(settings.REDIS_URL, decode_responses=True, socket_connect_timeout=1.5)
            client.ping()
            self._client = client
            self.backend_name = "redis"
            logger.info("Connected to Redis at %s", settings.REDIS_URL)
        except Exception as exc:
            if settings.USE_FAKEREDIS_FALLBACK:
                self._client = fakeredis.FakeRedis(decode_responses=True)
                self.backend_name = "fakeredis"
                logger.info("Redis unavailable (%s); using in-process FakeRedis fallback.", exc)
            else:
                raise

    def get_json(self, key: str) -> Optional[Any]:
        try:
            raw = self._client.get(key)
            return json.loads(raw) if raw else None
        except Exception as exc:
            logger.warning("Cache get failed for %s: %s", key, exc)
            return None

    def set_json(self, key: str, value: Any, ttl_seconds: int = 300) -> None:
        try:
            self._client.setex(key, ttl_seconds, json.dumps(value, default=str))
        except Exception as exc:
            logger.warning("Cache set failed for %s: %s", key, exc)

    def delete(self, key: str) -> None:
        try:
            self._client.delete(key)
        except Exception:
            pass

    def ping(self) -> bool:
        try:
            return bool(self._client.ping())
        except Exception:
            return False


cache_client = CacheClient()
