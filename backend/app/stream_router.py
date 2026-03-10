"""
Server-Sent Events streaming endpoint.
Streams agent progress in real-time to the frontend.
"""
import asyncio
import json
import time
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Optional
from fastapi.responses import Response

from agents.orchestrator import (
    scope_analyzer_node, risk_evaluator_node,
    architect_node, proposal_strategist_node, high_risk_review_node,
    AgentState
)
from services.benchmark_service import get_benchmark
from services.pdf_service import generate_proposal_pdf
from utils.logger import setup_logger

logger = setup_logger(__name__)
router = APIRouter()


class StreamRequest(BaseModel):
    title: str
    description: str
    client_name: Optional[str] = ""
    client_industry: str = "Technology"
    budget_usd: float = 100000
    timeline_weeks: int = 12
    team_size: int = 5
    technologies: List[str] = []
    additional_notes: Optional[str] = ""


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("/stream-analyze")
async def stream_analyze(request: StreamRequest):
    """
    Streams agent execution progress via Server-Sent Events.
    Frontend connects with EventSource and receives live updates.
    """
    async def generate():
        state: AgentState = {
            "project_title": request.title,
            "project_description": request.description,
            "client_industry": request.client_industry,
            "budget_usd": request.budget_usd,
            "timeline_weeks": request.timeline_weeks,
            "team_size": request.team_size,
            "technologies": request.technologies,
            "scope_summary": None, "key_deliverables": None,
            "complexity_level": None, "estimated_phases": None,
            "risk_score": None, "risk_label": None,
            "risk_confidence": None, "top_risk_factors": None,
            "architecture_pattern": None, "architecture_components": None,
            "architecture_rationale": None, "tech_stack": None,
            "similar_projects": None, "proposal_draft": None, "milestones": None,
            "agent_trace": [], "errors": [],
        }

        total_start = time.time()

        # ── Agent 1: Scope ──────────────────────
        yield sse("agent_start", {"agent": "ScopeAnalyzerAgent", "message": "Analyzing project scope and complexity..."})
        await asyncio.sleep(0.05)
        t = time.time()
        result = scope_analyzer_node(state)
        state.update(result)
        yield sse("agent_done", {
            "agent": "ScopeAnalyzerAgent",
            "duration_ms": round((time.time() - t) * 1000),
            "data": {
                "complexity": state["complexity_level"],
                "phases": state["estimated_phases"],
                "deliverables_count": len(state["key_deliverables"] or []),
            }
        })
        await asyncio.sleep(0.05)

        # ── Agent 2: Risk ───────────────────────
        yield sse("agent_start", {"agent": "RiskEvaluatorAgent", "message": "Scoring project risk across 10+ dimensions..."})
        await asyncio.sleep(0.05)
        t = time.time()
        result = risk_evaluator_node(state)
        state.update(result)

        # Build SHAP-style feature explanation
        explanation = build_risk_explanation(state)
        yield sse("agent_done", {
            "agent": "RiskEvaluatorAgent",
            "duration_ms": round((time.time() - t) * 1000),
            "data": {
                "risk_score": state["risk_score"],
                "risk_label": state["risk_label"],
                "risk_confidence": state["risk_confidence"],
                "top_risk_factors": state["top_risk_factors"],
                "explanation": explanation,
            }
        })
        await asyncio.sleep(0.05)

        # ── High Risk Block ─────────────────────
        if state.get("risk_label") == "high":
            yield sse("agent_start", {"agent": "HighRiskReviewAgent", "message": "⚠️ HIGH RISK detected — generating block report..."})
            await asyncio.sleep(0.1)
            t = time.time()
            result = high_risk_review_node(state)
            state.update(result)
            yield sse("agent_done", {
                "agent": "HighRiskReviewAgent",
                "duration_ms": round((time.time() - t) * 1000),
                "data": {"blocked": True, "message": state["proposal_draft"]}
            })
            yield sse("complete", {
                "blocked": True,
                "total_ms": round((time.time() - total_start) * 1000),
                "state": _serialize_state(state, request),
            })
            return

        # ── Agent 3: Architect ──────────────────
        yield sse("agent_start", {"agent": "ArchitectAgent", "message": "Retrieving similar projects & designing architecture..."})
        await asyncio.sleep(0.05)
        t = time.time()
        result = architect_node(state)
        state.update(result)
        yield sse("agent_done", {
            "agent": "ArchitectAgent",
            "duration_ms": round((time.time() - t) * 1000),
            "data": {
                "pattern": state["architecture_pattern"],
                "components": state["architecture_components"],
                "similar_count": len(state["similar_projects"] or []),
            }
        })
        await asyncio.sleep(0.05)

        # ── Agent 4: Proposal ───────────────────
        yield sse("agent_start", {"agent": "ProposalStrategistAgent", "message": "Generating proposal with Mistral LLM..."})
        await asyncio.sleep(0.05)
        t = time.time()
        result = proposal_strategist_node(state)
        state.update(result)
        yield sse("agent_done", {
            "agent": "ProposalStrategistAgent",
            "duration_ms": round((time.time() - t) * 1000),
            "data": {
                "milestones": len(state["milestones"] or []),
                "proposal_length": len(state["proposal_draft"] or ""),
            }
        })

        # ── Benchmark ───────────────────────────
        yield sse("agent_start", {"agent": "BenchmarkAgent", "message": "Comparing against industry rate cards..."})
        await asyncio.sleep(0.05)
        t = time.time()
        benchmark = get_benchmark(
            industry=request.client_industry,
            complexity=state.get("complexity_level", "medium"),
            budget=request.budget_usd,
            timeline_weeks=request.timeline_weeks,
            team_size=request.team_size,
        )
        yield sse("agent_done", {
            "agent": "BenchmarkAgent",
            "duration_ms": round((time.time() - t) * 1000),
            "data": benchmark,
        })

        # ── Complete ─────────────────────────────
        yield sse("complete", {
            "blocked": False,
            "total_ms": round((time.time() - total_start) * 1000),
            "state": _serialize_state(state, request),
            "benchmark": benchmark,
            "explanation": explanation,
        })

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        }
    )


