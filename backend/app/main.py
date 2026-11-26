from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
from app.auth import validate_security_configuration
from app.config import GROUND_TRUTH, is_production
from app.database import get_db
from app.users import ensure_default_users_seeded
from app.routers import overview, churn, risk, model
from app.routers import auth as auth_router
from app.routers import customers as customers_router
from app.routers import imports as imports_router
from app.routers import predictions as predictions_router
from app.routers import actions as actions_router
from app.routers import value as value_router
from app.routers import reports as reports_router
from app.routers import users as users_router
from app.routers import settings as settings_router

# Setup structured logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("backend.main")

app = FastAPI(
    title="RetentionPilot AI — Customer Churn & CLV Intelligence API",
    description="Explainable AI & Machine Learning Retention Platform for SaaS",
    version="2.0.0"
)

# Enable CORS for React Frontend (Vite default is 5173, also permit local ports)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "*"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security Note: Do NOT mount DATA_DIR (customer_churn_clv/) via StaticFiles, as that would
# publicly expose CSV datasets, Parquet files, DuckDB tables, and serialized model pickles.
# Approved SHAP plots are served exclusively via authenticated GET /api/model/shap/{image_name}.

# Include Routers
app.include_router(auth_router.router)
app.include_router(customers_router.router)
app.include_router(imports_router.router)
app.include_router(predictions_router.router)
app.include_router(actions_router.router)
app.include_router(value_router.router)
app.include_router(reports_router.router)
app.include_router(users_router.router)
app.include_router(settings_router.router)
app.include_router(overview.router)
app.include_router(churn.router)
app.include_router(risk.router)
app.include_router(model.router)

@app.on_event("startup")
def startup_event():
    validate_security_configuration()
    if is_production():
        ensure_default_users_seeded()
    logger.info("Initializing Read-Only Data Repository & Model Pipeline...")
    db = get_db()
    df = db.get_cohort()
    logger.info(f"Cohort loaded: {len(df)} customers. Ground truth check: {len(df) == GROUND_TRUTH['total_customers']}")

@app.get("/health", tags=["System"])
@app.get("/api/health", tags=["System"])
def health_check():
    """Health check endpoint to verify backend operational readiness."""
    db = get_db()
    df = db.get_cohort()
    return {
        "status": "healthy",
        "project": "Customer Churn and Lifetime Value Prediction using Gradient Boosting with Explainable AI",
        "cohort_size": len(df),
        "ground_truth_aligned": bool(len(df) == GROUND_TRUTH["total_customers"]),
        "model_loaded": bool(db.get_model() is not None)
    }

@app.get("/", tags=["System"])
def root():
    return {
        "name": "Customer Churn & Retention Analytics API",
        "version": "1.0.0",
        "docs_url": "/docs",
        "health_url": "/api/health"
    }
