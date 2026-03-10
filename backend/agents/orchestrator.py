"""
Multi-Agent Orchestration using LangGraph.

PERFORMANCE OPTIMIZED:
- ScopeAnalyzer: pure heuristics (instant, no LLM)
- RiskEvaluator: ML model only (instant, no LLM)
- ArchitectPlanner: template-based + RAG (fast, no LLM)
- ProposalStrategist: single Ollama call only if risk < high
- HighRiskReview: instant block, no LLM

Total time on CPU: ~15-30 seconds (vs 3+ minutes before)
"""

from typing import TypedDict, List, Optional, Annotated
from langgraph.graph import StateGraph, END
import operator
import logging
import time

from ml.risk_model import load_risk_model, predict_risk
from rag.retriever import retrieve_similar_projects
from services.ollama_service import ollama_complete
from utils.logger import setup_logger

logger = setup_logger(__name__)


# ─────────────────────────────────────────────
# Shared State Schema
# ─────────────────────────────────────────────

class AgentState(TypedDict):
    # Input
    project_title: str
    project_description: str
    client_industry: str
    budget_usd: float
    timeline_weeks: int
    team_size: int
    technologies: List[str]

    # Intermediate outputs
    scope_summary: Optional[str]
    key_deliverables: Optional[List[str]]
    complexity_level: Optional[str]
    estimated_phases: Optional[int]

    risk_score: Optional[float]
    risk_label: Optional[str]
    risk_confidence: Optional[float]
    top_risk_factors: Optional[List[dict]]

    architecture_pattern: Optional[str]
    architecture_components: Optional[List[str]]
    architecture_rationale: Optional[str]
    tech_stack: Optional[List[str]]

    similar_projects: Optional[List[dict]]
    proposal_draft: Optional[str]
    milestones: Optional[List[dict]]

    # Execution tracking
    agent_trace: Annotated[List[str], operator.add]
    errors: Annotated[List[str], operator.add]


# ─────────────────────────────────────────────
# Agent Node 1: Scope Analyzer (heuristic, no LLM)
# ─────────────────────────────────────────────

def scope_analyzer_node(state: AgentState) -> dict:
    """Fast heuristic scope analysis — no LLM call needed."""
    logger.info("ScopeAnalyzerAgent: Running fast heuristic analysis...")

    desc = state['project_description'].lower()
    budget = state['budget_usd']
    timeline = state['timeline_weeks']
    team = state['team_size']
    num_tech = len(state['technologies'])

    # Complexity score
    score = 0
    if budget > 150000: score += 1
    if timeline > 20: score += 1
    if team > 7: score += 1
    if num_tech > 5: score += 1
    if any(w in desc for w in ['legacy', 'migration', 'microservice', 'hipaa', 'compliance', 'integrate']): score += 1
    if any(w in desc for w in ['real-time', 'machine learning', 'ai ', ' ml ', 'blockchain']): score += 1

    complexity = "low" if score <= 1 else "high" if score >= 4 else "medium"
    phases = {"low": 3, "medium": 4, "high": 5}[complexity]

    # Build deliverables from description keywords
    deliverables = ["Requirements & discovery", "System architecture design"]
    if any(w in desc for w in ['api', 'backend', 'fastapi', 'node', 'django', 'flask']): deliverables.append("Backend API development")
    if any(w in desc for w in ['react', 'frontend', 'ui', 'dashboard', 'next.js', 'angular', 'vue']): deliverables.append("Frontend UI development")
    if any(w in desc for w in ['database', 'db', 'migration', 'postgresql', 'mysql', 'mongodb']): deliverables.append("Database design & migration")
    if any(w in desc for w in ['integration', 'integrate', 'emr', 'crm', 'erp', 'stripe', 'payment']): deliverables.append("Third-party integrations")
    if any(w in desc for w in ['hipaa', 'compliance', 'gdpr', 'sox', 'regulatory', 'audit']): deliverables.append("Compliance & security audit")
    if any(w in desc for w in ['deploy', 'kubernetes', 'docker', 'devops', 'ci/cd', 'pipeline']): deliverables.append("DevOps & CI/CD pipeline")
    if any(w in desc for w in ['mobile', 'ios', 'android', 'responsive']): deliverables.append("Mobile / responsive support")
    deliverables += ["QA & testing suite", "Production deployment & handover"]

    scope_summary = (
        f"This {complexity}-complexity engagement involves {state['project_description'][:150].rstrip()}... "
        f"Spanning {timeline} weeks with a team of {team} across {phases} structured phases."
    )

    logger.info(f"ScopeAnalyzerAgent: complexity={complexity}, phases={phases}, deliverables={len(deliverables)}")

    return {
        "scope_summary": scope_summary,
        "key_deliverables": deliverables[:8],
        "complexity_level": complexity,
        "estimated_phases": phases,
        "agent_trace": ["ScopeAnalyzerAgent"],
        "errors": [],
    }


