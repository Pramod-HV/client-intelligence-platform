"""
Response schemas for the Client Intelligence Platform.
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any


class ScopeAnalysis(BaseModel):
    summary: str
    key_deliverables: List[str]
    complexity_level: str  # low / medium / high
    estimated_phases: int


class RiskFactor(BaseModel):
    factor: str
    impact: str  # low / medium / high
    mitigation: str


class RiskScoreResponse(BaseModel):
    risk_score: float = Field(..., description="Risk probability 0.0 - 1.0")
    risk_label: str = Field(..., description="low / medium / high")
    confidence: float
    top_risk_factors: List[RiskFactor]


class ArchitectureRecommendation(BaseModel):
    pattern: str
    components: List[str]
    rationale: str
    tech_stack: List[str]


class Milestone(BaseModel):
    phase: str
    duration_weeks: int
    deliverables: List[str]
    dependencies: List[str]


class ProposalSection(BaseModel):
    title: str
    content: str


class ProposalResponse(BaseModel):
    project_title: str
    executive_summary: str
    sections: List[ProposalSection]
    milestones: List[Milestone]
    total_estimated_weeks: int
    investment_summary: str
    generated_by: str = "Ollama/Mistral via LangGraph"


class SimilarProject(BaseModel):
    title: str
    similarity_score: float
    excerpt: str
    source: str
    metadata: Optional[Dict[str, Any]] = None


class SimilarProjectsResponse(BaseModel):
    query: str
    results: List[SimilarProject]
    total_found: int = Field(default=0)

    def __init__(self, **data):
        super().__init__(**data)
        self.total_found = len(self.results)


class AnalysisResponse(BaseModel):
    project_id: str
    title: str
    scope: ScopeAnalysis
    risk: RiskScoreResponse
    architecture: ArchitectureRecommendation
    similar_projects: List[SimilarProject]
    proposal: ProposalResponse
    agent_trace: List[str] = Field(
        default=[],
        description="Ordered list of agents that processed this request"
    )
    processing_time_seconds: float
