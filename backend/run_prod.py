"""
Dedicated Production ASGI Entrypoint for RetentionPilot AI (AUD-07 / AUD-08).
- Enforces APP_ENV=production before importing FastAPI app (disables /docs, /redoc, /openapi.json)
- Validates RETENTIONPILOT_SECRET_KEY, CORS, and single-worker DuckDB constraints upfront
- Starts Uvicorn strictly with reload=False and workers=1
"""
from __future__ import annotations

import os
import sys

import uvicorn

# Ensure backend directory is on sys.path
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)


def main() -> None:
    os.environ["APP_ENV"] = "production"
    os.environ["UVICORN_WORKERS"] = "1"
    os.environ["WEB_CONCURRENCY"] = "1"

    from app.auth import validate_security_configuration

    validate_security_configuration()

    host = os.environ.get("HOST", "0.0.0.0").strip() or "0.0.0.0"
    port = int(os.environ.get("PORT", "8000").strip() or "8000")
    proxy_headers = os.environ.get("TRUST_PROXY_HEADERS", "false").strip().lower() in ("1", "true", "yes")
    forwarded_allow = (
        os.environ.get("FORWARDED_ALLOW_IPS", "127.0.0.1").strip() or "127.0.0.1"
        if proxy_headers
        else "127.0.0.1"
    )

    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=False,
        workers=1,
        proxy_headers=proxy_headers,
        forwarded_allow_ips=forwarded_allow,
    )


if __name__ == "__main__":
    main()
