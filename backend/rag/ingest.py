"""
RAG Document Ingestion Script.

Run this script to populate ChromaDB with past project documents.

Usage:
    python backend/rag/ingest.py --data-dir ./sample_data/projects
    python backend/rag/ingest.py --from-json ./sample_data/projects.json
"""

import argparse
import json
import os
from pathlib import Path

from retriever import ingest_documents
from utils.logger import setup_logger

logger = setup_logger(__name__)


SAMPLE_PROJECTS = [
    {
        "title": "E-Commerce Platform Migration",
        "content": """
        Project: E-Commerce Platform Migration for RetailCorp Inc.
        
        Overview:
        RetailCorp Inc. engaged us to migrate their legacy monolithic PHP-based 
        e-commerce platform to a modern microservices architecture. The system 
        handled 50,000 daily active users and $2M in daily transactions.
        
        Scope:
        - Frontend migration from jQuery to React 18 with TypeScript
        - Backend decomposition into 8 microservices using Node.js and FastAPI
        - Database migration from MySQL monolith to PostgreSQL + Redis
        - CI/CD pipeline setup using GitHub Actions and ArgoCD
        - Kubernetes deployment on AWS EKS
        - Integration with Stripe payment gateway and Sendgrid
        
        Timeline: 26 weeks with team of 8 engineers
        Budget: $150,000
        
        Outcomes:
        - Page load time reduced by 65%
        - 99.9% uptime SLA achieved
        - Zero data loss during migration
        - Developer deployment frequency increased 4x
        
        Risk Factors:
        - Data migration from legacy MySQL schema required extensive ETL work
        - Payment gateway cutover had zero-downtime requirement
        - SEO preservation during URL structure change
        
        Lessons Learned:
        Always run parallel systems for 2 weeks before full cutover.
        Automated integration tests saved 3 weeks of QA time.
        """,
        "source": "past_projects/ecommerce_migration.md",
        "metadata": {
            "industry": "Retail",
            "budget_usd": "150000",
            "timeline_weeks": "26",
            "team_size": "8",
            "outcome": "success",
        },
    },
    {
        "title": "Healthcare Data Pipeline & Analytics Platform",
        "content": """
        Project: Healthcare Data Integration Platform for MediGroup Alliance
        
        Overview:
        MediGroup Alliance needed a HIPAA-compliant data integration platform to 
        unify patient records from 5 hospital EMR systems into a single analytics 
        warehouse for population health management.
        
        Scope:
        - ETL pipeline design using Apache Airflow
        - FHIR R4 API integration with 5 EMR vendors (Epic, Cerner, Allscripts)
        - PHI de-identification pipeline using AWS Macie
        - Analytical data warehouse using Snowflake
        - Real-time dashboards in Tableau and custom React app
        - Role-based access control for 200+ clinical users
        
        Timeline: 32 weeks with team of 10
        Budget: $200,000
        
        Technologies:
        FastAPI, Apache Airflow, PostgreSQL, Snowflake, React, AWS (EKS, S3, Macie)
        
        Outcomes:
        - Unified records for 1.2M patients
        - Data quality score improved from 67% to 94%
        - Average clinical report generation time reduced from 3 days to 4 hours
        
        Risk Factors:
        - HIPAA compliance required extensive security review
        - EMR vendor cooperation delays added 3 weeks
        - Complex data quality issues in legacy systems
        
        Lessons Learned:
        Start HIPAA audit documentation from day one.
        FHIR standardization reduces integration complexity significantly.
        Invest in data quality tooling early.
        """,
        "source": "past_projects/healthcare_pipeline.md",
        "metadata": {
            "industry": "Healthcare",
            "budget_usd": "200000",
            "timeline_weeks": "32",
            "team_size": "10",
            "outcome": "success",
        },
    },
    {
        "title": "Real-Time Fintech Analytics Dashboard",
        "content": """
        Project: Real-Time Financial Analytics Dashboard for Community Bank
        
        Overview:
        A regional community bank needed a real-time analytics dashboard to provide
        their relationship managers with live portfolio insights, risk indicators,
        and client activity monitoring.
        
        Scope:
        - Real-time data streaming using Kafka and Flink
        - Custom React dashboard with D3.js visualizations
        - Python FastAPI backend with Redis caching
        - Role-based access for 150 relationship managers
        - Integration with core banking system via SOAP/REST APIs
        - Automated daily/weekly report generation
        
        Timeline: 18 weeks with team of 5
        Budget: $90,000
        
        Technologies:
        React, FastAPI, PostgreSQL, Redis, Apache Kafka, D3.js, Docker, k8s
        
        Outcomes:
        - Dashboard latency under 500ms for all real-time views
        - Relationship manager efficiency improved 30%
        - Automated reports saved 20 person-hours per week
        
        Risk Factors:
        - Core banking system API rate limits required caching strategy
        - Regulatory compliance for data display (SOX)
        - Browser compatibility across legacy IE11 clients
        
        Lessons Learned:
        Always negotiate API SLAs with core banking vendors upfront.
        Progressive web app approach handled legacy browser constraints well.
        """,
        "source": "past_projects/fintech_dashboard.md",
        "metadata": {
            "industry": "Finance",
            "budget_usd": "90000",
            "timeline_weeks": "18",
            "team_size": "5",
            "outcome": "success",
        },
    },
    {
        "title": "AI-Powered Customer Support Platform",
        "content": """
        Project: AI Customer Support Automation for TelecomCo
        
        Overview:
        TelecomCo needed to automate 60% of tier-1 customer support interactions
        using AI while maintaining quality metrics. The system needed to handle
        billing inquiries, technical troubleshooting, and appointment scheduling.
        
        Scope:
        - Fine-tuned LLM (Llama 2) on TelecomCo support transcripts
        - Retrieval-Augmented Generation (RAG) knowledge base
        - LiveChat integration via webhook API
        - Escalation workflow to human agents
        - Analytics dashboard for support metrics
        - Multi-language support (English, Spanish, French)
        
        Timeline: 20 weeks with team of 6
        Budget: $130,000
        
        Technologies:
        Python, LangChain, ChromaDB, FastAPI, React, HuggingFace, PEFT/LoRA
        
        Outcomes:
        - 58% of tier-1 tickets automated successfully
        - Average handle time reduced from 8 minutes to 3.5 minutes
        - Customer satisfaction score maintained at 4.2/5.0
        
        Risk Factors:
        - LLM hallucination on billing edge cases required guardrails
        - Multilingual quality validation required native speakers
        - Integration with legacy CRM system was complex
        
        Lessons Learned:
        Human-in-the-loop validation is critical for financial information.
        RAG significantly improved accuracy over pure LLM approaches.
        Fine-tuning on domain data improved first-pass resolution by 22%.
        """,
        "source": "past_projects/ai_support_platform.md",
        "metadata": {
            "industry": "Telecommunications",
            "budget_usd": "130000",
            "timeline_weeks": "20",
            "team_size": "6",
            "outcome": "success",
        },
    },
    {
        "title": "SaaS Multi-Tenant Platform Build",
        "content": """
        Project: Multi-Tenant SaaS Platform for EdTech Startup
        
        Overview:
        An EdTech startup needed to build a multi-tenant SaaS platform from scratch 
        to serve K-12 schools with curriculum management, student progress tracking,
        and parent communication features.
        
        Scope:
        - Multi-tenant architecture with schema-per-tenant PostgreSQL isolation
        - Next.js frontend with role-based UI (admin, teacher, student, parent)
        - FastAPI backend with JWT authentication and OAuth2 (Google, Microsoft)
        - Real-time notifications via WebSocket
        - Video conferencing integration (Zoom SDK)
        - Stripe subscription billing
        - COPPA/FERPA compliance implementation
        
        Timeline: 30 weeks with team of 7
        Budget: $175,000
        
        Outcomes:
        - Launched with 45 pilot schools, 12,000 students
        - 99.95% uptime in first 6 months
        - Achieved COPPA compliance certification
        
        Risk Factors:
        - COPPA/FERPA compliance added 4 weeks to timeline
        - Multi-tenant data isolation required careful DB schema design
        - Video integration performance under load was challenging
        
        Lessons Learned:
        Design multi-tenancy from day one - retrofitting is very expensive.
        Compliance should be a first-class engineering concern.
        Load testing video features early prevented production incidents.
        """,
        "source": "past_projects/edtech_saas.md",
        "metadata": {
            "industry": "Education",
            "budget_usd": "175000",
            "timeline_weeks": "30",
            "team_size": "7",
            "outcome": "success",
        },
    },
]


