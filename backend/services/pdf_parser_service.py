"""
PDF Requirements Parser Service
---------------------------------
Extracts project requirement fields from any client PDF —
structured template or unstructured brief.

BUGS FIXED:
  1. Budget (USD) / Timeline (weeks) labels not matched by alias dict
     → replaced line-by-line alias matching with regex that handles
       parenthetical units: budget\s*(?:\([^)]*\))?\s*[:\-]
  2. Multi-line description stopped at first line
     → dedicated regex with lookahead stop at next field label
  3. Technologies not found when listed inline after "Technology Stack —"
     → added tech_match regex fallback before full-text scan

File: backend/services/pdf_parser_service.py
"""

import re
import json
import logging
import tempfile
import os
from typing import Optional, List

logger = logging.getLogger(__name__)

# Kept for LLM normalisation reference — not used for primary parsing
FIELD_ALIASES = {
    "title": ["project title", "project name", "title", "name of project", "engagement title"],
    "client_name": [
        "client / company name", "company / client name", "company name",
        "client name", "organisation", "organization", "client", "company"
    ],
    "description": [
        "project description", "description", "overview", "project overview",
        "scope", "requirements", "project requirements", "brief", "project details"
    ],
    "client_industry": ["industry", "sector", "business sector", "domain", "vertical"],
    "budget_usd": [
        "budget (usd)", "budget(usd)", "budget usd", "budget",
        "total budget", "project budget", "estimated budget", "investment", "cost"
    ],
    "timeline_weeks": [
        "timeline (weeks)", "timeline(weeks)", "timeline weeks", "timeline",
        "duration", "project duration", "estimated timeline", "weeks", "timeframe"
    ],
    "team_size": ["team size", "team size available", "team", "resources", "team members"],
    "technologies": [
        "technology stack", "technologies involved", "technologies",
        "tech stack", "tools", "frameworks", "platforms"
    ],
    "additional_notes": [
        "additional notes", "notes", "additional information",
        "special requirements", "constraints", "compliance", "comments"
    ],
}

KNOWN_TECHNOLOGIES = [
    "react", "next.js", "node.js", "nodejs", "python", "fastapi", "postgresql",
    "mysql", "mongodb", "redis", "docker", "kubernetes", "aws", "azure", "gcp",
    "graphql", "rest api", "microservices", "machine learning", "django", "flask",
    "vue", "angular", "typescript", "java", "spring", "golang",
    "kafka", "sagemaker", "spark", "elasticsearch", "rabbitmq",
    "celery", "rust", "terraform", "jenkins", "github actions", "nginx", "prometheus",
]

TECH_DISPLAY_MAP = {
    "nodejs": "Node.js", "next.js": "Next.js", "fastapi": "FastAPI",
    "postgresql": "PostgreSQL", "mongodb": "MongoDB", "graphql": "GraphQL",
    "rest api": "REST API", "machine learning": "Machine Learning",
    "gcp": "GCP", "aws": "AWS", "azure": "Azure",
    "microservices": "Microservices", "kubernetes": "Kubernetes",
    "docker": "Docker", "redis": "Redis", "react": "React", "python": "Python",
    "github actions": "GitHub Actions", "elasticsearch": "Elasticsearch",
    "rabbitmq": "RabbitMQ", "sagemaker": "SageMaker", "terraform": "Terraform",
    "prometheus": "Prometheus",
}

INDUSTRY_OPTIONS = [
    "technology", "healthcare", "finance", "retail",
    "education", "telecom", "manufacturing", "government", "other"
]


def parse_requirements_pdf(pdf_path: str) -> dict:
    """Parse a client requirements PDF and return structured fields."""
    text = _extract_text(pdf_path)
    if not text or len(text.strip()) < 50:
        raise ValueError("PDF appears to be empty or image-only (no extractable text).")

    result     = _parse_structured(text)
    confidence = _score_confidence(result)

    if confidence >= 0.6:
        result["_parse_method"] = "structured"
        result["_confidence"]   = confidence
    else:
        result = _parse_with_llm(text)
        result["_parse_method"] = "llm"
        result["_confidence"]   = 0.85

    result["_raw_text"] = text[:2000]
    return _clean_result(result)


def parse_requirements_pdf_bytes(pdf_bytes: bytes) -> dict:
    """Parse from raw bytes (for API upload / email attachment)."""
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(pdf_bytes)
        tmp_path = f.name
    try:
        return parse_requirements_pdf(tmp_path)
    finally:
        os.unlink(tmp_path)


def _extract_text(pdf_path: str) -> str:
    try:
        import pdfplumber
        text_parts = []
        with pdfplumber.open(pdf_path) as pdf:
            for i, page in enumerate(pdf.pages):
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(f"[PAGE {i+1}]\n{page_text}")
        return "\n\n".join(text_parts)
    except ImportError:
        raise ImportError("pdfplumber not installed. Run: pip install pdfplumber")


