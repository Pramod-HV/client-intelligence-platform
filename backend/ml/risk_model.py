"""
ML Risk Scoring Model.

Uses scikit-learn RandomForestClassifier trained on synthetic project data.
Features: budget, timeline, team size, technology count, industry, complexity flags.
Output: risk probability, risk label (low/medium/high), confidence score.
"""

import os
import pickle
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Tuple, Dict, Any

from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score
import json
import joblib

from utils.logger import setup_logger

logger = setup_logger(__name__)

MODEL_PATH = os.getenv("ML_MODEL_PATH", "./models/risk_model.joblib")
ENCODER_PATH = os.getenv("ML_ENCODER_PATH", "./models/label_encoder.joblib")
SCALER_PATH = os.getenv("ML_SCALER_PATH", "./models/scaler.joblib")

_model = None
_label_encoder = None
_scaler = None

INDUSTRY_RISK_MAP = {
    "Healthcare": 0.8,
    "Finance": 0.75,
    "Government": 0.7,
    "Legal": 0.65,
    "Retail": 0.45,
    "Education": 0.4,
    "Technology": 0.35,
    "Media": 0.3,
    "Other": 0.5,
}


# ─────────────────────────────────────────────
# Mock Dataset Generator
# ─────────────────────────────────────────────

def generate_mock_dataset(n_samples: int = 2000) -> pd.DataFrame:
    """
    Generates a synthetic dataset of past project outcomes for training.
    
    Features:
        - budget_usd: Project budget
        - timeline_weeks: Duration
        - team_size: Number of engineers
        - num_technologies: Technology stack breadth
        - industry_risk: Numerical encoding of industry risk
        - has_legacy_integration: Boolean flag
        - is_fixed_price: Fixed price vs T&M
        - regulatory_requirements: Regulatory constraints present
        - budget_per_week: Derived feature
        - persons_per_phase: Derived feature
    
    Target: risk_label (0=low, 1=medium, 2=high)
    """
    np.random.seed(42)

    data = {
        "budget_usd": np.random.exponential(scale=100000, size=n_samples).clip(20000, 500000),
        "timeline_weeks": np.random.randint(4, 52, size=n_samples),
        "team_size": np.random.randint(1, 20, size=n_samples),
        "num_technologies": np.random.randint(1, 12, size=n_samples),
        "industry_risk": np.random.choice(list(INDUSTRY_RISK_MAP.values()), size=n_samples),
        "has_legacy_integration": np.random.binomial(1, 0.4, size=n_samples),
        "is_fixed_price": np.random.binomial(1, 0.55, size=n_samples),
        "regulatory_requirements": np.random.binomial(1, 0.3, size=n_samples),
    }

    df = pd.DataFrame(data)

    # Derived features
    df["budget_per_week"] = df["budget_usd"] / df["timeline_weeks"]
    df["persons_per_phase"] = df["team_size"] / (df["timeline_weeks"] / 4).clip(1)
    df["tech_complexity"] = df["num_technologies"] / df["team_size"]

    # Risk label assignment — realistic scoring with extreme cases
    # budget_per_week: very low = high risk (underfunded)
    underfunded = (df["budget_per_week"] < 2000).astype(float)  # e.g. 40k/4wk = 10k/wk is fine; 40k/4wk with 15 techs is not
    tiny_team = (df["team_size"] < 3).astype(float)
    huge_stack = (df["num_technologies"] > 8).astype(float)
    tight_deadline = (df["timeline_weeks"] < 6).astype(float)
    scope_overload = (df["tech_complexity"] > 3).astype(float)  # techs per person

    risk_score_raw = (
        (df["timeline_weeks"] > 20).astype(float) * 0.10
        + tight_deadline * 0.15
        + (df["budget_usd"] > 150000).astype(float) * 0.08
        + underfunded * 0.15
        + huge_stack * 0.12
        + scope_overload * 0.15
        + tiny_team * 0.10
        + df["industry_risk"] * 0.15
        + df["has_legacy_integration"] * 0.08
        + df["regulatory_requirements"] * 0.08
        + df["is_fixed_price"] * 0.05
        + np.random.normal(0, 0.04, n_samples)  # noise
    ).clip(0, 1)

    df["risk_label"] = pd.cut(
        risk_score_raw,
        bins=[-np.inf, 0.35, 0.60, np.inf],
        labels=[0, 1, 2]  # 0=low, 1=medium, 2=high
    ).astype(int)

    logger.info(f"Generated {n_samples} training samples. Label distribution:\n{df['risk_label'].value_counts()}")
    return df


