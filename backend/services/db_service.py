"""
SQLite Database Service
-----------------------
Stores all project analyses, client info, and proposal decisions.
Zero setup — creates the database file automatically on first run.

File: backend/services/db_service.py
"""

import sqlite3
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, List
from utils.logger import setup_logger

logger = setup_logger(__name__)

DB_PATH = Path(__file__).parent.parent / "data" / "cip.db"


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if they don't exist."""
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS projects (
                id               TEXT PRIMARY KEY,
                created_at       TEXT NOT NULL,
                project_title    TEXT NOT NULL,
                client_name      TEXT,
                client_email     TEXT,
                client_industry  TEXT,
                budget_usd       REAL,
                timeline_weeks   INTEGER,
                team_size        INTEGER,
                technologies     TEXT,
                description      TEXT,
                risk_score       REAL,
                risk_label       TEXT,
                complexity       TEXT,
                status           TEXT DEFAULT 'pending',
                analysis_json    TEXT,
                proposal_sent    INTEGER DEFAULT 0,
                proposal_sent_at TEXT,
                notes            TEXT
            );

            CREATE TABLE IF NOT EXISTS email_log (
                id           TEXT PRIMARY KEY,
                project_id   TEXT,
                direction    TEXT,
                from_email   TEXT,
                to_email     TEXT,
                subject      TEXT,
                body_preview TEXT,
                sent_at      TEXT,
                gmail_id     TEXT,
                FOREIGN KEY (project_id) REFERENCES projects(id)
            );
        """)
    logger.info("Database initialized.")


def save_project(data: dict) -> str:
    """Save a new project analysis. Returns project ID."""
    project_id = str(uuid.uuid4())[:8].upper()
    state = data.get("state", data)

    with get_conn() as conn:
        conn.execute("""
            INSERT INTO projects (
                id, created_at, project_title, client_name, client_email,
                client_industry, budget_usd, timeline_weeks, team_size,
                technologies, description, risk_score, risk_label,
                complexity, status, analysis_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            project_id,
            datetime.utcnow().isoformat(),
            state.get("project_title", "Untitled"),
            state.get("client_name", ""),
            data.get("client_email", ""),
            state.get("client_industry", ""),
            state.get("budget_usd", 0),
            state.get("timeline_weeks", 0),
            state.get("team_size", 0),
            json.dumps(state.get("technologies", [])),
            state.get("description", state.get("project_description", "")),
            state.get("risk", {}).get("risk_score", 0),
            state.get("risk", {}).get("risk_label", "unknown"),
            state.get("scope", {}).get("complexity_level", "unknown"),
            "review_required" if state.get("risk", {}).get("risk_label") == "high" else "pending",
            json.dumps(data),
        ))
    logger.info(f"Project saved: {project_id}")
    return project_id


def get_project(project_id: str) -> Optional[dict]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    return dict(row) if row else None


def list_projects(limit: int = 50, status: Optional[str] = None) -> List[dict]:
    with get_conn() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM projects WHERE status=? ORDER BY created_at DESC LIMIT ?",
                (status, limit)).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM projects ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def update_project_status(project_id: str, status: str, notes: str = ""):
    with get_conn() as conn:
        conn.execute("UPDATE projects SET status=?, notes=? WHERE id=?", (status, notes, project_id))


def mark_proposal_sent(project_id: str):
    with get_conn() as conn:
        conn.execute(
            "UPDATE projects SET proposal_sent=1, proposal_sent_at=?, status='accepted' WHERE id=?",
            (datetime.utcnow().isoformat(), project_id))


def get_dashboard_stats() -> dict:
    with get_conn() as conn:
        total    = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
        accepted = conn.execute("SELECT COUNT(*) FROM projects WHERE status='accepted'").fetchone()[0]
        review   = conn.execute("SELECT COUNT(*) FROM projects WHERE status='review_required'").fetchone()[0]
        pending  = conn.execute("SELECT COUNT(*) FROM projects WHERE status='pending'").fetchone()[0]
        sent     = conn.execute("SELECT COUNT(*) FROM projects WHERE proposal_sent=1").fetchone()[0]
        avg_risk = conn.execute("SELECT AVG(risk_score) FROM projects").fetchone()[0]
    return {
        "total": total, "accepted": accepted,
        "review_required": review, "pending": pending,
        "proposals_sent": sent,
        "avg_risk_score": round((avg_risk or 0) * 100, 1),
    }


