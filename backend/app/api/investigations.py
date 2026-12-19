from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session
from app.analytics.comparison_engine import compare_investigations
from app.database.session import SessionLocal, get_db
from app.models.entities import AgentExecution, AgentReport, Investigation, InvestigationEvidence
from app.orchestrator.workflow import create_investigation_record, execute_investigation
from app.schemas.api import CompareRequest, InvestigationCreate
from app.services.pdf_service import generate_investigation_pdf

router = APIRouter(prefix="/investigations", tags=["Investigations"])


def _run_bg_investigation(inv_id: int) -> None:
    db = SessionLocal()
    try:
        execute_investigation(db, inv_id)
    finally:
        db.close()


def _serialize_investigation(inv: Investigation, db: Session, include_details: bool = True) -> dict:
    data = {
        "id": inv.id,
        "symbol": inv.symbol,
        "company_name": inv.company_name,
        "period": inv.period,
        "trigger_type": inv.trigger_type,
        "status": inv.status,
        "data_mode": inv.data_mode,
        "price_at_investigation": inv.price_at_investigation,
        "previous_close": inv.previous_close,
        "pct_change": inv.pct_change,
        "volume_change_pct": inv.volume_change_pct,
        "benchmark_pct_change": inv.benchmark_pct_change,
        "movement_scope": inv.movement_scope,
        "confidence_level": inv.confidence_level,
        "confidence_score": inv.confidence_score,
        "main_reason": inv.main_reason,
        "executive_summary": inv.executive_summary,
        "created_at": inv.created_at.isoformat(),
        "completed_at": inv.completed_at.isoformat() if inv.completed_at else None,
    }
    if include_details:
        execs = db.query(AgentExecution).filter(AgentExecution.investigation_id == inv.id).order_by(AgentExecution.id.asc()).all()
        reports = db.query(AgentReport).filter(AgentReport.investigation_id == inv.id).all()
        evidence = db.query(InvestigationEvidence).filter(InvestigationEvidence.investigation_id == inv.id).order_by(InvestigationEvidence.rank.asc()).all()
        data["report_payload"] = inv.report_payload
        data["agent_executions"] = [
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
        ]
        data["agent_reports"] = [
            {
                "agent_key": r.agent_key,
                "agent_name": r.agent_name,
                "status": r.status,
                "confidence_score": r.confidence_score,
                "data_freshness": r.data_freshness,
                "payload": r.payload,
            }
            for r in reports
        ]
        data["evidence_items"] = [
            {
                "rank": ev.rank,
                "factor_title": ev.factor_title,
                "explanation": ev.explanation,
                "impact_direction": ev.impact_direction,
                "evidence_strength": ev.evidence_strength,
                "fact_classification": ev.fact_classification,
                "source": ev.source,
                "source_url": ev.source_url,
                "published_at": ev.published_at,
                "confidence_score": ev.confidence_score,
            }
            for ev in evidence
        ]
    return data


@router.post("/create")
def create_investigation(
    req: InvestigationCreate,
    background_tasks: BackgroundTasks,
    sync: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    inv = create_investigation_record(db, req.symbol, period=req.period, trigger_type="manual")
    if sync:
        inv = execute_investigation(db, inv.id)
    else:
        background_tasks.add_task(_run_bg_investigation, inv.id)
    return _serialize_investigation(inv, db, include_details=True)


@router.get("")
def list_investigations(
    symbol: str = Query(default=""),
    direction: str = Query(default=""),
    limit: int = Query(default=30, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(Investigation)
    if symbol:
        q = q.filter(Investigation.symbol.ilike(f"%{symbol.strip()}%"))
    if direction == "up":
        q = q.filter(Investigation.pct_change > 0)
    elif direction == "down":
        q = q.filter(Investigation.pct_change < 0)
    rows = q.order_by(Investigation.id.desc()).limit(limit).all()
    return {"investigations": [_serialize_investigation(r, db, include_details=False) for r in rows]}


@router.post("/compare")
def compare_reports(req: CompareRequest, db: Session = Depends(get_db)):
    rows = db.query(Investigation).filter(Investigation.id.in_(req.investigation_ids)).all()
    if len(rows) < 2:
        raise HTTPException(status_code=404, detail="Select at least 2 existing investigations to compare")
    serialized = [
        {
            **_serialize_investigation(r, db, include_details=False),
            "primary_factors": (r.report_payload or {}).get("primary_factors", []),
        }
        for r in rows
    ]
    return compare_investigations(serialized)


@router.get("/{investigation_id}")
def get_investigation(investigation_id: int, db: Session = Depends(get_db)):
    inv = db.query(Investigation).filter(Investigation.id == investigation_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return _serialize_investigation(inv, db, include_details=True)


@router.post("/{investigation_id}/refresh")
def refresh_investigation(
    investigation_id: int,
    background_tasks: BackgroundTasks,
    sync: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    inv = db.query(Investigation).filter(Investigation.id == investigation_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")
    if sync:
        inv = execute_investigation(db, inv.id)
    else:
        background_tasks.add_task(_run_bg_investigation, inv.id)
    return _serialize_investigation(inv, db, include_details=True)


@router.get("/{investigation_id}/pdf")
def export_investigation_pdf(investigation_id: int, db: Session = Depends(get_db)):
    inv = db.query(Investigation).filter(Investigation.id == investigation_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")
    pdf_bytes = generate_investigation_pdf(inv)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="StockPulse_{inv.symbol}_Report_{inv.id}.pdf"'},
    )