# ─────────────────────────────────────────────
# Agent Node 2: Risk Evaluator (ML only, no LLM)
# ─────────────────────────────────────────────

def risk_evaluator_node(state: AgentState) -> dict:
    """ML-based risk scoring — no LLM call, runs in milliseconds."""
    logger.info("RiskEvaluatorAgent: Running ML risk evaluation...")

    desc = state["project_description"].lower()
    notes = state.get("additional_notes", "").lower()
    combined_text = desc + " " + notes

    has_legacy = int(any(w in combined_text for w in [
        "legacy", "migration", "existing system", "replace", "cutover",
        "integrate with", "integration with", "heritage system", "old system"
    ]))
    has_regulatory = int(any(w in combined_text for w in [
        "compliance", "regulatory", "regulation", "hipaa", "gdpr", "sox",
        "pci", "pci-dss", "finra", "sec", "audit", "jurisdiction",
        "legal", "sign-off", "sign off", "certif"
    ]))

    num_tech = len(state["technologies"])
    team = state["team_size"]
    tech_per_person = num_tech / max(team, 1)
    is_scope_overload = int(tech_per_person > 3 or (num_tech > 8 and state["timeline_weeks"] < 8))

    features = {
        "budget_usd": state["budget_usd"],
        "timeline_weeks": state["timeline_weeks"],
        "team_size": team,
        "num_technologies": num_tech,
        "client_industry": state["client_industry"],
        "has_legacy_integration": has_legacy,
        "is_fixed_price": is_scope_overload,
        "regulatory_requirements": has_regulatory,
    }

    try:
        risk_score, risk_label, confidence = predict_risk(features)
    except Exception as e:
        logger.warning(f"ML model fallback: {e}")
        risk_score, risk_label, confidence = 0.45, "medium", 0.70

    # Rule-based risk factors (no LLM needed)
    desc = state["project_description"].lower()
    risk_factors = []

    if state["timeline_weeks"] > 20:
        risk_factors.append({"factor": "Extended timeline", "impact": "medium", "mitigation": "Break into phased milestones with clear exit criteria"})
    if state["budget_usd"] > 150000:
        risk_factors.append({"factor": "High budget exposure", "impact": "medium", "mitigation": "Stage payment gates tied to milestone sign-off"})
    if any(w in desc for w in ['legacy', 'migration', 'existing system']):
        risk_factors.append({"factor": "Legacy system integration", "impact": "high", "mitigation": "Dedicate first sprint to integration discovery before committing to approach"})
    if any(w in desc for w in ['hipaa', 'compliance', 'regulatory', 'gdpr', 'sox']):
        risk_factors.append({"factor": "Regulatory compliance requirements", "impact": "high", "mitigation": "Engage compliance specialist from week 1; build compliance into every sprint"})
    if len(state["technologies"]) > 6:
        risk_factors.append({"factor": "Large technology stack", "impact": "medium", "mitigation": "Limit to proven stack; defer experimental technologies to phase 2"})
    if state["team_size"] < 3:
        risk_factors.append({"factor": "Small team size", "impact": "medium", "mitigation": "Identify contingency resources; define clear escalation path"})
    if any(w in desc for w in ['real-time', 'real time', 'streaming', 'websocket']):
        risk_factors.append({"factor": "Real-time system complexity", "impact": "medium", "mitigation": "Load test early; design for graceful degradation"})

    if not risk_factors:
        risk_factors.append({"factor": "Standard project complexity", "impact": "low", "mitigation": "Apply standard Agile project management practices"})

    logger.info(f"RiskEvaluatorAgent: score={risk_score:.3f}, label={risk_label}, confidence={confidence:.3f}")

    return {
        "risk_score": risk_score,
        "risk_label": risk_label,
        "risk_confidence": confidence,
        "top_risk_factors": risk_factors[:3],
        "agent_trace": ["RiskEvaluatorAgent"],
        "errors": [],
    }