def log_email(project_id: str, direction: str, from_email: str,
              to_email: str, subject: str, body_preview: str, gmail_id: str = ""):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO email_log (id, project_id, direction, from_email, to_email,
                                   subject, body_preview, sent_at, gmail_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (str(uuid.uuid4()), project_id, direction, from_email, to_email,
              subject, body_preview[:500], datetime.utcnow().isoformat(), gmail_id))


def get_chart_data() -> dict:
    """
    Returns all data needed for the analytics dashboard charts:
      - risk_distribution: count of low/medium/high projects
      - status_distribution: count per status
      - budget_by_industry: avg budget per industry
      - projects_over_time: daily project count for last 30 days
      - win_rate_trend: accepted / total per week for last 8 weeks
      - avg_confidence_by_risk: avg ML confidence per risk label
      - top_industries: project count per industry
    """
    with get_conn() as conn:
        # Risk distribution
        risk_rows = conn.execute(
            "SELECT risk_label, COUNT(*) as cnt FROM projects GROUP BY risk_label"
        ).fetchall()
        risk_dist = {r["risk_label"]: r["cnt"] for r in risk_rows}

        # Status distribution
        status_rows = conn.execute(
            "SELECT status, COUNT(*) as cnt FROM projects GROUP BY status"
        ).fetchall()
        status_dist = {r["status"]: r["cnt"] for r in status_rows}

        # Avg budget by industry (top 6)
        budget_rows = conn.execute("""
            SELECT client_industry, ROUND(AVG(budget_usd)) as avg_budget,
                   COUNT(*) as cnt
            FROM projects
            WHERE client_industry IS NOT NULL AND client_industry != ''
            GROUP BY client_industry
            ORDER BY cnt DESC LIMIT 6
        """).fetchall()
        budget_by_industry = [
            {"industry": r["client_industry"], "avg_budget": r["avg_budget"], "count": r["cnt"]}
            for r in budget_rows
        ]

        # Projects over last 30 days
        daily_rows = conn.execute("""
            SELECT DATE(created_at) as day, COUNT(*) as cnt
            FROM projects
            WHERE created_at >= DATE('now', '-30 days')
            GROUP BY DATE(created_at)
            ORDER BY day ASC
        """).fetchall()
        projects_over_time = [{"date": r["day"], "count": r["cnt"]} for r in daily_rows]

        # Win rate per week (last 8 weeks)
        win_rows = conn.execute("""
            SELECT
                strftime('%Y-W%W', created_at) as week,
                COUNT(*) as total,
                SUM(CASE WHEN status='accepted' THEN 1 ELSE 0 END) as accepted
            FROM projects
            WHERE created_at >= DATE('now', '-56 days')
            GROUP BY week
            ORDER BY week ASC
        """).fetchall()
        win_rate_trend = [
            {
                "week": r["week"],
                "total": r["total"],
                "accepted": r["accepted"],
                "win_rate": round((r["accepted"] / r["total"]) * 100, 1) if r["total"] > 0 else 0
            }
            for r in win_rows
        ]

        # Top industries by project count
        industry_rows = conn.execute("""
            SELECT client_industry, COUNT(*) as cnt,
                   ROUND(AVG(risk_score) * 100, 1) as avg_risk
            FROM projects
            WHERE client_industry IS NOT NULL AND client_industry != ''
            GROUP BY client_industry
            ORDER BY cnt DESC LIMIT 8
        """).fetchall()
        top_industries = [
            {"industry": r["client_industry"], "count": r["cnt"], "avg_risk": r["avg_risk"]}
            for r in industry_rows
        ]

        # Avg budget and timeline stats
        stats_row = conn.execute("""
            SELECT
                ROUND(AVG(budget_usd)) as avg_budget,
                ROUND(AVG(timeline_weeks), 1) as avg_timeline,
                ROUND(AVG(team_size), 1) as avg_team,
                MAX(budget_usd) as max_budget,
                MIN(budget_usd) as min_budget
            FROM projects WHERE budget_usd > 0
        """).fetchone()

    return {
        "risk_distribution": risk_dist,
        "status_distribution": status_dist,
        "budget_by_industry": budget_by_industry,
        "projects_over_time": projects_over_time,
        "win_rate_trend": win_rate_trend,
        "top_industries": top_industries,
        "summary_stats": dict(stats_row) if stats_row else {},
    }