"""Risk Service - Adapter for ML risk model."""
from ml.risk_model import compute_risk_score as _compute
from schemas.project import RiskScoreRequest
from utils.logger import setup_logger

logger = setup_logger(__name__)


def compute_risk_score(payload: RiskScoreRequest):
    return _compute(payload)