def ingest_from_json(json_path: str):
    """Ingest documents from a JSON file."""
    with open(json_path, "r") as f:
        documents = json.load(f)
    logger.info(f"Loaded {len(documents)} documents from {json_path}")
    ingest_documents(documents)


def ingest_from_directory(data_dir: str):
    """Ingest all .md and .txt files from a directory."""
    documents = []
    for file_path in Path(data_dir).glob("**/*.{md,txt}"):
        with open(file_path, "r") as f:
            content = f.read()
        documents.append({
            "title": file_path.stem.replace("_", " ").title(),
            "content": content,
            "source": str(file_path),
            "metadata": {"file": file_path.name},
        })
    logger.info(f"Loaded {len(documents)} documents from {data_dir}")
    ingest_documents(documents)


def ingest_sample_data():
    """Ingest built-in sample project documents."""
    logger.info("Ingesting sample project data...")
    ingest_documents(SAMPLE_PROJECTS)
    logger.info("Sample data ingestion complete.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest documents into RAG vector store.")
    parser.add_argument("--data-dir", type=str, help="Directory containing .md/.txt files")
    parser.add_argument("--from-json", type=str, help="Path to JSON file with documents")
    parser.add_argument("--sample", action="store_true", help="Ingest built-in sample data")
    args = parser.parse_args()

    if args.from_json:
        ingest_from_json(args.from_json)
    elif args.data_dir:
        ingest_from_directory(args.data_dir)
    else:
        ingest_sample_data()