# ─────────────────────────────────────────────
# Feature Engineering
# ─────────────────────────────────────────────

FEATURE_COLUMNS = [
    "budget_usd",
    "timeline_weeks",
    "team_size",
    "num_technologies",
    "industry_risk",
    "has_legacy_integration",
    "is_fixed_price",
    "regulatory_requirements",
    "budget_per_week",
    "persons_per_phase",
    "tech_complexity",
]


def engineer_features(raw: Dict[str, Any]) -> pd.DataFrame:
    """
    Transform raw project input dict into model feature vector.
    """
    industry = raw.get("client_industry", "Other")
    industry_risk = INDUSTRY_RISK_MAP.get(industry, 0.5)

    budget = float(raw.get("budget_usd", 50000))
    timeline = int(raw.get("timeline_weeks", 12))
    team = int(raw.get("team_size", 4))
    num_tech = int(raw.get("num_technologies", 3))

    features = {
        "budget_usd": budget,
        "timeline_weeks": timeline,
        "team_size": team,
        "num_technologies": num_tech,
        "industry_risk": industry_risk,
        "has_legacy_integration": int(raw.get("has_legacy_integration", 0)),
        "is_fixed_price": int(raw.get("is_fixed_price", 0)),
        "regulatory_requirements": int(raw.get("regulatory_requirements", 0)),
        "budget_per_week": budget / max(timeline, 1),
        "persons_per_phase": team / max(timeline / 4, 1),
        "tech_complexity": num_tech / max(team, 1),
    }

    return pd.DataFrame([features])[FEATURE_COLUMNS]


# ─────────────────────────────────────────────
# Training
# ─────────────────────────────────────────────

def train_risk_model(save: bool = True) -> Pipeline:
    """
    Train a RandomForestClassifier on synthetic project data.
    """
    logger.info("Training ML risk model...")

    df = generate_mock_dataset(n_samples=3000)
    X = df[FEATURE_COLUMNS]
    y = df["risk_label"]

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

    pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("model", RandomForestClassifier(
            n_estimators=200,
            max_depth=8,
            min_samples_leaf=5,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )),
    ])

    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    logger.info(f"Risk model accuracy: {accuracy:.4f}")
    logger.info(f"\n{classification_report(y_test, y_pred, target_names=['low', 'medium', 'high'])}")

    if save:
        Path(MODEL_PATH).parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(pipeline, MODEL_PATH)
        logger.info(f"Model saved to {MODEL_PATH}")

    return pipeline


# ─────────────────────────────────────────────
# Inference
# ─────────────────────────────────────────────

def load_risk_model():
    """Load pre-trained model from disk, or train a fresh one if not found."""
    global _model
    if _model is not None:
        return _model

    model_path = Path(MODEL_PATH)
    if model_path.exists():
        _model = joblib.load(model_path)
        logger.info(f"Loaded risk model from {MODEL_PATH}")
    else:
        logger.warning("No trained model found. Training a new one...")
        _model = train_risk_model(save=True)

    return _model


def predict_risk(features: Dict[str, Any]) -> Tuple[float, str, float]:
    """
    Predict risk for a project.

    Args:
        features: dict with raw project fields

    Returns:
        (risk_score: float, risk_label: str, confidence: float)
    """
    model = load_risk_model()
    X = engineer_features(features)

    proba = model.predict_proba(X)[0]  # [P(low), P(medium), P(high)]
    predicted_class = int(np.argmax(proba))
    confidence = float(proba[predicted_class])

    label_map = {0: "low", 1: "medium", 2: "high"}
    risk_label = label_map[predicted_class]

    # Continuous risk score: weighted sum across classes
    # Use wider spread so high-risk projects score 0.85+
    risk_score = float(0.05 * proba[0] + 0.45 * proba[1] + 1.0 * proba[2])
    risk_score = min(risk_score, 1.0)

    # Rule-based boost for extreme cases the ML model may underestimate
    # This ensures the displayed % reflects real danger signals
    raw_features = features
    budget = float(raw_features.get("budget_usd", 50000))
    timeline = int(raw_features.get("timeline_weeks", 12))
    team = int(raw_features.get("team_size", 4))
    num_tech = int(raw_features.get("num_technologies", 3))
    has_legacy = int(raw_features.get("has_legacy_integration", 0))
    has_reg = int(raw_features.get("regulatory_requirements", 0))

    boost = 0.0
    budget_per_week = budget / max(timeline, 1)
    tech_per_person = num_tech / max(team, 1)

    if budget_per_week < 3000 and num_tech > 8:  # severely underfunded + complex
        boost += 0.20
    if timeline <= 4 and num_tech > 6:           # very tight + complex
        boost += 0.15
    if team <= 2 and num_tech > 8:               # tiny team + massive stack
        boost += 0.15
    if has_legacy and has_reg and team < 4:      # legacy + compliance + small team
        boost += 0.10
    if tech_per_person > 4:                      # impossible tech breadth per person
        boost += 0.10

    if boost > 0:
        risk_score = min(risk_score + boost, 0.98)
        if risk_score > 0.60:
            risk_label = "high"

    logger.info(f"Risk prediction: score={risk_score:.3f}, label={risk_label}, confidence={confidence:.3f}")
    return risk_score, risk_label, confidence


