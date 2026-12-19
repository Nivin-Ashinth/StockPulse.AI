from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.schemas.api import ChatRequest
from app.services.chat_service import answer_financial_query

router = APIRouter(prefix="/chat", tags=["AI Chat Assistant"])


@router.post("")
def chat_query(payload: ChatRequest, db: Session = Depends(get_db)):
    return answer_financial_query(db, payload.question)