# ─────────────────────────────────────────────
# Agent Node 3: Architect Planner (template + RAG, no LLM)
# ─────────────────────────────────────────────

ARCHITECTURE_PATTERNS = {
    "high": ("Microservices Architecture", ["API Gateway", "Auth Service", "Core Domain Services", "Frontend SPA", "Message Queue", "Monitoring Stack"]),
    "medium": ("Modular Monolith with Service Layer", ["REST API Backend", "Service Layer", "Database Layer", "Frontend Application", "Background Workers"]),
    "low": ("Layered MVC Architecture", ["Web Application", "Business Logic Layer", "Data Access Layer", "Frontend UI"]),
}

def architect_node(state: AgentState) -> dict:
    """Template-based architecture recommendation with RAG retrieval — no LLM call."""
    logger.info("ArchitectAgent: Running template-based architecture planning...")

    # RAG retrieval
    try:
        similar = retrieve_similar_projects(
            query=f"{state['project_title']} {state['project_description']}", top_k=3
        )
    except Exception as e:
        logger.warning(f"RAG retrieval failed: {e}")
        similar = []

    complexity = state.get("complexity_level", "medium")
    pattern, components = ARCHITECTURE_PATTERNS.get(complexity, ARCHITECTURE_PATTERNS["medium"])

    # Industry-specific adjustments
    industry = state.get("client_industry", "").lower()
    if "healthcare" in industry:
        components.append("HIPAA Audit Logging Service")
        rationale = f"{pattern} selected for {complexity} complexity. Healthcare industry requires strict data segregation and audit trails — microservices enable independent scaling of PHI-handling components."
    elif "finance" in industry:
        components.append("Compliance & Reporting Module")
        rationale = f"{pattern} selected for {complexity} complexity. Financial systems require SOX-compliant audit trails and strict data consistency — this pattern provides both."
    else:
        rationale = f"{pattern} selected based on {complexity} project complexity and a team of {state['team_size']}. This pattern provides clear separation of concerns and matches successful outcomes from similar past projects."

    tech_stack = state["technologies"] if state["technologies"] else ["React", "FastAPI", "PostgreSQL", "Docker"]

    logger.info(f"ArchitectAgent: pattern={pattern}, similar_projects={len(similar)}")

    return {
        "architecture_pattern": pattern,
        "architecture_components": components,
        "architecture_rationale": rationale,
        "tech_stack": tech_stack,
        "similar_projects": similar,
        "agent_trace": ["ArchitectAgent"],
        "errors": [],
    }


# ─────────────────────────────────────────────
# Agent Node 4: Proposal Strategist (single Ollama call)
# ─────────────────────────────────────────────

