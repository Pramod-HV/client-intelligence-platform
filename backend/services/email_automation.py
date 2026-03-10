"""
Email Automation Service
------------------------
Watches the agency Gmail inbox via IMAP.

BUGS FIXED (all sessions):
  1. Module-level vars read before load_dotenv() → uses _cfg() fresh every call
  2. Budget always $50000 → regex handles "Budget (USD): 220000" format
  3. Timeline always 12w → regex handles "Timeline (weeks): 28" format
  4. Only one email per run → _processed_ids persists, IMAP closed cleanly in finally
  5. Frontend open breaks watcher → watcher fully independent of frontend
  6. Quoted reply text triggers false requirements → _strip_quoted_text() removes it
  7. Multi-line description not captured → dedicated multi-line regex block
  8. Title has asterisk prefix → strip leading */•/- from all string fields

File: backend/services/email_automation.py
"""

import imaplib
import email
import os
import re
import time
import threading
from email.header import decode_header
from typing import Optional

from utils.logger import setup_logger

logger = setup_logger(__name__)


def _cfg():
    return {
        "address":  os.getenv("GMAIL_ADDRESS", ""),
        "password": os.getenv("GMAIL_APP_PASSWORD", "").strip("'\""),
        "agency":   os.getenv("AGENCY_NAME", "Client Intelligence Platform"),
        "owner":    os.getenv("OWNER_EMAIL", ""),
        "interval": int(os.getenv("EMAIL_POLL_INTERVAL", "30")),
    }


_processed_ids: set = set()
_watcher_thread: Optional[threading.Thread] = None
_running = False


# ─────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────

def start_email_watcher():
    global _watcher_thread, _running
    cfg = _cfg()
    if not cfg["address"] or not cfg["password"]:
        logger.warning("Email watcher not started — Gmail credentials not configured.")
        return
    if _running and _watcher_thread and _watcher_thread.is_alive():
        logger.info("Email watcher already running — skipping duplicate start.")
        return
    _running = True
    _watcher_thread = threading.Thread(target=_poll_loop, daemon=True, name="EmailWatcher")
    _watcher_thread.start()
    logger.info(f"Email watcher started — polling {cfg['address']} every {cfg['interval']}s")


def stop_email_watcher():
    global _running
    _running = False
    logger.info("Email watcher stopped.")


# ─────────────────────────────────────────────
# Polling loop
# ─────────────────────────────────────────────

