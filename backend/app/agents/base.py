from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
import time
from typing import Any, Callable, Dict, List, Optional
from app.core.config import get_settings

logger = logging.getLogger("stockpulse.agents")
settings = get_settings()


@dataclass
class AgentResult:
    agent_key: str
    agent_name: str
    status: str  # Completed | Failed
    confidence_score: float
    data_freshness: str  # live | delayed | historical | demo | unavailable
    summary: str
    payload: Dict[str, Any] = field(default_factory=dict)
    evidence: List[Dict[str, Any]] = field(default_factory=list)
    execution_time_ms: float = 0.0
    attempts: int = 1
    error_message: Optional[str] = None


def get_optional_llm():
    """Return a LangChain chat model when LLM_PROVIDER and API key are configured."""
    provider = (settings.LLM_PROVIDER or "none").lower()
    try:
        if provider == "openai" and settings.OPENAI_API_KEY:
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(model=settings.LLM_MODEL, api_key=settings.OPENAI_API_KEY, temperature=0.15)
        if provider == "gemini" and settings.GEMINI_API_KEY:
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(model=settings.LLM_MODEL or "gemini-2.0-flash", google_api_key=settings.GEMINI_API_KEY, temperature=0.15)
        if provider == "anthropic" and settings.ANTHROPIC_API_KEY:
            from langchain_anthropic import ChatAnthropic
            return ChatAnthropic(model=settings.LLM_MODEL or "claude-3-5-sonnet-latest", api_key=settings.ANTHROPIC_API_KEY, temperature=0.15)
    except Exception as exc:
        logger.warning("Failed to initialize LLM provider %s: %s", provider, exc)
    return None


def execute_agent_safely(
    agent_key: str,
    agent_name: str,
    fn: Callable[[], AgentResult],
    timeout_seconds: Optional[int] = None,
    max_retries: Optional[int] = None,
) -> AgentResult:
    """Run an agent callable with retry and timeout, never fabricating results on failure."""
    timeout = timeout_seconds or settings.AGENT_TIMEOUT_SECONDS
    retries = max_retries if max_retries is not None else settings.AGENT_MAX_RETRIES
    attempts = 0
    last_err: Optional[str] = None
    start_total = time.perf_counter()

    while attempts <= retries:
        attempts += 1
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(fn)
                result = future.result(timeout=timeout)
                result.attempts = attempts
                result.execution_time_ms = round((time.perf_counter() - start_total) * 1000.0, 2)
                return result
        except FuturesTimeoutError:
            last_err = f"Agent timed out after {timeout}s (attempt {attempts}/{retries + 1})"
            logger.warning("%s timeout: %s", agent_name, last_err)
        except Exception as exc:
            last_err = f"{type(exc).__name__}: {exc}"
            logger.warning("%s failed on attempt %d: %s", agent_name, attempts, last_err)

    return AgentResult(
        agent_key=agent_key,
        agent_name=agent_name,
        status="Failed",
        confidence_score=0.0,
        data_freshness="unavailable",
        summary=f"Unavailable — {last_err}",
        payload={"error": last_err, "available": False},
        evidence=[],
        execution_time_ms=round((time.perf_counter() - start_total) * 1000.0, 2),
        attempts=attempts,
        error_message=last_err,
    )
