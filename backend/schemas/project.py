"""
Request schemas for the Client Intelligence Platform.
"""

from pydantic import BaseModel, Field
from typing import Optional, List


class ProjectDescriptionInput(BaseModel):
    """Full project analysis request payload."""
    title: str = Field(..., description="Project title", example="E-commerce Platform Rebuild")
    description: str = Field(
        ...,
        description="Detailed project description",
        example="Rebuild a legacy e-commerce platform to a modern microservices architecture using React and Node.js."
    )
    client_industry: str = Field(..., description="Industry vertical", example="Retail")
    budget_usd: float = Field(..., description="Estimated budget in USD", example=120000.0)
    timeline_weeks: int = Field(..., description="Project timeline in weeks", example=24)
    team_size: int = Field(..., description="Expected team size", example=6)
    technologies: List[str] = Field(
        default=[],
        description="Key technologies mentioned",
        example=["React", "Node.js", "PostgreSQL", "Docker"]
    )
    client_name: Optional[str] = Field(None, description="Client or company name")
    additional_notes: Optional[str] = Field(None, description="Any additional notes or constraints")


class RiskScoreRequest(BaseModel):
    """Standalone risk scoring request."""
    budget_usd: float = Field(..., example=120000.0)
    timeline_weeks: int = Field(..., example=24)
    team_size: int = Field(..., example=6)
    num_technologies: int = Field(..., example=4)
    client_industry: str = Field(..., example="Retail")
    has_legacy_integration: bool = Field(default=False, example=True)
    is_fixed_price: bool = Field(default=False, example=False)
    regulatory_requirements: bool = Field(default=False, example=False)


class ProposalRequest(BaseModel):
    """Standalone proposal generation request."""
    project_title: str = Field(..., example="E-commerce Platform Rebuild")
    project_description: str = Field(..., example="Full rebuild of legacy retail platform.")
    scope_summary: Optional[str] = Field(None, description="Pre-analyzed scope summary")
    risk_level: Optional[str] = Field(None, description="Pre-assessed risk level", example="medium")
    architecture_notes: Optional[str] = Field(None, description="Architecture recommendations")
    budget_usd: float = Field(..., example=120000.0)
    timeline_weeks: int = Field(..., example=24)


class SimilarProjectsRequest(BaseModel):
    """RAG retrieval request."""
    query: str = Field(..., example="microservices migration retail platform")
    top_k: int = Field(default=5, ge=1, le=20)