def _poll_loop():
    consecutive_errors = 0
    while _running:
        try:
            _check_inbox()
            consecutive_errors = 0
        except imaplib.IMAP4.abort as e:
            logger.warning(f"IMAP connection dropped (will retry): {e}")
            consecutive_errors += 1
        except Exception as e:
            logger.error(f"Email watcher poll error: {e}", exc_info=True)
            consecutive_errors += 1
        interval   = _cfg()["interval"]
        sleep_time = min(interval * (1 + consecutive_errors // 3), 300)
        time.sleep(sleep_time)


def _check_inbox():
    cfg = _cfg()
    if not cfg["address"] or not cfg["password"]:
        return
    mail = imaplib.IMAP4_SSL("imap.gmail.com", 993)
    try:
        mail.login(cfg["address"], cfg["password"])
        mail.select("inbox")
        status, data = mail.search(None, "UNSEEN")
        if status != "OK":
            return
        email_ids = data[0].split()
        if not email_ids:
            return
        logger.info(f"Found {len(email_ids)} unread email(s)")
        for eid in email_ids:
            eid_str = eid.decode()
            if eid_str in _processed_ids:
                mail.store(eid, "+FLAGS", "\\Seen")
                continue
            try:
                status, msg_data = mail.fetch(eid, "(RFC822)")
                if status != "OK" or not msg_data or msg_data[0] is None:
                    continue
                raw = msg_data[0][1]
                msg = email.message_from_bytes(raw)
                from_addr = _parse_from(msg.get("From", ""))
                subject   = _decode_header_str(msg.get("Subject", ""))
                body, pdf_attachments = _extract_body_and_pdfs(msg)
                logger.info(f"Processing: from={from_addr} subject={subject[:60]}")
                if cfg["address"].lower() in from_addr.lower():
                    _processed_ids.add(eid_str)
                    mail.store(eid, "+FLAGS", "\\Seen")
                    continue
                _handle_email(from_addr, subject, body, pdf_attachments)
            except Exception as e:
                logger.error(f"Error processing email {eid_str}: {e}", exc_info=True)
            _processed_ids.add(eid_str)
            mail.store(eid, "+FLAGS", "\\Seen")
            if len(_processed_ids) > 2000:
                for old in list(_processed_ids)[:1000]:
                    _processed_ids.discard(old)
    finally:
        try:
            mail.close()
        except Exception:
            pass
        try:
            mail.logout()
        except Exception:
            pass


# ─────────────────────────────────────────────
# Email classification
# ─────────────────────────────────────────────

REQUIREMENTS_KEYWORDS = [
    "project title", "project description", "budget", "timeline",
    "team size", "technologies", "industry", "requirements",
    "project brief", "proposal request", "scope"
]


def _strip_quoted_text(body: str) -> str:
    """
    Remove the quoted original email from a Gmail reply — keep only the
    client's new content at the top.

    Root cause of $50k/$12w bug:
      Our intake email contains 'Budget (USD):' and 'Timeline (weeks):' labels.
      When the client replies, Gmail appends the full original email at the bottom.
      In IMAP plain-text delivery this quoted section sometimes appears mixed in,
      and re.search finds 'Budget (USD): 50000' (our template default) before the
      client's real values like 'Budget (USD): 180000'.

    Fix: cut everything from 'On ... wrote:' onwards FIRST, then strip > prefixes.
    Handles all Gmail reply formats:
      - "On Fri, Mar 6 ... wrote:" (inline, no leading newline)
      - "> On Fri, Mar 6 ... wrote:" (quoted marker)
      - "--- Original Message ---"
    """
    # Pattern 1: "On <date> <name> wrote:" — with or without leading newline
    cut_match = re.search(
        r'(?:\n|^)\s*(?:>\s*)*On\s+.{5,200}wrote:\s*(?:\n|$)',
        body, re.IGNORECASE | re.MULTILINE
    )
    if cut_match:
        body = body[:cut_match.start()].strip()

    # Pattern 2: "--- Original Message ---" or "--- Forwarded message ---"
    orig_match = re.search(
        r'(?:\n|^)\s*-{3,}\s*(?:original|forwarded)\s+message\s*-{3,}',
        body, re.IGNORECASE | re.MULTILINE
    )
    if orig_match:
        body = body[:orig_match.start()].strip()

    # Pattern 3: Lines starting with > (quoted content that wasn't caught above)
    # Strip the > prefix but KEEP the content (client may have written inside quotes)
    lines = body.split("\n")
    clean = [re.sub(r'^(>\s*)+', '', line) for line in lines]
    return "\n".join(clean).strip()


def _handle_email(from_email: str, subject: str, body: str, pdf_attachments: list):
    clean_body = _strip_quoted_text(body)
    combined   = (clean_body + " " + subject).lower()
    has_reqs   = sum(1 for kw in REQUIREMENTS_KEYWORDS if kw in combined) >= 3
    has_pdf    = len(pdf_attachments) > 0
    if has_reqs or has_pdf:
        logger.info("Requirements detected — running full analysis pipeline")
        _process_requirements(from_email, subject, clean_body, pdf_attachments)
    else:
        logger.info("Inquiry detected — sending intake format reply")
        _send_intake_reply_email(from_email)


def _send_intake_reply_email(from_email: str):
    from services.gmail_service import send_intake_reply
    client_name = _guess_name_from_email(from_email)
    sent = send_intake_reply(to_email=from_email, client_name=client_name)
    logger.info(f"Intake reply {'sent' if sent else 'FAILED'} to {from_email}")


# ─────────────────────────────────────────────
# Requirements processing
# ─────────────────────────────────────────────

def _process_requirements(from_email: str, subject: str, body: str, pdf_attachments: list):
    from services.pdf_parser_service import parse_requirements_pdf_bytes
    from services.db_service import save_project, mark_proposal_sent, log_email
    from services.gmail_service import send_proposal_email, send_high_risk_notification
    from services.pdf_service import generate_proposal_pdf

    cfg = _cfg()
    fields = {}

    if pdf_attachments:
        try:
            fields = parse_requirements_pdf_bytes(pdf_attachments[0])
            logger.info(f"PDF extracted: {list(fields.keys())}")
        except Exception as e:
            logger.warning(f"PDF parse failed ({e}) — using body text")

    if not fields.get("description") and body:
        fields = _parse_requirements_from_text(body)
        logger.info(f"Body extracted: {list(fields.keys())}")

    if not fields.get("description") and not fields.get("title"):
        logger.warning(f"No extractable requirements from {from_email} — sending intake format")
        _send_intake_reply_email(from_email)
        return

    fields.setdefault("title", _extract_title_from_subject(subject))
    fields.setdefault("client_industry", "Technology")
    fields.setdefault("timeline_weeks", 12)
    fields.setdefault("team_size", 4)
    fields.setdefault("technologies", [])

    if "budget_usd" not in fields:
        fields["budget_usd"] = 50000
        logger.warning("Budget not found in email — using default $50,000")
    else:
        logger.info(f"Budget from email: ${fields['budget_usd']:,.0f}")

    fields["client_email"] = from_email
    fields["client_name"]  = fields.get("client_name") or _guess_name_from_email(from_email)

    logger.info(
        f"Running pipeline: {fields.get('title')} | "
        f"${fields.get('budget_usd'):,.0f} | "
        f"{fields.get('timeline_weeks')}w | "
        f"team={fields.get('team_size')} | "
        f"{fields.get('client_industry')}"
    )

    try:
        result = _run_analysis_pipeline(fields)
    except Exception as e:
        logger.error(f"Pipeline error: {e}", exc_info=True)
        _send_error_reply(from_email, cfg)
        return

    state        = result.get("state", result)
    risk_label   = state.get("risk", {}).get("risk_label", "unknown")
    risk_score   = state.get("risk", {}).get("risk_score", 0)
    risk_factors = state.get("risk", {}).get("top_risk_factors", [])

    logger.info(f"Pipeline done: risk={risk_label} ({risk_score * 100:.0f}%)")

    result["client_email"] = from_email
    project_id = save_project(result)
    log_email(project_id, "inbound", from_email, cfg["address"], subject, body[:500])

    if risk_label in ("low", "medium"):
        try:
            pdf_bytes = generate_proposal_pdf(_build_pdf_data(state, result))
            filename  = f"{fields['title'].replace(' ', '_')}_proposal.pdf"
            confidence = state.get("risk", {}).get("risk_confidence")
            sent = send_proposal_email(
                to_email=from_email,
                client_name=fields["client_name"],
                project_title=fields["title"],
                risk_label=risk_label,
                pdf_bytes=pdf_bytes,
                pdf_filename=filename,
                risk_score=risk_score,
                confidence=confidence,
            )
            if sent:
                mark_proposal_sent(project_id)
                log_email(project_id, "outbound", cfg["address"], from_email,
                          f"Project Proposal: {fields['title']}", "Auto-sent.")
                logger.info(f"Proposal sent to {from_email}")
            else:
                logger.error(f"Proposal send failed for {from_email}")
        except Exception as e:
            logger.error(f"Proposal generation failed: {e}", exc_info=True)

    elif risk_label == "high":
        _send_high_risk_reply(from_email, fields["client_name"],
                              fields["title"], risk_score, risk_factors, cfg)
        log_email(project_id, "outbound", cfg["address"], from_email,
                  f"Re: {subject}", "High risk reply sent.")
        if cfg["owner"]:
            send_high_risk_notification(
                owner_email=cfg["owner"],
                project_title=fields["title"],
                client_name=fields["client_name"],
                risk_score=risk_score,
                risk_factors=risk_factors,
                project_id=project_id,
            )


# ─────────────────────────────────────────────
# Analysis pipeline
# ─────────────────────────────────────────────

def _run_analysis_pipeline(fields: dict) -> dict:
    from agents.orchestrator import (
        scope_analyzer_node, risk_evaluator_node,
        architect_node, proposal_strategist_node,
        high_risk_review_node, AgentState
    )
    from services.benchmark_service import get_benchmark

    budget   = float(fields.get("budget_usd", 50000))
    timeline = int(fields.get("timeline_weeks", 12))
    team     = int(fields.get("team_size", 4))
    industry = fields.get("client_industry", "Technology")

    state: AgentState = {
        "project_title":       fields.get("title", "Untitled"),
        "project_description": fields.get("description", ""),
        "client_industry":     industry,
        "budget_usd":          budget,
        "timeline_weeks":      timeline,
        "team_size":           team,
        "technologies":        fields.get("technologies", []),
        "scope_summary": None,       "key_deliverables": None,
        "complexity_level": None,    "estimated_phases": None,
        "risk_score": None,          "risk_label": None,
        "risk_confidence": None,     "top_risk_factors": None,
        "architecture_pattern": None,"architecture_components": None,
        "architecture_rationale": None, "tech_stack": None,
        "similar_projects": None,    "proposal_draft": None,
        "milestones": None,          "agent_trace": [], "errors": [],
    }

    state.update(scope_analyzer_node(state))
    state.update(risk_evaluator_node(state))
    risk_label = state.get("risk_label", "low")

    if risk_label != "high":
        state.update(architect_node(state))
        state.update(proposal_strategist_node(state))
        benchmark = get_benchmark(
            industry=industry, complexity=state.get("complexity_level", "medium"),
            budget=budget, timeline_weeks=timeline, team_size=team,
        )
    else:
        state.update(high_risk_review_node(state))
        benchmark = {}

    return {
        "state": {
            "project_title":   fields.get("title", "Untitled"),
            "client_name":     fields.get("client_name", ""),
            "client_industry": industry,
            "budget_usd":      budget,
            "timeline_weeks":  timeline,
            "team_size":       team,
            "technologies":    fields.get("technologies", []),
            "scope": {
                "scope_summary":    state.get("scope_summary"),
                "key_deliverables": state.get("key_deliverables"),
                "complexity_level": state.get("complexity_level"),
                "estimated_phases": state.get("estimated_phases"),
            },
            "risk": {
                "risk_score":       state.get("risk_score"),
                "risk_label":       state.get("risk_label"),
                "risk_confidence":  state.get("risk_confidence"),
                "top_risk_factors": state.get("top_risk_factors"),
            },
            "architecture": {
                "architecture_pattern":    state.get("architecture_pattern"),
                "architecture_components": state.get("architecture_components"),
                "architecture_rationale":  state.get("architecture_rationale"),
                "tech_stack":              state.get("tech_stack"),
            },
            "similar_projects": state.get("similar_projects"),
            "proposal": {
                "executive_summary": state.get("proposal_draft"),
                "milestones":        state.get("milestones"),
            },
            "agent_trace": state.get("agent_trace"),
            "errors":      state.get("errors"),
        },
        "benchmark":    benchmark,
        "client_email": fields.get("client_email", ""),
    }


def _build_pdf_data(state: dict, full_result: dict) -> dict:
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
        "benchmark":       full_result.get("benchmark", {}),
    }


# ─────────────────────────────────────────────
# Reply helpers
# ─────────────────────────────────────────────

def _send_high_risk_reply(to_email, client_name, project_title,
                           risk_score, risk_factors, cfg):
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText

    greeting = f"Hi {client_name}," if client_name else "Hi,"
    pct      = round(risk_score * 100)
    factors  = "\n".join([
        f"  • {r.get('factor', '')} — {r.get('mitigation', '')}"
        for r in (risk_factors or [])[:4]
    ])
    body = f"""{greeting}

Thank you for submitting requirements for "{project_title}".

Our AI analysis flagged this as HIGH RISK ({pct}%).
A proposal cannot be sent automatically at this stage.

Key Risk Areas & Suggested Changes:
{factors}

To proceed, please revise and resubmit with these adjustments:
  • Reduce scope to an MVP first
  • Extend timeline if too compressed
  • Simplify tech stack where possible
  • Break into smaller phased deliverables

Simply reply with updated details or attach a revised PDF
and we will re-analyse immediately.

Best regards,
{cfg['agency']}"""

    try:
        msg = MIMEMultipart()
        msg["From"]    = f"{cfg['agency']} <{cfg['address']}>"
        msg["To"]      = to_email
        msg["Subject"] = f"Re: {project_title} — High Risk & Revision Request"
        msg.attach(MIMEText(body, "plain"))
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
            s.login(cfg["address"], cfg["password"])
            s.send_message(msg)
        logger.info(f"High risk reply sent to {to_email}")
    except Exception as e:
        logger.error(f"High risk reply failed: {e}")


def _send_error_reply(to_email, cfg):
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText

    try:
        msg = MIMEMultipart()
        msg["From"]    = f"{cfg['agency']} <{cfg['address']}>"
        msg["To"]      = to_email
        msg["Subject"] = "Re: Project Submission — Processing Issue"
        msg.attach(MIMEText(
            f"Hi,\n\nWe received your submission but hit a processing error.\n"
            f"Please resubmit your requirements.\n\nBest,\n{cfg['agency']}", "plain"
        ))
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
            s.login(cfg["address"], cfg["password"])
            s.send_message(msg)
    except Exception as e:
        logger.error(f"Error reply failed: {e}")


# ─────────────────────────────────────────────
# Text parsing helpers
# ─────────────────────────────────────────────

def _parse_requirements_from_text(text: str) -> dict:
    """
    Extract fields from plain text email body.

    Handles all real-world formats from the intake form reply:
      Project Title: Foo
      Client / Company Name: Bar
      Budget (USD): 180000
      Timeline (weeks): 28
      Team Size: 9
      Technology Stack — click these: React FastAPI ...

    Multi-line description captured with a lookahead stop at the next field.
    """
    result   = {}
    text_low = text.lower()

    # ── Numeric fields — use LAST match to avoid picking up quoted template defaults ──
    # Root cause of $50k bug: our intake template contains "Budget (USD):" labels.
    # When client replies, the quoted original appears in the body too.
    # re.search finds the FIRST match (template default) not the client's real value.
    # Fix: findall + take last match — client's values are always last in the email.

    # Handles: "Budget: 220000", "Budget (USD): 220000", "Budget (INR): 500000"
    budget_matches = list(re.finditer(
        r'budget\s*(?:\([^)]*\))?\s*[:\-]\s*(?:usd|inr|gbp|eur|\$|£|€)?\s*([\d,]+)',
        text, re.IGNORECASE
    ))
    if budget_matches:
        try:
            result["budget_usd"] = float(budget_matches[-1].group(1).replace(",", ""))
        except Exception:
            pass

    # Handles: "Timeline: 32", "Timeline (weeks): 32"
    timeline_matches = list(re.finditer(
        r'timeline\s*(?:\([^)]*\))?\s*[:\-]\s*(\d+)',
        text, re.IGNORECASE
    ))
    if timeline_matches:
        try:
            result["timeline_weeks"] = int(timeline_matches[-1].group(1))
        except Exception:
            pass

    # Handles: "Team Size: 10", "Team: 10"
    team_matches = list(re.finditer(
        r'team\s*(?:size)?\s*[:\-]\s*(\d+)',
        text, re.IGNORECASE
    ))
    if team_matches:
        try:
            result["team_size"] = int(team_matches[-1].group(1))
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

    # ── Multi-line description block ──
    # Captures everything after "Project Description:" until the next labelled field
    desc_match = re.search(
        r"project\s*description\s*[:\-]\s*([\s\S]+?)"
        r"(?=\n\s*(?:industry|budget|timeline|team\s*size|additional|technology)\s*[\(\:\-]|\Z)",
        text, re.IGNORECASE
    )
    if desc_match:
        desc = re.sub(r'^[\*\•\-\s]+', '', desc_match.group(1).strip()).strip()
        result["description"] = desc[:2000]

    # ── Technology Stack ──
    known = [
        "react", "next.js", "node.js", "python", "fastapi", "postgresql",
        "mysql", "mongodb", "redis", "docker", "kubernetes", "aws",
        "azure", "gcp", "graphql", "rest api", "microservices", "machine learning",
        "kafka", "sagemaker", "spark", "elasticsearch", "rabbitmq",
        "celery", "django", "flask", "spring", "java", "golang", "rust",
        "terraform", "jenkins", "github actions", "nginx", "prometheus",
    ]
    tech_match = re.search(
        r"technology\s*stack[^:\n]*[:\-\u2013\u2014]\s*(?:click these:)?\s*(.+)",
        text, re.IGNORECASE
    )
    if tech_match:
        tech_str = tech_match.group(1).lower()
        found = [t.title() for t in known if t in tech_str]
        if found:
            result["technologies"] = found
    else:
        found = [t.title() for t in known if t in text_low]
        if found:
            result["technologies"] = found

    # ── Last resort: whole body as description ──
    if not result.get("description") and len(text.strip()) > 100:
        result["description"] = text.strip()[:2000]

    return result


def _extract_title_from_subject(subject: str) -> str:
    clean = re.sub(r'^(re|fwd|fw)\s*:\s*', '', subject, flags=re.IGNORECASE).strip()
    return clean[:100] if clean else "Untitled Project"


def _guess_name_from_email(addr: str) -> str:
    local = addr.split("@")[0]
    name  = re.sub(r'[\d_.\-]+', ' ', local).strip().title()
    return name.split()[0] if name else ""


def _parse_from(from_header: str) -> str:
    m = re.search(r'<([^>]+)>', from_header)
    return m.group(1).strip() if m else from_header.strip().strip('"')


def _decode_header_str(value: str) -> str:
    parts, decoded = decode_header(value), []
    for part, enc in parts:
        if isinstance(part, bytes):
            decoded.append(part.decode(enc or "utf-8", errors="replace"))
        else:
            decoded.append(str(part))
    return " ".join(decoded)


def _extract_body_and_pdfs(msg) -> tuple:
    """
    Extract plain text body and PDF attachments.

    ROOT CAUSE FIX: Gmail rich-text (bold/formatted) emails are sent as
    HTML-only with an empty text/plain part. Budget (USD): and Timeline (weeks):
    values were lost because only text/plain was read.
    Now falls back to text/html → strip tags when plain text is empty/short.
    """
    body      = ""
    html_body = ""
    pdfs      = []

    if msg.is_multipart():
        for part in msg.walk():
            ct  = part.get_content_type()
            dis = str(part.get("Content-Disposition", ""))

            if ct == "text/plain" and "attachment" not in dis:
                try:
                    cs = part.get_content_charset() or "utf-8"
                    body += part.get_payload(decode=True).decode(cs, errors="replace")
                except Exception:
                    pass

            elif ct == "text/html" and "attachment" not in dis:
                try:
                    cs = part.get_content_charset() or "utf-8"
                    html_body += part.get_payload(decode=True).decode(cs, errors="replace")
                except Exception:
                    pass

            elif ct == "application/pdf" or (part.get_filename() or "").lower().endswith(".pdf"):
                try:
                    pdfs.append(part.get_payload(decode=True))
                except Exception:
                    pass
    else:
        try:
            cs   = msg.get_content_charset() or "utf-8"
            body = msg.get_payload(decode=True).decode(cs, errors="replace")
        except Exception:
            body = str(msg.get_payload())

    # If plain text is empty or too short, fall back to HTML → strip tags
    if len(body.strip()) < 50 and html_body:
        body = _html_to_text(html_body)
        logger.debug("Plain text empty — used HTML fallback for body extraction")

    return body, pdfs


def _html_to_text(html: str) -> str:
    """Convert HTML email to plain text by stripping tags."""
    # Block-level tags → newlines
    text = re.sub(r'<br\s*/?>', '\n', html, flags=re.IGNORECASE)
    text = re.sub(r'</(p|div|tr|li|h[1-6])>', '\n', text, flags=re.IGNORECASE)
    # Strip all remaining tags
    text = re.sub(r'<[^>]+>', '', text)
    # Decode HTML entities
    text = re.sub(r'&nbsp;', ' ',  text)
    text = re.sub(r'&amp;',  '&',  text)
    text = re.sub(r'&lt;',   '<',  text)
    text = re.sub(r'&gt;',   '>',  text)
    text = re.sub(r'&quot;', '"',  text)
    text = re.sub(r'&#39;',  "'",  text)
    # Clean up whitespace
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()