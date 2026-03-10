"""
API Router - All endpoint definitions for the platform.
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
from schemas.project import (
    ProjectDescriptionInput,
    RiskScoreRequest,
    ProposalRequest,
    SimilarProjectsRequest,
)
from schemas.response import (
    AnalysisResponse,
    RiskScoreResponse,
    ProposalResponse,
    SimilarProjectsResponse,
)
from services.analysis_service import analyze_project_service
from services.risk_service import compute_risk_score
from services.proposal_service import generate_proposal_service
from rag.retriever import retrieve_similar_projects
from utils.logger import setup_logger

logger = setup_logger(__name__)

router = APIRouter()


@router.post("/analyze-project", response_model=AnalysisResponse, tags=["Analysis"])
async def analyze_project(payload: ProjectDescriptionInput):
    """
    Main analysis endpoint.
    Runs the full multi-agent pipeline:
    - Scope analysis
    - RAG retrieval
    - Risk scoring
    - Architecture planning
    - Proposal generation
    """
    try:
        logger.info(f"Received project analysis request: {payload.title}")
        result = await analyze_project_service(payload)
        return result
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/risk-score", response_model=RiskScoreResponse, tags=["Risk"])
async def risk_score(payload: RiskScoreRequest):
    """
    Standalone ML risk scoring endpoint.
    Returns risk probability, label, and contributing factors.
    """
    try:
        logger.info("Received risk scoring request.")
        result = compute_risk_score(payload)
        return result
    except Exception as e:
        logger.error(f"Risk scoring failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate-proposal", response_model=ProposalResponse, tags=["Proposal"])
async def generate_proposal(payload: ProposalRequest):
    """
    Standalone proposal generation endpoint.
    Uses Ollama LLM to generate structured proposal draft.
    """
    try:
        logger.info(f"Received proposal generation request for: {payload.project_title}")
        result = await generate_proposal_service(payload)
        return result
    except Exception as e:
        logger.error(f"Proposal generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/retrieve-similar-projects", response_model=SimilarProjectsResponse, tags=["RAG"])
async def get_similar_projects(query: str, top_k: int = 5):
    """
    Retrieve similar past projects using RAG vector search.
    Returns top-k similar project chunks with citations.
    """
    try:
        logger.info(f"RAG retrieval for query: {query}")
        results = retrieve_similar_projects(query=query, top_k=top_k)
        return SimilarProjectsResponse(query=query, results=results)
    except Exception as e:
        logger.error(f"RAG retrieval failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