def _parse_structured(text: str) -> dict:
    """
    Primary parser — regex based.
    Handles parenthetical unit labels like "Budget (USD):" and "Timeline (weeks):"
    and captures multi-line description blocks.
    """
    result     = {}
    text_low   = text.lower()

    # ── Numeric fields ──
    # Budget: handles "Budget: 220000", "Budget (USD): $180,000", "Budget(INR): 5000000"
    budget_match = re.search(
        r'budget\s*(?:\([^)]*\))?\s*[:\-]\s*(?:usd|inr|gbp|eur|\$|£|€)?\s*([\d,]+)',
        text, re.IGNORECASE
    )
    if budget_match:
        try:
            result["budget_usd"] = float(budget_match.group(1).replace(",", ""))
        except Exception:
            pass

    # Timeline: handles "Timeline: 32", "Timeline (weeks): 28"
    timeline_match = re.search(
        r'timeline\s*(?:\([^)]*\))?\s*[:\-]\s*(\d+)',
        text, re.IGNORECASE
    )
    if timeline_match:
        try:
            result["timeline_weeks"] = int(timeline_match.group(1))
        except Exception:
            pass

    # Team size
    team_match = re.search(
        r'team\s*(?:size)?\s*(?:available)?\s*[:\-]\s*(\d+)',
        text, re.IGNORECASE
    )
    if team_match:
        try:
            result["team_size"] = int(team_match.group(1))
        except Exception:
            pass

    # ── Single-line string fields ──
    for field, pattern in {
        "title":            r"project\s*title\s*[:\-]\s*(.+)",
        "client_name":      r"(?:client\s*/\s*company|company\s*/\s*client|company|client)\s*(?:name)?\s*[:\-]\s*(.+)",
        "client_industry":  r"industry\s*[:\-]\s*(.+)",
        "additional_notes": r"additional\s*notes?\s*[:\-]\s*(.+)",
    }.items():
        m = re.search(pattern, text_low, re.IGNORECASE)
        if m:
            val = re.sub(r'^[\*\•\-\s]+', '', m.group(1).strip()).strip()
            result[field] = val[:500]

    # ── Multi-line description ──
    desc_match = re.search(
        r"project\s*description\s*[:\-]\s*([\s\S]+?)"
        r"(?=\n\s*(?:industry|budget|timeline|team\s*size|additional|technology)\s*[\(\:\-]|\Z)",
        text, re.IGNORECASE
    )
    if desc_match:
        desc = re.sub(r'^[\*\•\-\s]+', '', desc_match.group(1).strip()).strip()
        result["description"] = desc[:2000]

    # ── Technologies ──
    # Priority 1: checkbox symbols in PDF (☑ ✓ etc.)
    checkbox_techs = _extract_checkbox_technologies(text)
    if checkbox_techs:
        result["technologies"] = checkbox_techs
    else:
        # Priority 2: "Technology Stack — click these: React FastAPI ..."
        tech_match = re.search(
            r"technology\s*stack[^:\n]*[:\-\u2013\u2014]\s*(?:click these:)?\s*(.+)",
            text, re.IGNORECASE
        )
        if tech_match:
            result["technologies"] = _parse_technologies_string(tech_match.group(1))
        else:
            # Priority 3: scan full text
            found = [
                TECH_DISPLAY_MAP.get(t, t.title())
                for t in KNOWN_TECHNOLOGIES if t in text_low
            ]
            if found:
                result["technologies"] = found

    return result


def _extract_checkbox_technologies(text: str) -> list:
    found = []
    checkbox_pattern = re.compile(
        r'(?:☑|✓|✔|☒|\[x\]|\[X\]|\(x\)|\(X\)|■)\s*([A-Za-z][A-Za-z0-9\s\./+#-]{1,25})',
        re.IGNORECASE
    )
    for match in checkbox_pattern.finditer(text):
        tech = match.group(1).strip().rstrip(".,;")
        for known in KNOWN_TECHNOLOGIES:
            if known in tech.lower() or tech.lower() in known:
                display = TECH_DISPLAY_MAP.get(known, tech.title())
                if display not in found:
                    found.append(display)
                break
    return found


def _parse_technologies_string(tech_str: str) -> list:
    found      = []
    tech_lower = tech_str.lower()
    for known in KNOWN_TECHNOLOGIES:
        if known in tech_lower:
            display = TECH_DISPLAY_MAP.get(known, known.title())
            if display not in found:
                found.append(display)
    if found:
        return found
    # Fallback: comma/space split
    parts = re.split(r'[,;\n/| ]+', tech_str)
    return [t.strip().title() for t in parts if t.strip()]


