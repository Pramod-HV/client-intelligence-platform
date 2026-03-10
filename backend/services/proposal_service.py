"""
Proposal Generation Service.
Standalone proposal generation using Ollama.
"""

from schemas.project import ProposalRequest
from schemas.response import ProposalResponse, ProposalSection, Milestone
from services.ollama_service import ollama_complete
from utils.logger import setup_logger

logger = setup_logger(__name__)


async def generate_proposal_service(payload: ProposalRequest) -> ProposalResponse:
    """Generate a structured proposal using Ollama LLM."""

    prompt = f"""Write a professional consulting proposal for this project.

Title: {payload.project_title}
Description: {payload.project_description}
Budget: ${payload.budget_usd:,.0f}
Timeline: {payload.timeline_weeks} weeks
Risk Level: {payload.risk_level or 'medium'}

Provide:
EXECUTIVE_SUMMARY: <summary>
APPROACH: <methodology>
INVESTMENT: <cost breakdown>

Also provide 3-5 milestones:
MILESTONE: Phase Name | <weeks> weeks | Deliverable1, Deliverable2 | Dependency
"""

    response = ollama_complete(prompt, max_tokens=1500)

    # Parse sections
    sections = []
    milestones = []
    executive_summary = f"Proposal for {payload.project_title}."
    section_keys = ["EXECUTIVE_SUMMARY", "APPROACH", "INVESTMENT"]

    current_section = None
    current_lines = []

    for line in response.strip().split('\n'):
        matched = False
        for key in section_keys:
            if line.startswith(f"{key}:"):
                if current_section and current_lines:
                    content = " ".join(current_lines).strip()
                    if current_section == "EXECUTIVE_SUMMARY":
                        executive_summary = content
                    else:
                        sections.append(ProposalSection(
                            title=current_section.replace("_", " ").title(),
                            content=content
                        ))
                current_section = key
                current_lines = [line.replace(f"{key}:", "").strip()]
                matched = True
                break

        if not matched and line.startswith("MILESTONE:"):
            parts = line.replace("MILESTONE:", "").split("|")
            if len(parts) >= 3:
                try:
                    dur = int(parts[1].strip().split()[0])
                except:
                    dur = payload.timeline_weeks // 3
                milestones.append(Milestone(
                    phase=parts[0].strip(),
                    duration_weeks=dur,
                    deliverables=[d.strip() for d in parts[2].split(",") if d.strip()],
                    dependencies=[parts[3].strip()] if len(parts) > 3 else [],
                ))
        elif current_section and not matched and line.strip():
            current_lines.append(line.strip())

    if current_section and current_lines:
        content = " ".join(current_lines).strip()
        if current_section == "EXECUTIVE_SUMMARY":
            executive_summary = content
        else:
            sections.append(ProposalSection(
                title=current_section.replace("_", " ").title(),
                content=content
            ))

    if not milestones:
        milestones = [
            Milestone(phase="Discovery", duration_weeks=2, deliverables=["Requirements document"], dependencies=[]),
            Milestone(phase="Development", duration_weeks=payload.timeline_weeks - 4, deliverables=["Working software"], dependencies=["Discovery"]),
            Milestone(phase="Deployment", duration_weeks=2, deliverables=["Production deployment"], dependencies=["Development"]),
        ]

    return ProposalResponse(
        project_title=payload.project_title,
        executive_summary=executive_summary,
        sections=sections,
        milestones=milestones,
        total_estimated_weeks=payload.timeline_weeks,
        investment_summary=f"Total: ${payload.budget_usd:,.0f}",
    )
