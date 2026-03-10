"""
PDF generation service using reportlab.
Install: pip install reportlab
"""
import io
from datetime import datetime, timezone, timedelta
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

BRAND_BLUE = colors.HexColor("#3B4FE4")
BRAND_DARK = colors.HexColor("#0F172A")
BRAND_GRAY = colors.HexColor("#64748B")
BRAND_LIGHT = colors.HexColor("#F1F5F9")
RISK_RED    = colors.HexColor("#EF4444")
RISK_YELLOW = colors.HexColor("#F59E0B")
RISK_GREEN  = colors.HexColor("#10B981")

def generate_proposal_pdf(analysis: dict) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        rightMargin=20*mm, leftMargin=20*mm,
        topMargin=15*mm, bottomMargin=15*mm
    )

    styles = getSampleStyleSheet()
    story = []

    # ── Cover ──────────────────────────────────
    story.append(Spacer(1, 20*mm))
    story.append(Paragraph(
        f'<font color="#3B4FE4"><b>CLIENT INTELLIGENCE PLATFORM</b></font>',
        ParagraphStyle("brand", fontSize=10, alignment=TA_CENTER, textColor=BRAND_BLUE)
    ))
    story.append(Spacer(1, 6*mm))
    story.append(Paragraph(
        analysis.get("project_title", "Project Proposal"),
        ParagraphStyle("title", fontSize=28, alignment=TA_CENTER, textColor=BRAND_DARK,
                       fontName="Helvetica-Bold", spaceAfter=4*mm)
    ))
    story.append(Paragraph(
        f'Prepared for: {analysis.get("client_name", "Client")}',
        ParagraphStyle("subtitle", fontSize=13, alignment=TA_CENTER, textColor=BRAND_GRAY)
    ))
    story.append(Spacer(1, 4*mm))
    story.append(Paragraph(
        datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%B %d, %Y, %I:%M %p IST"),
        ParagraphStyle("date", fontSize=11, alignment=TA_CENTER, textColor=BRAND_GRAY)
    ))
    story.append(Spacer(1, 10*mm))
    story.append(HRFlowable(width="100%", thickness=2, color=BRAND_BLUE))
    story.append(Spacer(1, 8*mm))

    # ── Quick Stats ────────────────────────────
    risk = analysis.get("risk", {})
    scope = analysis.get("scope", {})
    proposal = analysis.get("proposal", {})
    benchmark = analysis.get("benchmark", {})

    risk_color = RISK_RED if risk.get("risk_label") == "high" else RISK_YELLOW if risk.get("risk_label") == "medium" else RISK_GREEN
    stats_data = [
        ["Budget", "Timeline", "Complexity", "Risk Score"],
        [
            f'${analysis.get("budget_usd", 0):,.0f}',
            f'{analysis.get("timeline_weeks", 0)} weeks',
            (scope.get("complexity_level") or "—").upper(),
            f'{risk.get("risk_score", 0)*100:.0f}%',
        ]
    ]
    stats_table = Table(stats_data, colWidths=[42*mm]*4)
    stats_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), BRAND_BLUE),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,0), 9),
        ("FONTSIZE", (0,1), (-1,1), 14),
        ("FONTNAME", (0,1), (-1,1), "Helvetica-Bold"),
        ("ALIGN", (0,0), (-1,-1), "CENTER"),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("ROWHEIGHT", (0,0), (-1,0), 8*mm),
        ("ROWHEIGHT", (0,1), (-1,1), 12*mm),
        ("BACKGROUND", (0,1), (-1,1), BRAND_LIGHT),
        ("GRID", (0,0), (-1,-1), 0.5, colors.white),
        ("ROUNDEDCORNERS", [3]),
    ]))
    story.append(stats_table)
    story.append(Spacer(1, 8*mm))

    def section_header(text):
        return Paragraph(text, ParagraphStyle(
            "sh", fontSize=13, fontName="Helvetica-Bold",
            textColor=BRAND_DARK, spaceBefore=6*mm, spaceAfter=3*mm,
            borderPad=2, leftIndent=0,
        ))

    def body(text):
        return Paragraph(text or "—", ParagraphStyle(
            "body", fontSize=10, textColor=BRAND_GRAY,
            leading=15, spaceAfter=2*mm
        ))

    # ── Executive Summary ──────────────────────
    story.append(section_header("Executive Summary"))
    story.append(HRFlowable(width="100%", thickness=1, color=BRAND_BLUE))
    story.append(Spacer(1, 2*mm))
    story.append(body(proposal.get("executive_summary") or scope.get("scope_summary", "")))

    # ── Scope & Deliverables ───────────────────
    story.append(section_header("Scope & Key Deliverables"))
    story.append(HRFlowable(width="100%", thickness=1, color=BRAND_BLUE))
    story.append(Spacer(1, 2*mm))
    for d in (scope.get("key_deliverables") or []):
        story.append(Paragraph(f"✓  {d}", ParagraphStyle("del", fontSize=10, textColor=BRAND_DARK, spaceAfter=1.5*mm, leftIndent=5*mm)))

    # ── Risk Assessment ────────────────────────
    story.append(section_header("Risk Assessment"))
    story.append(HRFlowable(width="100%", thickness=1, color=BRAND_BLUE))
    story.append(Spacer(1, 2*mm))
    risk_factors = risk.get("top_risk_factors") or []
    if risk_factors:
        rf_data = [["Risk Factor", "Impact", "Mitigation"]] + [
            [r["factor"], r["impact"].upper(), r["mitigation"]]
            for r in risk_factors
        ]
        rf_table = Table(rf_data, colWidths=[50*mm, 20*mm, 98*mm])
        rf_table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), BRAND_BLUE),
            ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE", (0,0), (-1,-1), 9),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [BRAND_LIGHT, colors.white]),
            ("GRID", (0,0), (-1,-1), 0.3, colors.lightgrey),
            ("VALIGN", (0,0), (-1,-1), "TOP"),
            ("PADDING", (0,0), (-1,-1), 4),
        ]))
        story.append(rf_table)

    # ── Architecture ───────────────────────────
    arch = analysis.get("architecture", {})
    story.append(section_header("Recommended Architecture"))
    story.append(HRFlowable(width="100%", thickness=1, color=BRAND_BLUE))
    story.append(Spacer(1, 2*mm))
    story.append(body(f"<b>Pattern:</b> {arch.get('architecture_pattern', '—')}"))
    story.append(body(arch.get("architecture_rationale", "")))

    # ── Competitor Benchmark ───────────────────
    if benchmark:
        story.append(section_header("Market Benchmarking"))
        story.append(HRFlowable(width="100%", thickness=1, color=BRAND_BLUE))
        story.append(Spacer(1, 2*mm))
        story.append(body(
            f"Market range for this engagement type: <b>${benchmark.get('market_min',0):,} – ${benchmark.get('market_max',0):,}</b>. "
            f"Our proposal at <b>${benchmark.get('our_budget',0):,.0f}</b> is {benchmark.get('position','—')} "
            f"({benchmark.get('variance_pct',0):+.1f}% vs market midpoint)."
        ))
        story.append(body(benchmark.get("insight", "")))

    # ── Milestones ─────────────────────────────
    milestones = proposal.get("milestones") or []
    if milestones:
        story.append(section_header("Project Milestones"))
        story.append(HRFlowable(width="100%", thickness=1, color=BRAND_BLUE))
        story.append(Spacer(1, 2*mm))
        ms_data = [["#", "Phase", "Duration", "Key Deliverables"]]
        for i, m in enumerate(milestones, 1):
            ms_data.append([
                str(i),
                m.get("phase", ""),
                f'{m.get("duration_weeks", "?")} weeks',
                ", ".join(m.get("deliverables", []))
            ])
        ms_table = Table(ms_data, colWidths=[8*mm, 45*mm, 22*mm, 93*mm])
        ms_table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), BRAND_BLUE),
            ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE", (0,0), (-1,-1), 9),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [BRAND_LIGHT, colors.white]),
            ("GRID", (0,0), (-1,-1), 0.3, colors.lightgrey),
            ("VALIGN", (0,0), (-1,-1), "TOP"),
            ("PADDING", (0,0), (-1,-1), 4),
        ]))
        story.append(ms_table)

    # ── Investment Summary ─────────────────────
    story.append(Spacer(1, 8*mm))
    inv_data = [
        ["Total Investment", f'${analysis.get("budget_usd", 0):,.0f}'],
        ["Timeline", f'{analysis.get("timeline_weeks", 0)} weeks'],
        ["Team Size", f'{analysis.get("team_size", 0)} professionals'],
        ["Daily Rate", f'${benchmark.get("our_daily_rate", 0):,}/day' if benchmark else "—"],
    ]
    inv_table = Table(inv_data, colWidths=[80*mm, 88*mm])
    inv_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), BRAND_DARK),
        ("TEXTCOLOR", (0,0), (0,-1), colors.white),
        ("TEXTCOLOR", (1,0), (1,-1), BRAND_BLUE),
        ("FONTNAME", (0,0), (-1,-1), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 11),
        ("ALIGN", (1,0), (1,-1), "RIGHT"),
        ("PADDING", (0,0), (-1,-1), 6),
        ("LINEBELOW", (0,0), (-1,-2), 0.5, colors.HexColor("#1E293B")),
    ]))
    story.append(inv_table)

    # ── Footer ─────────────────────────────────
    story.append(Spacer(1, 8*mm))
    story.append(HRFlowable(width="100%", thickness=1, color=BRAND_GRAY))
    story.append(Paragraph(
        "Generated by Client Intelligence Platform · Confidential",
        ParagraphStyle("footer", fontSize=8, textColor=BRAND_GRAY, alignment=TA_CENTER, spaceBefore=2*mm)
    ))

    doc.build(story)
    buffer.seek(0)
    return buffer.read()