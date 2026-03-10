"""
Ollama LLM Service.

Provides a unified interface for local LLM inference via Ollama.
Supports Mistral, Llama 3, and other Ollama-compatible models.
Falls back to a mock response if Ollama is unavailable (for dev/test).
"""

import os
import json
import time
import requests
from typing import Optional

from utils.logger import setup_logger

logger = setup_logger(__name__)

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "120"))
OLLAMA_ENABLED = os.getenv("OLLAMA_ENABLED", "true").lower() == "true"


def ollama_complete(
    prompt: str,
    model: Optional[str] = None,
    max_tokens: int = 1000,
    temperature: float = 0.3,
    system_prompt: Optional[str] = None,
) -> str:
    """
    Send a completion request to Ollama.
    
    Args:
        prompt: The user prompt
        model: Model name (default from env: OLLAMA_MODEL)
        max_tokens: Maximum response tokens
        temperature: Sampling temperature (lower = more deterministic)
        system_prompt: Optional system message

    Returns:
        Generated text string
    """
    if not OLLAMA_ENABLED:
        logger.warning("Ollama disabled. Returning mock response.")
        return _mock_response(prompt)

    model = model or OLLAMA_MODEL
    url = f"{OLLAMA_HOST}/api/generate"

    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens,
        },
    }

    if system_prompt:
        payload["system"] = system_prompt

    try:
        logger.debug(f"Sending prompt to Ollama ({model}), length={len(prompt)}")
        start = time.time()
        response = requests.post(url, json=payload, timeout=OLLAMA_TIMEOUT)
        response.raise_for_status()
        elapsed = time.time() - start

        data = response.json()
        result = data.get("response", "")
        logger.info(f"Ollama response received in {elapsed:.2f}s ({len(result)} chars)")
        return result

    except requests.exceptions.ConnectionError:
        logger.warning(f"Cannot connect to Ollama at {OLLAMA_HOST}. Using mock response.")
        return _mock_response(prompt)
    except requests.exceptions.Timeout:
        logger.error(f"Ollama request timed out after {OLLAMA_TIMEOUT}s. Using mock response.")
        return _mock_response(prompt)
    except Exception as e:
        logger.error(f"Ollama error: {e}. Using mock response.")
        return _mock_response(prompt)


def check_ollama_health() -> dict:
    """Check if Ollama service is available and which models are loaded."""
    try:
        response = requests.get(f"{OLLAMA_HOST}/api/tags", timeout=5)
        if response.status_code == 200:
            models = [m["name"] for m in response.json().get("models", [])]
            return {"status": "healthy", "models": models, "host": OLLAMA_HOST}
        return {"status": "error", "code": response.status_code}
    except Exception as e:
        return {"status": "unavailable", "error": str(e), "host": OLLAMA_HOST}


def _mock_response(prompt: str) -> str:
    """
    Returns deterministic mock responses based on prompt content.
    Used for development and testing when Ollama is unavailable.
    """
    prompt_lower = prompt.lower()

    if "scope_summary" in prompt_lower or "scope analyst" in prompt_lower:
        return """SCOPE_SUMMARY: This project involves building a comprehensive software solution to address the client's specific business needs, requiring full-stack development across multiple integrated components.
DELIVERABLES: Requirements specification | System architecture document | Backend API development | Frontend UI implementation | Database schema and setup | API integration layer | QA and testing suite | Deployment and DevOps setup
COMPLEXITY: medium
PHASES: 4"""

    elif "risk analyst" in prompt_lower or "risk factors" in prompt_lower:
        return """RISK: Scope creep and changing requirements | IMPACT: high | MITIGATION: Implement formal change request process with sign-off gates
RISK: Technical integration complexity | IMPACT: medium | MITIGATION: Conduct integration spike in phase 1 before committing to approach
RISK: Resource and timeline pressure | IMPACT: medium | MITIGATION: Build 15% buffer into timeline; identify contingency resources"""

    elif "software architect" in prompt_lower or "architecture" in prompt_lower:
        return """PATTERN: Layered Microservices Architecture
COMPONENTS: API Gateway / Load Balancer | Authentication Service | Core Business Logic Service | Data Access Layer | Frontend SPA | Background Job Worker | Monitoring Stack
RATIONALE: Given the project complexity and team size, a microservices approach provides clear separation of concerns and independent deployability. This pattern matches successful outcomes from similar past projects.
TECH_STACK: React | FastAPI | PostgreSQL | Redis | Docker | Kubernetes | GitHub Actions"""

    elif "proposal strategist" in prompt_lower or "executive_summary" in prompt_lower:
        return """EXECUTIVE_SUMMARY: We are pleased to present this comprehensive project proposal. Our team brings deep expertise in delivering similar solutions and is committed to delivering measurable business value within your defined timeline and budget constraints.
APPROACH: Our methodology follows an iterative delivery model with two-week sprints and regular stakeholder demos. We will begin with a thorough discovery phase to validate requirements before committing to technical implementation, reducing rework risk significantly.
TEAM_STRUCTURE: The engagement will be led by a Project Manager supported by a Tech Lead, two Senior Engineers, a QA Engineer, and a DevOps Specialist. All team members have been pre-vetted and are available for the full project duration.
RISK_MANAGEMENT: We have identified and planned mitigations for the key risks in this engagement. Our risk register will be reviewed bi-weekly and escalation paths are clearly defined to ensure no risk goes unaddressed.
INVESTMENT: The total investment of ${budget:,.0f} covers all development, testing, and deployment activities. Payment is structured across four milestone gates to align cost with delivered value and reduce financial exposure for both parties.
MILESTONE: Discovery & Requirements | 3 weeks | Signed requirements document, Architecture decision record, Project kick-off | None
MILESTONE: Design & Architecture | 4 weeks | System design document, Database schema, API contracts, UI wireframes | Discovery & Requirements
MILESTONE: Core Development | 10 weeks | Backend APIs, Frontend application, Integration layer, Unit tests | Design & Architecture
MILESTONE: QA, UAT & Deployment | 3 weeks | Tested application, UAT sign-off, Production deployment, Handover documentation | Core Development"""

    else:
        return "I have analyzed the provided information and generated the requested output based on the project context and requirements."
