# load_dotenv MUST be the very first thing — before any service imports
from dotenv import load_dotenv
load_dotenv(override=True)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from utils.logger import setup_logger

logger = setup_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Client Intelligence Platform v3...")
    try:
        from ml.risk_model import load_risk_model
        from rag.retriever import initialize_vector_store
        from services.db_service import init_db
        from services.email_automation import start_email_watcher

        load_risk_model()
        initialize_vector_store()
        init_db()
        logger.info("ML model, RAG pipeline, and database initialized.")
        # Start email watcher — completely independent of frontend
        start_email_watcher()
    except Exception as e:
        logger.warning(f"Startup warning: {e}")
    yield
    from services.email_automation import stop_email_watcher
    stop_email_watcher()
    logger.info("Shutdown complete.")


app = FastAPI(
    title="Client Intelligence & Proposal Automation Platform",
    version="3.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.router import router
from app.stream_router import router as stream_router
from app.dashboard_router import router as dashboard_router
from app.pdf_upload_router import router as pdf_router

app.include_router(router, prefix="/api/v1")
app.include_router(stream_router, prefix="/api/v1")
app.include_router(dashboard_router, prefix="/api/v1")
app.include_router(pdf_router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"status": "healthy", "version": "3.0.0"}

@app.get("/ready")
async def ready():
    return {"status": "ready"}
