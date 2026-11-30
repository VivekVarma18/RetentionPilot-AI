# RetentionPilot AI — Deployment Guide

Controlled single-node production deployment instructions for RetentionPilot AI. Never commit real `.env` files, secrets, or passwords to version control.

---

## 1. Environment Configuration

Copy [`.env.example`](file:///C:/Users/Vivek/Documents/Final_Year_Project/.env.example) to `.env` (outside Git) and configure required production values:

```env
APP_ENV=production
RETENTIONPILOT_SECRET_KEY=<generate with: python -c "import secrets; print(secrets.token_urlsafe(48))">
BOOTSTRAP_ADMIN_PASSWORD=<strong 12+ char initial admin password for empty DB first boot>
CORS_ALLOW_ORIGINS=
HOST=0.0.0.0
PORT=8000
UVICORN_WORKERS=1
WEB_CONCURRENCY=1
IMPORT_DB_PATH=/data/imports.duckdb
ENABLE_API_DOCS=false
TRUST_PROXY_HEADERS=true
FORWARDED_ALLOW_IPS=127.0.0.1
```

> **Frontend Build-Time Rule:** Build static assets with `VITE_API_BASE_URL=""` (`npm run build` inside `frontend/`) when Nginx/Caddy serves both `frontend/dist` and `/api/*` on the same HTTPS origin. Never place secrets in `VITE_*` variables.

---

## 2. Docker & Docker Compose Packaging

Reviewed container manifests:
- [`backend/Dockerfile`](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/Dockerfile): `python:3.13-slim`, installs `backend/requirements.txt`, copies `backend/` and read-only `customer_churn_clv/`, creates persistent `/data` volume, drops privileges to non-root `appuser`, exposes port `8000`, includes `/api/health` `HEALTHCHECK`, and launches `python backend/run_prod.py` (`workers=1`, `reload=False`).
- [`docker-compose.yml`](file:///C:/Users/Vivek/Documents/Final_Year_Project/docker-compose.yml): Maps `127.0.0.1:8000:8000`, mounts named volume `retentionpilot_data:/data` (`IMPORT_DB_PATH=/data/imports.duckdb`), enforces single worker, and reads secrets strictly from host environment.
- [`.dockerignore`](file:///C:/Users/Vivek/Documents/Final_Year_Project/.dockerignore): Excludes `.git`, `node_modules`, `.venv`, local `.duckdb*`, `scratch/`, and `.env`.

**Validation / Launch Commands (on Docker host):**
```bash
docker compose config
docker compose build
docker compose up -d
```
*(Limitation: Docker CLI/Desktop is not installed in the Windows development environment used during Phase 9C, so `docker build` / `docker compose up` were not executed locally; runtime equivalence was verified directly via live `python backend/run_prod.py` execution and clean `venv` install of `backend/requirements.txt`.)*

---

## 3. Reverse Proxy & HTTPS Examples

### Nginx (Same-Origin SPA + Reverse Proxy — Recommended)

```nginx
server {
    listen 443 ssl http2;
    server_name app.example.com;

    ssl_certificate     /etc/letsencrypt/live/app.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/app.example.com/privkey.pem;

    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "DENY" always;
    add_header Content-Security-Policy "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'self'" always;

    root /var/www/retentionpilot/dist;
    index index.html;

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 12m;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

### Caddy (Automatic HTTPS)

```caddyfile
app.example.com {
    handle /api/* {
        reverse_proxy 127.0.0.1:8000
    }
    handle {
        root * /var/www/retentionpilot/dist
        try_files {path} /index.html
        file_server
    }
}
```

---

## 4. Free Render Portfolio Deployment (Two Free Services)

RetentionPilot AI can be hosted cleanly on Render's **completely free** tiers without paid Render disks, paid databases, or paid add-ons:

1. **Backend — Render Free Web Service (Python 3):**
   - **Repository:** Connected GitHub repo (`master` branch), **Root Directory:** `.` (repo root)
   - **Build Command:** `pip install -r backend/requirements.txt`
   - **Start Command:** `python backend/run_prod.py` *(binds `0.0.0.0:$PORT`, `workers=1`, `APP_ENV=production`)*
   - **Health Check Path:** `/api/health`
   - **Environment Variables:**
     - `PYTHON_VERSION=3.13.2`
     - `APP_ENV=production`
     - `HOST=0.0.0.0`
     - `UVICORN_WORKERS=1`, `WEB_CONCURRENCY=1`
     - `IMPORT_DB_PATH=backend/data/imports.duckdb` *(or `/tmp/imports.duckdb`; supports `/var/data/imports.duckdb` when a writable volume directory is mounted)*
     - `RETENTIONPILOT_SECRET_KEY=<random >=32-char URL-safe secret>`
     - `BOOTSTRAP_ADMIN_PASSWORD=<strong >=12-char non-demo initial admin password>`
     - `CORS_ALLOW_ORIGINS=https://<your-frontend-static-site>.onrender.com`
     - `ENABLE_API_DOCS=false`
     - `TRUST_PROXY_HEADERS=true`
     - `FORWARDED_ALLOW_IPS=127.0.0.1,::1,10.0.0.0/8,100.64.0.0/10,172.16.0.0/12`

2. **Frontend — Render Free Static Site:**
   - **Root Directory:** `frontend`
   - **Build Command:** `npm ci && npm run build`
   - **Publish Directory:** `dist`
   - **Environment Variable (Build-Time):** `VITE_API_BASE_URL=https://<your-backend-service>.onrender.com`
   - **Rewrite Rule:** `/*` → `/index.html` (`Rewrite`)

> **Important Free-Tier Ephemeral Storage Limitation:**
> On Render's Free Web Service plan, local filesystem storage is **ephemeral** (no Persistent Disk is attached). Operational DuckDB records (`backend/data/imports.duckdb` / `/tmp/imports.duckdb`: newly created users, settings updates, uploaded CSV batches, prediction runs/results, retention tasks, and audit logs) reset whenever Render spins down, restarts, or redeploys the free instance (re-bootstrapping initial admin access from `BOOTSTRAP_ADMIN_PASSWORD`). Meanwhile, the bundled canonical analytical database (`customer_churn_clv/customer_churn.duckdb`), `1,918`-row dataset (`customer_prioritization.csv`), trained ML model (`gradient_boosting_initial.pkl`), CLV model artifacts, and SHAP assets remain read-only and intact inside every deployment. Also expect ~30–60s cold-start delay after free-tier inactivity spin-down.
