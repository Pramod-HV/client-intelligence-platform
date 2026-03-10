"""
Analysis Service - Orchestrates the full multi-agent pipeline.
"""

import uuid
import time
from schemas.project import ProjectDescriptionInput
from schemas.response import (
    AnalysisResponse, ScopeAnalysis, RiskScoreResponse, RiskFactor,
    ArchitectureRecommendation, Milestone, ProposalResponse, ProposalSection, SimilarProject
)
from agents.orchestrator import run_agent_pipeline
from utils.logger import setup_logger

logger = setup_logger(__name__)


async def analyze_project_service(payload: ProjectDescriptionInput) -> AnalysisResponse:
    """
    Runs the complete multi-agent analysis pipeline.
    """
    project_data = payload.model_dump()
    project_id = str(uuid.uuid4())[:8]

    logger.info(f"Starting full analysis pipeline [ID: {project_id}]")
    start_time = time.time()

    final_state, elapsed = await run_agent_pipeline(project_data)

    # ── Scope ──
    scope = ScopeAnalysis(
        summary=final_state.get("scope_summary") or "Scope analysis completed.",
        key_deliverables=final_state.get("key_deliverables") or [],
        complexity_level=final_state.get("complexity_level") or "medium",
        estimated_phases=final_state.get("estimated_phases") or 3,
    )

    # ── Risk ──
    risk_factors = [
        RiskFactor(**rf) for rf in (final_state.get("top_risk_factors") or [])
    ]
    risk = RiskScoreResponse(
        risk_score=final_state.get("risk_score") or 0.5,
        risk_label=final_state.get("risk_label") or "medium",
        confidence=final_state.get("risk_confidence") or 0.7,
        top_risk_factors=risk_factors,
    )

    # ── Architecture ──
    architecture = ArchitectureRecommendation(
        pattern=final_state.get("architecture_pattern") or "Microservices",
        components=final_state.get("architecture_components") or [],
        rationale=final_state.get("architecture_rationale") or "",
        tech_stack=final_state.get("tech_stack") or payload.technologies,
    )

    # ── Similar Projects ──
    similar_projects = [
        SimilarProject(**sp) for sp in (final_state.get("similar_projects") or [])
    ]

    # ── Milestones ──
    milestones = [
        Milestone(**m) for m in (final_state.get("milestones") or [])
    ]

    # ── Proposal ──
    proposal = ProposalResponse(
        project_title=payload.title,
        executive_summary=final_state.get("proposal_draft") or f"Proposal for {payload.title}.",
        sections=[
            ProposalSection(title="Approach", content="Iterative delivery with bi-weekly milestones."),
            ProposalSection(title="Team Structure", content=f"Dedicated team of {payload.team_size} professionals."),
            ProposalSection(title="Investment", content=f"Total investment: ${payload.budget_usd:,.0f} over {payload.timeline_weeks} weeks."),
        ],
        milestones=milestones,
        total_estimated_weeks=payload.timeline_weeks,
        investment_summary=f"${payload.budget_usd:,.0f} across {len(milestones)} milestones.",
    )

    total_time = time.time() - start_time

    return AnalysisResponse(
        project_id=project_id,
        title=payload.title,
        scope=scope,
        risk=risk,
        architecture=architecture,
        similar_projects=similar_projects,
        proposal=proposal,
        agent_trace=final_state.get("agent_trace") or [],
        processing_time_seconds=round(total_time, 2),
    )