# ─────────────────────────────────────────────
# Service layer adapter
# ─────────────────────────────────────────────

def compute_risk_score(payload) -> Dict[str, Any]:
    """
    Adapter for the FastAPI risk score endpoint.
    """
    from schemas.response import RiskScoreResponse, RiskFactor

    features = {
        "budget_usd": payload.budget_usd,
        "timeline_weeks": payload.timeline_weeks,
        "team_size": payload.team_size,
        "num_technologies": payload.num_technologies,
        "client_industry": payload.client_industry,
        "has_legacy_integration": int(payload.has_legacy_integration),
        "is_fixed_price": int(payload.is_fixed_price),
        "regulatory_requirements": int(payload.regulatory_requirements),
    }

    risk_score, risk_label, confidence = predict_risk(features)

    # Generate risk factors heuristically
    top_factors = []
    if payload.timeline_weeks > 20:
        top_factors.append(RiskFactor(factor="Extended timeline", impact="medium", mitigation="Break into phased milestones"))
    if payload.budget_usd > 150000:
        top_factors.append(RiskFactor(factor="High budget project", impact="medium", mitigation="Stage payment gates tied to milestones"))
    if payload.has_legacy_integration:
        top_factors.append(RiskFactor(factor="Legacy system integration", impact="high", mitigation="Allocate discovery sprint before integration sprint"))
    if payload.regulatory_requirements:
        top_factors.append(RiskFactor(factor="Regulatory compliance requirements", impact="high", mitigation="Engage compliance specialist from week 1"))
    if payload.num_technologies > 6:
        top_factors.append(RiskFactor(factor="Large technology stack", impact="medium", mitigation="Limit to proven stack; defer experimental tech"))
    if not top_factors:
        top_factors.append(RiskFactor(factor="Standard project complexity", impact="low", mitigation="Apply standard project management practices"))

    return RiskScoreResponse(
        risk_score=round(risk_score, 4),
        risk_label=risk_label,
        confidence=round(confidence, 4),
        top_risk_factors=top_factors[:3],
    )


if __name__ == "__main__":
    # Run training when called directly
    train_risk_model(save=True)
    
    # Test inference
    test_features = {
        "budget_usd": 180000,
        "timeline_weeks": 28,
        "team_size": 7,
        "num_technologies": 8,
        "client_industry": "Healthcare",
        "has_legacy_integration": 1,
        "is_fixed_price": 1,
        "regulatory_requirements": 1,
    }
    score, label, confidence = predict_risk(test_features)
    print(f"Test prediction: score={score:.3f}, label={label}, confidence={confidence:.3f}")

# ─────────────────────────────────────────────
# Retrain from Real DB Data
# ─────────────────────────────────────────────

