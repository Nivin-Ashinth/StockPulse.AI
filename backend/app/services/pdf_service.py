from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from app.models.entities import Investigation


def generate_investigation_pdf(inv: Investigation) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle("SPTitle", parent=styles["Title"], fontSize=18, textColor=colors.HexColor("#0f172a"))
    h2_style = ParagraphStyle("SPH2", parent=styles["Heading2"], fontSize=13, textColor=colors.HexColor("#1d4ed8"), spaceBefore=12)
    body_style = ParagraphStyle("SPBody", parent=styles["BodyText"], fontSize=9.5, leading=13)
    muted_style = ParagraphStyle("SPMuted", parent=styles["BodyText"], fontSize=8, textColor=colors.HexColor("#475569"))

    story = []
    story.append(Paragraph(f"StockPulse AI — Investigation Report #{inv.id}", title_style))
    story.append(Paragraph(f"<b>{inv.company_name} ({inv.symbol})</b> | Period: {inv.period} | Mode: {inv.data_mode.upper()}", body_style))
    story.append(Spacer(1, 8))

    pct_str = f"{inv.pct_change:+.2f}%" if inv.pct_change is not None else "N/A"
    summary_data = [
        ["Price", f"{inv.price_at_investigation or 'N/A'}", "Previous Close", f"{inv.previous_close or 'N/A'}"],
        ["Change %", pct_str, "Benchmark %", f"{inv.benchmark_pct_change or 'N/A'}%"],
        ["Scope", inv.movement_scope or "N/A", "Confidence", f"{inv.confidence_level or 'N/A'} ({inv.confidence_score or 0:.0%})"],
    ]
    tbl = Table(summary_data, colWidths=[90, 150, 100, 160])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 10))

    story.append(Paragraph("Executive Summary & Main Finding", h2_style))
    story.append(Paragraph(inv.main_reason or "N/A", body_style))
    story.append(Spacer(1, 4))
    story.append(Paragraph(inv.executive_summary or "", body_style))

    payload = inv.report_payload or {}
    factors = payload.get("primary_factors") or []
    if factors:
        story.append(Paragraph("Ranked Contributing Factors", h2_style))
        for f in factors[:6]:
            story.append(
                Paragraph(
                    f"<b>{f.get('rank', '')}. {f.get('factor_title')}</b> "
                    f"[{f.get('impact_direction')} | {f.get('evidence_strength')} | {f.get('fact_classification')}]<br/>"
                    f"{f.get('explanation')} <i>(Source: {f.get('source')})</i>",
                    body_style,
                )
            )
            story.append(Spacer(1, 4))

    scenarios = payload.get("future_scenarios") or {}
    if scenarios:
        story.append(Paragraph("Future Scenarios & Risk Watchpoints", h2_style))
        for key in ("bullish", "bearish", "neutral"):
            sc = scenarios.get(key)
            if not sc:
                continue
            conds = "; ".join(sc.get("conditions", []))
            story.append(Paragraph(f"<b>{sc.get('title', key.title())}</b>: {conds}", body_style))
            story.append(Spacer(1, 3))

    story.append(Spacer(1, 12))
    story.append(Paragraph(payload.get("disclaimer") or "Research & educational information only; not personalized investment advice.", muted_style))

    doc.build(story)
    return buffer.getvalue()