def build_risk_explanation(state: AgentState) -> list:
    """Build SHAP-style feature contribution breakdown."""
    budget = state["budget_usd"]
    timeline = state["timeline_weeks"]
    team = state["team_size"]
    tech_count = len(state["technologies"])
    desc = state["project_description"].lower()

    features = []

    # Budget contribution
    budget_contrib = min(0.25, (budget - 50000) / 600000)
    features.append({"feature": f"Budget (${budget:,.0f})", "contribution": round(budget_contrib, 3), "direction": "risk" if budget_contrib > 0.1 else "safe"})

    # Timeline contribution
    tl_contrib = min(0.20, max(0, (timeline - 8) / 100))
    features.append({"feature": f"Timeline ({timeline}w)", "contribution": round(tl_contrib, 3), "direction": "risk" if tl_contrib > 0.08 else "safe"})

    # Team size (small teams = risk)
    team_contrib = max(0, (5 - team) * 0.03) if team < 5 else 0
    features.append({"feature": f"Team Size ({team})", "contribution": round(team_contrib, 3), "direction": "risk" if team_contrib > 0.05 else "safe"})

    # Tech stack complexity
    tech_contrib = min(0.15, tech_count * 0.02)
    features.append({"feature": f"Tech Stack ({tech_count} techs)", "contribution": round(tech_contrib, 3), "direction": "risk" if tech_count > 6 else "safe"})

    # Legacy/compliance flag
    legacy = any(w in desc for w in ['legacy', 'migration', 'existing'])
    compliance = any(w in desc for w in ['hipaa', 'compliance', 'gdpr', 'sox'])
    if legacy:
        features.append({"feature": "Legacy Integration", "contribution": 0.18, "direction": "risk"})
    if compliance:
        features.append({"feature": "Regulatory Compliance", "contribution": 0.16, "direction": "risk"})
    if not legacy and not compliance:
        features.append({"feature": "No Legacy / Compliance", "contribution": -0.05, "direction": "safe"})

    # Industry risk
    industry_risk = {"healthcare": 0.12, "finance": 0.14, "telecom": 0.10}.get(state["client_industry"].lower(), 0.04)
    features.append({"feature": f"Industry ({state['client_industry']})", "contribution": round(industry_risk, 3), "direction": "risk" if industry_risk > 0.08 else "safe"})

    features.sort(key=lambda x: x["contribution"], reverse=True)
    return features


def _serialize_state(state: AgentState, request: StreamRequest) -> dict:
    return {
        "project_title": request.title,
        "client_name": request.client_name,
        "client_industry": request.client_industry,
        "budget_usd": request.budget_usd,
        "timeline_weeks": request.timeline_weeks,
        "team_size": request.team_size,
        "technologies": request.technologies,
        "scope": {
            "scope_summary": state.get("scope_summary"),
            "key_deliverables": state.get("key_deliverables"),
            "complexity_level": state.get("complexity_level"),
            "estimated_phases": state.get("estimated_phases"),
        },
        "risk": {
            "risk_score": state.get("risk_score"),
            "risk_label": state.get("risk_label"),
            "risk_confidence": state.get("risk_confidence"),
            "top_risk_factors": state.get("top_risk_factors"),
        },
        "architecture": {
            "architecture_pattern": state.get("architecture_pattern"),
            "architecture_components": state.get("architecture_components"),
            "architecture_rationale": state.get("architecture_rationale"),
            "tech_stack": state.get("tech_stack"),
        },
        "similar_projects": state.get("similar_projects"),
        "proposal": {
            "executive_summary": state.get("proposal_draft"),
            "milestones": state.get("milestones"),
        },
        "agent_trace": state.get("agent_trace"),
        "errors": state.get("errors"),
    }

@router.post("/export-pdf")
async def export_pdf(data: dict):
    pdf_bytes = generate_proposal_pdf(data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="proposal.pdf"'}
    )