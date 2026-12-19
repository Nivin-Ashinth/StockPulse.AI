from typing import Any, Dict, TypedDict
from app.agents.base import AgentResult


class InvestigationState(TypedDict, total=False):
    investigation_id: int
    symbol: str
    company_name: str
    sector_name: str
    period: str
    stock_pct_change: float
    agent_results: Dict[str, AgentResult]
    final_report: Dict[str, Any]
    status: str
