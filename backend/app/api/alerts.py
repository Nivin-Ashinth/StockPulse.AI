from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.api.deps import get_active_user
from app.database.session import get_db
from app.models.entities import Notification, User, UserAlert
from app.schemas.api import AlertCreate

router = APIRouter(tags=["Alerts & Notifications"])


@router.get("/alerts")
def get_alerts(user: User = Depends(get_active_user), db: Session = Depends(get_db)):
    rows = db.query(UserAlert).filter(UserAlert.user_id == user.id).order_by(UserAlert.id.desc()).all()
    return {
        "alerts": [
            {
                "id": a.id,
                "symbol": a.symbol,
                "alert_type": a.alert_type,
                "threshold_value": a.threshold_value,
                "is_active": a.is_active,
                "created_at": a.created_at.isoformat(),
            }
            for a in rows
        ]
    }


@router.post("/alerts")
def create_alert(payload: AlertCreate, user: User = Depends(get_active_user), db: Session = Depends(get_db)):
    row = UserAlert(
        user_id=user.id,
        symbol=payload.symbol.upper().strip(),
        alert_type=payload.alert_type,
        threshold_value=payload.threshold_value,
        is_active=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "symbol": row.symbol,
        "alert_type": row.alert_type,
        "threshold_value": row.threshold_value,
        "is_active": row.is_active,
    }


@router.delete("/alerts/{alert_id}")
def delete_alert(alert_id: int, user: User = Depends(get_active_user), db: Session = Depends(get_db)):
    row = db.query(UserAlert).filter(UserAlert.id == alert_id, UserAlert.user_id == user.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Alert not found")
    db.delete(row)
    db.commit()
    return {"message": "Alert deleted"}


@router.get("/notifications")
def get_notifications(db: Session = Depends(get_db)):
    rows = db.query(Notification).order_by(Notification.created_at.desc()).limit(25).all()
    return {
        "notifications": [
            {
                "id": n.id,
                "symbol": n.symbol,
                "title": n.title,
                "message": n.message,
                "severity": n.severity,
                "investigation_id": n.investigation_id,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ]
    }


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int, db: Session = Depends(get_db)):
    row = db.query(Notification).filter(Notification.id == notification_id).first()
    if row:
        row.is_read = True
        db.commit()
    return {"ok": True}
