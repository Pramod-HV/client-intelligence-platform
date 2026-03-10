"""
Gmail Service
-------------
Sends emails via Gmail SMTP using App Password (no OAuth needed).

Setup:
1. Google Account → Security → 2-Step Verification → App passwords
2. Generate App Password for "Mail"
3. Add to backend/.env:
   GMAIL_ADDRESS=you@gmail.com
   GMAIL_APP_PASSWORD="xxxx xxxx xxxx xxxx"
   AGENCY_NAME=Your Agency Name
   OWNER_EMAIL=you@gmail.com

File: backend/services/gmail_service.py
"""

import smtplib
import os
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from utils.logger import setup_logger

logger = setup_logger(__name__)


def _get_cfg() -> dict:
    """Always read fresh from environment — never use module-level cached values."""
    return {
        "address":  os.getenv("GMAIL_ADDRESS", ""),
        "password": os.getenv("GMAIL_APP_PASSWORD", "").strip("'\""),
        "agency":   os.getenv("AGENCY_NAME", "Client Intelligence Platform"),
        "owner":    os.getenv("OWNER_EMAIL", ""),
    }


def is_configured() -> bool:
    cfg = _get_cfg()
    return bool(cfg["address"] and cfg["password"])


def send_intake_reply(to_email: str, client_name: str = "") -> bool:
    """Auto-reply to a new project inquiry with the requirements format."""
    cfg = _get_cfg()
    subject = "Re: Project Inquiry — How to Submit Your Requirements"
    greeting = f"Hi {client_name}," if client_name else "Hi,"

    body = f"""{greeting}

Thank you for reaching out about your project!

To prepare a detailed risk assessment and proposal for you,
please provide the following information and reply to this email
(or attach it as a PDF):

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
REQUIRED INFORMATION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  • Project Title
  • Company / Client Name
  • Project Description
    (goals, current state, key requirements,
     integrations, constraints, compliance needs)
  • Industry
    (Technology / Healthcare / Finance / Retail /
     Education / Telecom / Manufacturing / Government)
  • Budget (USD)
  • Timeline (weeks)
  • Team size you can provide
  • Technologies involved
  • Additional notes / compliance requirements

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Once received, we will respond with a full risk assessment
and project proposal — usually within minutes.

Best regards,
{cfg['agency']}"""

    return _send_email(to_email, subject, body)


def send_proposal_email(to_email: str, client_name: str, project_title: str,
                        risk_label: str, pdf_bytes: bytes,
                        pdf_filename: str = "proposal.pdf",
                        risk_score: float = None,
                        confidence: float = None) -> bool:
    """Send the accepted proposal PDF to the client with AI confidence score."""
    cfg = _get_cfg()
    subject = f"Project Proposal: {project_title}"
    greeting = f"Hi {client_name}," if client_name else "Hi,"

    risk_msg = {
        "low":    "After reviewing your requirements, we are pleased to confirm this is a well-scoped project with low risk. We are happy to move forward.",
        "medium": "After reviewing your requirements, we are ready to proceed. We have identified a few manageable risk areas which are outlined in the attached proposal.",
    }.get(risk_label.lower(), "Please find the attached project proposal for your review.")

    # Build AI confidence line
    confidence_line = ""
    if confidence is not None and risk_score is not None:
        conf_pct  = round(confidence * 100)
        risk_pct  = round(risk_score * 100)
        bar_filled = round(conf_pct / 10)
        bar = "█" * bar_filled + "░" * (10 - bar_filled)
        confidence_line = f"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  AI Analysis Confidence Report
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Risk Assessment : {risk_label.upper()} ({risk_pct}%)
  Model Confidence: {conf_pct}%  [{bar}]
  Assessed by     : CIP Multi-Agent AI (RandomForest + LangGraph)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

    body = f"""{greeting}

Thank you for submitting your project requirements.

{risk_msg}
{confidence_line}
Please find the full project proposal attached, which includes:
  • Scope analysis and key deliverables
  • Risk assessment with mitigation strategies
  • Recommended architecture and tech stack
  • Project milestones and timeline
  • Investment summary and market benchmarking

Please review the proposal and let us know if you have
any questions or would like to discuss further.

We look forward to working with you.

Best regards,
{cfg['agency']}"""

    return _send_email(to_email, subject, body,
                       attachment_bytes=pdf_bytes, attachment_name=pdf_filename)


def send_high_risk_notification(owner_email: str, project_title: str,
                                 client_name: str, risk_score: float,
                                 risk_factors: list, project_id: str) -> bool:
    """Notify the agency owner when a HIGH risk project needs manual review."""
    cfg = _get_cfg()
    subject = f"HIGH RISK Project Requires Review — {project_title}"
    factors = "\n".join([
        f"  • {r.get('factor', '')} ({r.get('impact', '').upper()})"
        for r in (risk_factors or [])
    ])

    body = f"""A new project submission requires your manual review.

Project: {project_title}
Client:  {client_name or "Unknown"}
Risk:    {risk_score * 100:.0f}% HIGH

Risk Factors:
{factors}

This project has been flagged as HIGH risk and a proposal
has NOT been automatically sent to the client.

To review and take action, visit your dashboard:
  http://localhost:3000/dashboard

Project ID: {project_id}

Options:
  • Accept & send proposal manually from the dashboard
  • Request changes from the client
  • Reject the project

— {cfg['agency']} Automation"""

    return _send_email(owner_email, subject, body)


def _send_email(to_email: str, subject: str, body: str,
                attachment_bytes: bytes = None, attachment_name: str = None) -> bool:
    cfg = _get_cfg()  # always fresh — never uses stale module-level vars

    if not is_configured():
        logger.warning("Gmail not configured. Set GMAIL_ADDRESS and GMAIL_APP_PASSWORD in .env")
        return False

    try:
        msg = MIMEMultipart()
        msg["From"]    = f"{cfg['agency']} <{cfg['address']}>"
        msg["To"]      = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))

        if attachment_bytes and attachment_name:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(attachment_bytes)
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", f'attachment; filename="{attachment_name}"')
            msg.attach(part)

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(cfg["address"], cfg["password"])
            server.send_message(msg)

        logger.info(f"Email sent to {to_email}: {subject}")
        return True

    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {e}")
        return False