from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.entities import AgentExecution, Investigation
from app.orchestrator.workflow import AGENT_CATALOG

router = APIRouter(prefix="/agents", tags=["Agents"])


@router.get("/status")
def get_agents_status(investigation_id: int | None = Query(default=None), db: Session = Depends(get_db)):
    inv = None
    if investigation_id:
        inv = db.query(Investigation).filter(Investigation.id == investigation_id).first()
    else:
        inv = db.query(Investigation).order_by(Investigation.id.desc()).first()

    if not inv:
        return {
            "investigation_id": None,
            "symbol": None,
            "agents": [
                {
                    "agent_key": key,
                    "agent_name": name,
                    "status": "Pending",
                    "execution_time_ms": None,
                    "summary": "Awaiting first investigation run.",
                    "attempts": 0,
                }
                for key, name in AGENT_CATALOG
            ],
        }

    execs = (
        db.query(AgentExecution)
        .filter(AgentExecution.investigation_id == inv.id)
        .order_by(AgentExecution.id.asc())
        .all()
    )
    return {
        "investigation_id": inv.id,
        "symbol": inv.symbol,
        "investigation_status": inv.status,
        "agents": [
            {
                "agent_key": e.agent_key,
                "agent_name": e.agent_name,
                "status": e.status,
                "attempts": e.attempts,
                "execution_time_ms": e.execution_time_ms,
                "summary": e.summary,
                "error_message": e.error_message,
                "started_at": e.started_at.isoformat() if e.started_at else None,
                "completed_at": e.completed_at.isoformat() if e.completed_at else None,
            }
            for e in execs
        ],
    }