def proposal_strategist_node(state: AgentState) -> dict:
    """Generates proposal with a single focused Ollama call."""
    logger.info("ProposalStrategistAgent: Generating proposal (single LLM call)...")

    phases = state.get("estimated_phases", 4)
    weeks_per_phase = max(2, state["timeline_weeks"] // phases)

    prompt = f"""Write a consulting project proposal. Be concise and structured.

Project: {state['project_title']}
Industry: {state['client_industry']}
Budget: ${state['budget_usd']:,.0f} | Timeline: {state['timeline_weeks']} weeks | Team: {state['team_size']}
Scope: {state.get('scope_summary', '')[:200]}
Architecture: {state.get('architecture_pattern', 'Microservices')}
Risk: {state.get('risk_label', 'medium')}

Write ONLY these sections:
EXECUTIVE_SUMMARY: <2 sentences>
APPROACH: <2 sentences on methodology>
INVESTMENT: <1 sentence cost breakdown>
MILESTONE: Discovery & Planning | {weeks_per_phase} weeks | Requirements doc, Architecture ADR | None
MILESTONE: Core Development | {weeks_per_phase * 2} weeks | Working software, Unit tests | Discovery & Planning
MILESTONE: QA & Deployment | {weeks_per_phase} weeks | Production deployment, Handover docs | Core Development"""

    response = ollama_complete(prompt, max_tokens=600)

    # Parse
    sections = []
    milestones = []
    executive_summary = f"We are pleased to present this proposal for {state['project_title']}."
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
                        sections.append({"title": current_section.replace("_", " ").title(), "content": content})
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
                    dur = weeks_per_phase
                milestones.append({
                    "phase": parts[0].strip(),
                    "duration_weeks": dur,
                    "deliverables": [d.strip() for d in parts[2].split(",") if d.strip()],
                    "dependencies": [parts[3].strip()] if len(parts) > 3 and parts[3].strip() != "None" else [],
                })
        elif current_section and not matched and line.strip():
            current_lines.append(line.strip())

    if current_section and current_lines:
        content = " ".join(current_lines).strip()
        if current_section == "EXECUTIVE_SUMMARY":
            executive_summary = content
        else:
            sections.append({"title": current_section.replace("_", " ").title(), "content": content})

    # Fallback milestones if parsing failed
    if not milestones:
        phase_names = ["Discovery & Planning", "Design & Architecture", "Core Development", "QA & Deployment"]
        for i in range(min(phases, len(phase_names))):
            milestones.append({
                "phase": phase_names[i],
                "duration_weeks": weeks_per_phase,
                "deliverables": [f"{phase_names[i]} deliverables"],
                "dependencies": [phase_names[i-1]] if i > 0 else [],
            })

    logger.info(f"ProposalStrategistAgent: {len(sections)} sections, {len(milestones)} milestones")

    return {
        "proposal_draft": executive_summary,
        "milestones": milestones,
        "agent_trace": ["ProposalStrategistAgent"],
        "errors": [],
    }


# ─────────────────────────────────────────────
# Agent Node: High Risk Review (instant block)
# ─────────────────────────────────────────────

def high_risk_review_node(state: AgentState) -> dict:
    """Blocks proposal when risk is HIGH. No LLM call — instant."""
    logger.warning(f"HighRiskReviewNode: BLOCKING proposal. Score={state.get('risk_score', 0):.2f}")

    risk_factors = state.get("top_risk_factors") or []
    factor_list = "\n".join([
        f"  • {r['factor']} (Impact: {r['impact'].upper()}) — {r['mitigation']}"
        for r in risk_factors
    ])

    blocked_message = (
        f"⚠️ PROPOSAL BLOCKED — HIGH RISK PROJECT\n\n"
        f"This project scored {state.get('risk_score', 0):.0%} risk "
        f"(confidence: {state.get('risk_confidence', 0):.0%}), exceeding the acceptable threshold.\n\n"
        f"Critical risks requiring review:\n\n{factor_list}\n\n"
        f"Recommended actions:\n"
        f"  1. Schedule a risk review meeting with the client\n"
        f"  2. Obtain written acknowledgement of identified risks\n"
        f"  3. Define concrete mitigation plans for each HIGH impact factor\n"
        f"  4. Resubmit with updated scope, timeline, or budget to reduce risk below 65%"
    )

    return {
        "proposal_draft": blocked_message,
        "milestones": [],
        "agent_trace": ["HighRiskReviewNode — BLOCKED"],
        "errors": [f"Proposal blocked: HIGH risk ({state.get('risk_score', 0):.0%})"],
    }


# ─────────────────────────────────────────────
# Conditional Edge Logic
# ─────────────────────────────────────────────

def should_continue_after_scope(state: AgentState) -> str:
    return "risk_evaluator"


def should_continue_after_risk(state: AgentState) -> str:
    risk_label = state.get("risk_label", "medium")
    risk_score = state.get("risk_score", 0.0)
    if risk_label == "high":
        logger.warning(f"HIGH risk (score={risk_score:.2f}) — routing to high_risk_review.")
        return "high_risk_review"
    logger.info(f"Risk acceptable (label={risk_label}, score={risk_score:.2f}) — proceeding to architect.")
    return "architect"


# ─────────────────────────────────────────────
# Build LangGraph
# ─────────────────────────────────────────────

def build_agent_graph() -> StateGraph:
    """
    Flow (normal):   scope → risk → architect → proposal → END
    Flow (high risk): scope → risk → high_risk_review → END
    """
    graph = StateGraph(AgentState)

    graph.add_node("scope_analyzer", scope_analyzer_node)
    graph.add_node("risk_evaluator", risk_evaluator_node)
    graph.add_node("architect", architect_node)
    graph.add_node("proposal_strategist", proposal_strategist_node)
    graph.add_node("high_risk_review", high_risk_review_node)

    graph.set_entry_point("scope_analyzer")

    graph.add_conditional_edges("scope_analyzer", should_continue_after_scope, {"risk_evaluator": "risk_evaluator"})
    graph.add_conditional_edges("risk_evaluator", should_continue_after_risk, {
        "architect": "architect",
        "high_risk_review": "high_risk_review",
    })
    graph.add_edge("architect", "proposal_strategist")
    graph.add_edge("proposal_strategist", END)
    graph.add_edge("high_risk_review", END)

    return graph.compile()


_agent_graph = None

def get_agent_graph():
    global _agent_graph
    if _agent_graph is None:
        _agent_graph = build_agent_graph()
    return _agent_graph


async def run_agent_pipeline(project_data: dict) -> tuple:
    graph = get_agent_graph()

    initial_state: AgentState = {
        "project_title": project_data.get("title", "Untitled Project"),
        "project_description": project_data.get("description", ""),
        "client_industry": project_data.get("client_industry", "Technology"),
        "budget_usd": project_data.get("budget_usd", 50000.0),
        "timeline_weeks": project_data.get("timeline_weeks", 12),
        "team_size": project_data.get("team_size", 4),
        "technologies": project_data.get("technologies", []),
        "scope_summary": None, "key_deliverables": None,
        "complexity_level": None, "estimated_phases": None,
        "risk_score": None, "risk_label": None,
        "risk_confidence": None, "top_risk_factors": None,
        "architecture_pattern": None, "architecture_components": None,
        "architecture_rationale": None, "tech_stack": None,
        "similar_projects": None, "proposal_draft": None, "milestones": None,
        "agent_trace": [], "errors": [],
    }

    logger.info(f"Starting pipeline: {initial_state['project_title']}")
    start_time = time.time()
    final_state = await graph.ainvoke(initial_state)
    elapsed = time.time() - start_time
    logger.info(f"Pipeline done in {elapsed:.2f}s. Trace: {final_state.get('agent_trace', [])}")

    return final_state, elapsed