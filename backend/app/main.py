from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import logging
from app.auth import validate_security_configuration
from app.config import GROUND_TRUTH, get_cors_allow_origins, is_production
from app.database import get_db
from app.security import build_security_headers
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


def create_app() -> FastAPI:
    """
    Application factory for RetentionPilot AI.
    Enforces strict production controls when APP_ENV=production:
    - Disables /docs, /redoc, and /openapi.json (AUD-08)
    - Configures explicit CORS origins without wildcards (AUD-05)
    - Attaches HTTP security headers & CSP (AUD-09)
    - Validates JWT secret, CORS, and single-worker DuckDB constraints on startup
    """
    prod_mode = is_production()
    application = FastAPI(
        title="RetentionPilot AI — Customer Churn & CLV Intelligence API",
        description="Explainable AI & Machine Learning Retention Platform for SaaS",
        version="2.0.0",
        docs_url=None if prod_mode else "/docs",
        redoc_url=None if prod_mode else "/redoc",
        openapi_url=None if prod_mode else "/openapi.json",
    )

    allowed_origins = get_cors_allow_origins()
    application.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )

    @application.middleware("http")
    async def attach_security_headers(request: Request, call_next):
        response = await call_next(request)
        for header_name, header_val in build_security_headers(request.url.path, is_production()).items():
            response.headers.setdefault(header_name, header_val)
        return response

    # Security Note: Do NOT mount DATA_DIR (customer_churn_clv/) via StaticFiles, as that would
    # publicly expose CSV datasets, Parquet files, DuckDB tables, and serialized model pickles.
    # Approved SHAP plots are served exclusively via authenticated GET /api/model/shap/{image_name}.

    # Include Routers
    application.include_router(auth_router.router)
    application.include_router(customers_router.router)
    application.include_router(imports_router.router)
    application.include_router(predictions_router.router)
    application.include_router(actions_router.router)
    application.include_router(value_router.router)
    application.include_router(reports_router.router)
    application.include_router(users_router.router)
    application.include_router(settings_router.router)
    application.include_router(overview.router)
    application.include_router(churn.router)
    application.include_router(risk.router)
    application.include_router(model.router)

    @application.on_event("startup")
    def startup_event():
        validate_security_configuration()
        if is_production():
            ensure_default_users_seeded()
        logger.info("Initializing Read-Only Data Repository & Model Pipeline...")
        db = get_db()
        df = db.get_cohort()
        logger.info(
            "Cohort loaded: %d customers. Ground truth check: %s",
            len(df),
            len(df) == GROUND_TRUTH["total_customers"],
        )

    @application.get("/health", tags=["System"])
    @application.get("/api/health", tags=["System"])
    def health_check():
        """Health check endpoint to verify backend operational readiness."""
        db = get_db()
        df = db.get_cohort()
        return {
            "status": "healthy",
            "project": "Customer Churn and Lifetime Value Prediction using Gradient Boosting with Explainable AI",
            "cohort_size": len(df),
            "ground_truth_aligned": bool(len(df) == GROUND_TRUTH["total_customers"]),
            "model_loaded": bool(db.get_model() is not None),
        }

    @application.get("/", tags=["System"])
    def root():
        return {
            "name": "Customer Churn & Retention Analytics API",
            "version": "1.0.0",
            "docs_url": None if is_production() else "/docs",
            "health_url": "/api/health",
        }

    return application


app = create_app()
