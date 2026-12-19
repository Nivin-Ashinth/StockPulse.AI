from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from typing import Optional


@dataclass
class MovementDetectionResult:
    symbol: str
    is_significant: bool
    movement_type: str  # Sudden Upward Movement | Sudden Downward Movement | Unusual Volume | Gap Up | Gap Down | Breakout | Breakdown | Normal Session
    current_price: float
    previous_close: float
    price_change: float
    pct_change: float
    volume: float
    avg_volume: float
    volume_ratio: float
    threshold_triggered: str
    event_fingerprint: str
    detected_at: datetime


def classify_movement(
    symbol: str,
    current_price: float,
    previous_close: float,
    volume: float,
    avg_volume: Optional[float],
    open_price: Optional[float] = None,
    pct_threshold: float = 3.0,
    volume_multiplier: float = 2.0,
    is_breakout: bool = False,
    is_breakdown: bool = False,
) -> MovementDetectionResult:
    now = datetime.now(timezone.utc)
    prev = previous_close if previous_close and previous_close > 0 else current_price
    price_change = round(current_price - prev, 4)
    pct_change = round((price_change / prev) * 100.0, 2) if prev > 0 else 0.0

    avg_vol = avg_volume if avg_volume and avg_volume > 0 else max(volume, 1.0)
    volume_ratio = round(volume / avg_vol, 2) if avg_vol > 0 else 1.0

    gap_pct = ((open_price - prev) / prev) * 100.0 if (open_price and prev > 0) else 0.0

    triggers = []
    movement_type = "Normal Session"

    if gap_pct >= pct_threshold:
        movement_type = "Gap Up"
        triggers.append(f"gap_up>={pct_threshold}%")
    elif gap_pct <= -pct_threshold:
        movement_type = "Gap Down"
        triggers.append(f"gap_down<=-{pct_threshold}%")

    if pct_change >= pct_threshold:
        movement_type = "Sudden Upward Movement" if movement_type == "Normal Session" else movement_type
        triggers.append(f"price_move>=+{pct_threshold}%")
    elif pct_change <= -pct_threshold:
        movement_type = "Sudden Downward Movement" if movement_type == "Normal Session" else movement_type
        triggers.append(f"price_move<=-{pct_threshold}%")

    if volume_ratio >= volume_multiplier:
        if movement_type == "Normal Session":
            movement_type = "Unusual Volume"
        triggers.append(f"volume>={volume_multiplier}x_avg")

    if is_breakout:
        if movement_type == "Normal Session":
            movement_type = "Breakout"
        triggers.append("technical_breakout")
    elif is_breakdown:
        if movement_type == "Normal Session":
            movement_type = "Breakdown"
        triggers.append("technical_breakdown")

    is_significant = len(triggers) > 0
    session_date = now.strftime("%Y-%m-%d")
    raw_fp = f"{symbol}:{session_date}:{movement_type}:{round(pct_change, 1)}"
    fingerprint = hashlib.sha256(raw_fp.encode("utf-8")).hexdigest()[:32]

    return MovementDetectionResult(
        symbol=symbol,
        is_significant=is_significant,
        movement_type=movement_type,
        current_price=round(current_price, 2),
        previous_close=round(prev, 2),
        price_change=round(price_change, 2),
        pct_change=pct_change,
        volume=volume,
        avg_volume=avg_vol,
        volume_ratio=volume_ratio,
        threshold_triggered=", ".join(triggers) if triggers else "Manual / Below Threshold",
        event_fingerprint=fingerprint,
        detected_at=now,
    )