def _parse_with_llm(text: str) -> dict:
    try:
        from services.ollama_service import ollama_complete
        prompt = f"""Extract project requirement fields from this client brief.
Return ONLY a JSON object. If a field is not found, use null.

Brief:
{text[:3000]}

Return JSON with keys:
- title, client_name, description, client_industry, budget_usd (number),
  timeline_weeks (number), team_size (number), technologies (list), additional_notes

Return ONLY the JSON, no other text."""
        response   = ollama_complete(prompt, max_tokens=800)
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group())
            return _normalize_llm_result(parsed)
    except Exception as e:
        logger.warning(f"LLM extraction failed: {e}, using heuristic fallback")
    return _heuristic_extract(text)


def _normalize_llm_result(parsed: dict) -> dict:
    result = {}
    for key in ["title", "client_name", "description", "additional_notes"]:
        if parsed.get(key):
            result[key] = str(parsed[key])
    if parsed.get("client_industry"):
        result["client_industry"] = str(parsed["client_industry"]).strip().title()
    for key in ["budget_usd", "timeline_weeks", "team_size"]:
        if parsed.get(key) is not None:
            try:
                val = str(parsed[key]).replace(",", "").replace("$", "").split()[0]
                result[key] = float(val) if key == "budget_usd" else int(float(val))
            except Exception:
                pass
    if parsed.get("technologies"):
        techs = parsed["technologies"]
        result["technologies"] = (
            [str(t).strip() for t in techs] if isinstance(techs, list)
            else _parse_technologies_string(str(techs))
        )
    return result


def _heuristic_extract(text: str) -> dict:
    result     = {}
    text_lower = text.lower()

    budget_match = re.search(
        r'budget\s*(?:\([^)]*\))?\s*[:\-]\s*(?:\$|usd)?\s*([\d,]+)',
        text, re.IGNORECASE
    )
    if budget_match:
        try:
            result["budget_usd"] = float(budget_match.group(1).replace(",", ""))
        except Exception:
            pass

    timeline_match = re.search(r'(\d+)\s*weeks?', text, re.IGNORECASE)
    if timeline_match:
        result["timeline_weeks"] = int(timeline_match.group(1))
    else:
        months_match = re.search(r'(\d+)\s*months?', text, re.IGNORECASE)
        if months_match:
            result["timeline_weeks"] = int(months_match.group(1)) * 4

    result["technologies"] = [
        TECH_DISPLAY_MAP.get(t, t.title())
        for t in KNOWN_TECHNOLOGIES if t in text_lower
    ]

    paragraphs = [p.strip() for p in text.split("\n\n") if len(p.strip()) > 100]
    if paragraphs:
        result["description"] = paragraphs[0][:1000]

    return result


REQUIRED_FIELDS = ["title", "description", "client_industry", "budget_usd", "timeline_weeks"]
OPTIONAL_FIELDS = ["client_name", "team_size", "technologies", "additional_notes"]


def _score_confidence(result: dict) -> float:
    req = sum(1 for f in REQUIRED_FIELDS if result.get(f))
    opt = sum(1 for f in OPTIONAL_FIELDS if result.get(f))
    return (req / len(REQUIRED_FIELDS)) * 0.8 + (opt / len(OPTIONAL_FIELDS)) * 0.2


def _clean_result(result: dict) -> dict:
    cleaned = {}
    for field in ["title", "client_name", "description", "additional_notes"]:
        if result.get(field):
            cleaned[field] = str(result[field]).strip()[:2000]

    ind = str(result.get("client_industry", "Technology")).strip().title()
    cleaned["client_industry"] = ind if ind.lower() in INDUSTRY_OPTIONS else "Technology"

    try:
        cleaned["budget_usd"] = max(0, float(
            str(result.get("budget_usd", 50000)).replace(",", "").replace("$", "").split()[0]
        ))
    except Exception:
        cleaned["budget_usd"] = 50000

    try:
        cleaned["timeline_weeks"] = max(1, int(
            str(result.get("timeline_weeks", 12)).split()[0]
        ))
    except Exception:
        cleaned["timeline_weeks"] = 12

    try:
        cleaned["team_size"] = max(1, int(
            str(result.get("team_size", 4)).split()[0]
        ))
    except Exception:
        cleaned["team_size"] = 4

    techs = result.get("technologies", [])
    cleaned["technologies"] = (
        [str(t).strip() for t in techs if t and str(t).strip()]
        if isinstance(techs, list) else []
    )

    cleaned["_parse_method"] = result.get("_parse_method", "structured")
    cleaned["_confidence"]   = result.get("_confidence", 0.5)
    cleaned["_raw_text"]     = result.get("_raw_text", "")

    return cleaned