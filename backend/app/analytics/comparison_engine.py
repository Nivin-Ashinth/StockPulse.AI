from typing import Any, Dict, List


def compare_investigations(reports: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compare multiple historical investigation reports side by side."""
    if not reports:
        return {"count": 0, "items": [], "summary": "No investigations selected for comparison."}

    items = []
    for inv in reports:
        items.append({
            "id": inv["id"],
            "symbol": inv["symbol"],
            "company_name": inv["company_name"],
            "pct_change": inv.get("pct_change"),
            "movement_scope": inv.get("movement_scope"),
            "confidence_level": inv.get("confidence_level"),
            "confidence_score": inv.get("confidence_score"),
            "main_reason": inv.get("main_reason"),
            "created_at": inv.get("created_at"),
            "primary_factors": [f.get("factor_title") for f in (inv.get("primary_factors") or [])[:3]],
        })

    scopes = [i["movement_scope"] for i in items if i.get("movement_scope")]
    return {
        "count": len(items),
        "items": items,
        "summary": (
            f"Compared {len(items)} investigation reports. "
            f"Observed movement scopes: {', '.join(set(scopes)) if scopes else 'N/A'}."
        ),
    }