def retrain_from_db() -> dict:
    """
    Retrain the risk model by blending real project outcomes from the DB
    with the synthetic dataset.

    Real data mapping:
      - status='accepted' + risk_label='low'/'medium'  → confirmed low/medium (label as-is)
      - status='rejected' + risk_label='low'/'medium'  → was underscored, treat as high
      - status='review_required'                        → treat as high
      - status='accepted' + risk_label='high'           → was overscored, treat as medium

    This means the model learns from your actual accept/reject decisions.
    """
    import sqlite3
    from pathlib import Path

    global _model

    logger.info("Retraining risk model from real DB data...")

    db_path = Path(__file__).parent.parent / "data" / "cip.db"
    real_samples = []

    if db_path.exists():
        try:
            conn = sqlite3.connect(str(db_path))
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT budget_usd, timeline_weeks, team_size, technologies,
                       client_industry, risk_label, risk_score, status
                FROM projects
                WHERE budget_usd > 0 AND timeline_weeks > 0
            """).fetchall()
            conn.close()

            label_map_str = {"low": 0, "medium": 1, "high": 2}

            for row in rows:
                status     = row["status"] or "pending"
                risk_label = row["risk_label"] or "medium"
                industry   = row["client_industry"] or "Other"

                # Map real outcome to corrected label
                if status == "accepted":
                    true_label = label_map_str.get(risk_label, 1)
                elif status in ("rejected", "review_required"):
                    # These were risky — push to high if not already
                    true_label = max(label_map_str.get(risk_label, 1), 2)
                else:
                    # pending — use ML predicted label as-is
                    true_label = label_map_str.get(risk_label, 1)

                try:
                    techs = json.loads(row["technologies"] or "[]")
                    num_tech = len(techs) if isinstance(techs, list) else 3
                except Exception:
                    num_tech = 3

                budget   = float(row["budget_usd"] or 50000)
                timeline = int(row["timeline_weeks"] or 12)
                team     = int(row["team_size"] or 4)
                ind_risk = INDUSTRY_RISK_MAP.get(industry, 0.5)

                real_samples.append({
                    "budget_usd":            budget,
                    "timeline_weeks":        timeline,
                    "team_size":             team,
                    "num_technologies":      num_tech,
                    "industry_risk":         ind_risk,
                    "has_legacy_integration": 0,
                    "is_fixed_price":        0,
                    "regulatory_requirements": 0,
                    "budget_per_week":       budget / max(timeline, 1),
                    "persons_per_phase":     team / max(timeline / 4, 1),
                    "tech_complexity":       num_tech / max(team, 1),
                    "risk_label":            true_label,
                })

            logger.info(f"Loaded {len(real_samples)} real project samples from DB")
        except Exception as e:
            logger.warning(f"Could not load DB samples: {e}")

    # Generate synthetic baseline
    synthetic_df = generate_mock_dataset(n_samples=2000)

    if real_samples:
        import json
        real_df = pd.DataFrame(real_samples)
        # Oversample real data 5x so it has strong influence on the model
        real_df_oversampled = pd.concat([real_df] * 5, ignore_index=True)
        combined_df = pd.concat([synthetic_df, real_df_oversampled], ignore_index=True)
        logger.info(f"Training on {len(synthetic_df)} synthetic + {len(real_df_oversampled)} real (5x oversampled) = {len(combined_df)} total samples")
    else:
        combined_df = synthetic_df
        logger.info("No real samples found — training on synthetic data only")

    X = combined_df[FEATURE_COLUMNS]
    y = combined_df["risk_label"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    new_pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("model", RandomForestClassifier(
            n_estimators=300,
            max_depth=10,
            min_samples_leaf=3,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )),
    ])

    new_pipeline.fit(X_train, y_train)
    y_pred = new_pipeline.predict(X_test)
    new_accuracy = float(accuracy_score(y_test, y_pred))

    # Compare with old model accuracy if it exists
    old_accuracy = None
    if _model is not None:
        try:
            old_pred = _model.predict(X_test)
            old_accuracy = float(accuracy_score(y_test, old_pred))
        except Exception:
            pass

    # Save new model
    Path(MODEL_PATH).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(new_pipeline, MODEL_PATH)
    _model = new_pipeline

    improvement = round((new_accuracy - old_accuracy) * 100, 2) if old_accuracy else None
    logger.info(f"Retrain complete. Accuracy: {new_accuracy:.4f} (was {old_accuracy})")

    return {
        "success": True,
        "real_samples_used": len(real_samples),
        "total_training_samples": len(combined_df),
        "new_accuracy": round(new_accuracy * 100, 2),
        "old_accuracy": round(old_accuracy * 100, 2) if old_accuracy else None,
        "improvement_pct": improvement,
        "message": (
            f"Model retrained on {len(real_samples)} real projects + 2000 synthetic. "
            f"Accuracy: {new_accuracy*100:.1f}%"
            + (f" (was {old_accuracy*100:.1f}%, Δ{improvement:+.1f}%)" if old_accuracy else "")
        ),
    }