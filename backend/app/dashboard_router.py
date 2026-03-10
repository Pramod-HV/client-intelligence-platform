"""
Dashboard & Auto-Process Router
File: backend/app/dashboard_router.py
"""

import json
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional

from services.db_service import (
    save_project, get_project, list_projects,
    update_project_status, mark_proposal_sent,
    get_dashboard_stats, log_email, get_chart_data
)
from services.gmail_service import (
    send_proposal_email, send_high_risk_notification,
    send_intake_reply, is_configured
)
from services.pdf_service import generate_proposal_pdf
from utils.logger import setup_logger

logger = setup_logger(__name__)
router = APIRouter()


def _build_pdf_data(state: dict, benchmark: dict = None) -> dict:
    """Build the exact dict shape that generate_proposal_pdf expects."""
    return {
        "project_title":   state.get("project_title", "Project"),
        "client_name":     state.get("client_name", ""),
        "client_industry": state.get("client_industry", ""),
        "budget_usd":      state.get("budget_usd", 0),
        "timeline_weeks":  state.get("timeline_weeks", 0),
        "team_size":       state.get("team_size", 0),
        "scope":           state.get("scope", {}),
        "risk":            state.get("risk", {}),
        "architecture":    state.get("architecture", {}),
        "proposal":        state.get("proposal", {}),
        "benchmark":       benchmark or {},
    }


class SaveProjectRequest(BaseModel):
    analysis_result: dict
    client_email: Optional[str] = ""
    owner_email: Optional[str] = ""
    auto_send: bool = True


@router.post("/projects/save")
async def save_and_process(req: SaveProjectRequest):
    import os
    data = req.analysis_result
    data["client_email"] = req.client_email

    project_id = save_project(data)

    state        = data.get("state", data)
    benchmark    = data.get("benchmark", {})
    risk_label   = state.get("risk", {}).get("risk_label", "unknown")
    risk_score   = state.get("risk", {}).get("risk_score", 0)
    risk_factors = state.get("risk", {}).get("top_risk_factors", [])
    project_title = state.get("project_title", "Project")
    client_name   = state.get("client_name", "")

    owner_email  = req.owner_email or os.getenv("OWNER_EMAIL", "")
    email_sent   = False
    action_taken = "saved"

    if req.auto_send and risk_label in ("low", "medium") and req.client_email:
        try:
            pdf_bytes = generate_proposal_pdf(_build_pdf_data(state, benchmark))
            filename  = f"{project_title.replace(' ', '_')}_proposal.pdf"
            email_sent = send_proposal_email(
                to_email=req.client_email,
                client_name=client_name,
                project_title=project_title,
                risk_label=risk_label,
                pdf_bytes=pdf_bytes,
                pdf_filename=filename,
            )
            if email_sent:
                mark_proposal_sent(project_id)
                log_email(project_id, "outbound", "", req.client_email,
                          f"Project Proposal: {project_title}",
                          "Proposal auto-sent after low/medium risk assessment.")
                action_taken = "proposal_sent"
            else:
                action_taken = "saved_email_failed"
        except Exception as e:
            logger.error(f"Auto-send failed: {e}")
            action_taken = f"saved_send_failed: {str(e)}"

    elif risk_label == "high" and owner_email:
        try:
            send_high_risk_notification(
                owner_email=owner_email,
                project_title=project_title,
                client_name=client_name,
                risk_score=risk_score,
                risk_factors=risk_factors,
                project_id=project_id,
            )
            log_email(project_id, "outbound", "", owner_email,
                      f"HIGH RISK Review Required — {project_title}",
                      "Owner notified of high risk project.")
            action_taken = "owner_notified"
        except Exception as e:
            logger.error(f"Owner notification failed: {e}")

    return {
        "project_id":       project_id,
        "risk_label":       risk_label,
        "action_taken":     action_taken,
        "email_sent":       email_sent,
        "gmail_configured": is_configured(),
    }


@router.get("/dashboard/stats")
def dashboard_stats():
    return get_dashboard_stats()


@router.get("/dashboard/projects")
def dashboard_projects(status: Optional[str] = None, limit: int = 50):
    projects = list_projects(limit=limit, status=status)
    for p in projects:
        try:
            p["technologies"] = json.loads(p.get("technologies") or "[]")
        except:
            p["technologies"] = []
    return {"projects": projects, "count": len(projects)}


@router.get("/dashboard/projects/{project_id}")
def get_project_detail(project_id: str):
    p = get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        p["analysis"]     = json.loads(p.get("analysis_json") or "{}")
        p["technologies"] = json.loads(p.get("technologies")  or "[]")
    except:
        pass
    return p


@router.post("/dashboard/projects/{project_id}/accept")
def accept_project(project_id: str, client_email: Optional[str] = None):
    p = get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")

    update_project_status(project_id, "accepted", "Manually accepted by owner")
    email_sent = False

    if client_email:
        try:
            analysis  = json.loads(p.get("analysis_json") or "{}")
            state     = analysis.get("state", analysis)
            benchmark = analysis.get("benchmark", {})
            pdf_bytes = generate_proposal_pdf(_build_pdf_data(state, benchmark))
            email_sent = send_proposal_email(
                to_email=client_email,
                client_name=p["client_name"] or "",
                project_title=p["project_title"],
                risk_label=p["risk_label"] or "medium",
                pdf_bytes=pdf_bytes,
                pdf_filename=f"{p['project_title'].replace(' ', '_')}_proposal.pdf",
            )
            if email_sent:
                mark_proposal_sent(project_id)
                log_email(project_id, "outbound", "", client_email,
                          f"Project Proposal: {p['project_title']}",
                          "Proposal manually sent by owner.")
        except Exception as e:
            logger.error(f"Manual send failed: {e}")

    return {"success": True, "email_sent": email_sent}


@router.post("/dashboard/projects/{project_id}/reject")
def reject_project(project_id: str, reason: str = ""):
    update_project_status(project_id, "rejected", reason)
    return {"success": True}


@router.post("/send-intake-reply")
async def send_intake_reply_endpoint(to_email: str, client_name: str = ""):
    sent = send_intake_reply(to_email=to_email, client_name=client_name)
    return {"success": sent, "gmail_configured": is_configured()}


@router.get("/dashboard/charts")
def dashboard_charts():
    """
    Returns all chart data for the analytics dashboard.
    Includes risk distribution, win rate trend, budget by industry,
    project volume over time, and summary stats.
    """
    return get_chart_data()


@router.post("/dashboard/retrain-risk-model")
def retrain_risk_model():
    """
    Retrain the ML risk model using real accepted/rejected project data from DB.
    Blends real outcomes with synthetic data so the model learns from actual history.
    Returns accuracy improvement info.
    """
    from ml.risk_model import retrain_from_db
    result = retrain_from_db()
    return result