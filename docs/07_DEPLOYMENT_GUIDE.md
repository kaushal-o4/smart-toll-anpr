# Deployment Guide

Three supported targets:
1. **Docker Compose** — single VM / on-premise toll plaza server (recommended for the plaza).
2. **Render** (cloud PaaS) — public demo: backend web service + static frontend + external MySQL.
3. **Manual Linux server** — systemd + nginx.

```mermaid
flowchart LR
  subgraph Internet
    B[Browser]
    E[Edge AI node]
  end
  B -- HTTPS/WSS --> N[nginx / Render edge<br/>TLS]
  E -- HTTPS + X-API-Key --> N
  N -- /api, /media --> API[FastAPI backend<br/>uvicorn]
  N -- / --> SPA[React static build]
  API --> DB[(MySQL 8)]
  API --> V[(media + reports volume)]
```

---

## 1. Docker Compose

Files: `docker/docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile` (multi-stage: Node build → nginx), `frontend/nginx.conf` (SPA + proxies `/api/` incl. WebSocket upgrade and `/media/` to the backend).

Typical services in `docker/docker-compose.yml`:

| Service | Image / build | Port | Notes |
|---|---|---|---|
| `mysql` | `mysql:8.0` | 3306 (internal) | Volume `mysql_data`; init scripts from `database/` |
| `backend` | `backend/Dockerfile` | 8000 | `DATABASE_URL=mysql+pymysql://tollvision:…@mysql:3306/tollvision`; volume for `media/` and reports |
| `frontend` | `frontend/Dockerfile` | 80 → host 80/8080 | Built with `VITE_API_URL=/api/v1`; nginx proxies to `backend:8000` |
| `ai` (optional) | same Python image | — | `python -m ai_module.run --source sim --api http://backend:8000/api/v1` |

Commands:
```bash
cp backend/.env.example backend/.env          # set SECRET_KEY, AI_API_KEY, MySQL password
docker compose -f docker/docker-compose.yml up -d --build
docker compose -f docker/docker-compose.yml ps
docker compose -f docker/docker-compose.yml logs -f backend
# stop / remove
docker compose -f docker/docker-compose.yml down          # keep data
docker compose -f docker/docker-compose.yml down -v       # also delete volumes (DB!)
```
Open `http://<server-ip>/` (port as mapped in the compose file). The backend waits for MySQL health-check before starting; on first start it creates tables and seeds data.

**GPU for the AI container (optional):** install NVIDIA Container Toolkit and add to the `ai` service:
```yaml
deploy:
  resources:
    reservations:
      devices: [{ driver: nvidia, count: 1, capabilities: [gpu] }]
```

---

## 2. Render (cloud)

Render offers web services (Docker or native Python) and static sites. Render's managed database is PostgreSQL, not MySQL — so for MySQL use an **external managed MySQL** such as **Aiven for MySQL** (free tier available), **TiDB Cloud Serverless** (MySQL-compatible), Railway MySQL, or any cloud VM MySQL. Because the app uses SQLAlchemy ORM only, any MySQL-8-compatible service works by changing `DATABASE_URL`.

### 2.1 `render.yaml` (Blueprint) — place at repo root
```yaml
services:
  - type: web
    name: tollvision-api
    runtime: python
    rootDir: backend
    buildCommand: pip install -r requirements.txt
    startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*"
    healthCheckPath: /health
    envVars:
      - key: PYTHON_VERSION
        value: 3.12.7
      - key: DATABASE_URL
        sync: false            # paste Aiven/TiDB MySQL URL in dashboard
      - key: SECRET_KEY
        generateValue: true
      - key: AI_API_KEY
        generateValue: true
      - key: CORS_ORIGINS
        value: https://tollvision-web.onrender.com
      - key: ENV
        value: production

  - type: web
    name: tollvision-web
    runtime: static
    rootDir: frontend
    buildCommand: npm ci && npm run build
    staticPublishPath: dist
    envVars:
      - key: VITE_API_URL
        value: https://tollvision-api.onrender.com/api/v1
    routes:
      - type: rewrite
        source: /*
        destination: /index.html
```
Steps:
1. Push the repo to GitHub.
2. Create MySQL on Aiven → copy host, port, user, password; enable SSL. URL: `mysql+pymysql://avnadmin:<pwd>@<host>:<port>/defaultdb?ssl_ca=/etc/ssl/certs/ca-certificates.crt` (or the CA file provided by the vendor). Load `database/schema.sql` + `seed.sql`, or let the backend seed.
3. Render → *New → Blueprint* → select repo → it reads `render.yaml`.
4. Set `DATABASE_URL` in the dashboard (marked `sync: false`).
5. After deploy, open the static site URL; log in with demo credentials **and change passwords**.

Notes:
- Free Render instances sleep after inactivity (first request ~30–60 s cold start) and have an **ephemeral filesystem** — uploaded evidence images/reports are lost on redeploy. For persistence attach a Render Disk mounted at `/opt/render/project/src/backend/media` (paid) or store media in S3-compatible object storage (future work).
- WebSockets are supported on Render web services (`wss://`).
- Run the AI module at the plaza (edge), pointing `--api https://tollvision-api.onrender.com/api/v1` with the generated `AI_API_KEY`.

---

## 3. Manual Linux Server (Ubuntu 22.04)

```bash
sudo apt install python3.12-venv nginx mysql-server git
git clone <repo> /opt/tollvision && cd /opt/tollvision/backend
python3.12 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt gunicorn
cp .env.example .env && nano .env
cd ../frontend && npm ci && npm run build   # VITE_API_URL=/api/v1
```

`/etc/systemd/system/tollvision.service`
```ini
[Unit]
Description=TollVision API
After=network.target mysql.service

[Service]
User=www-data
WorkingDirectory=/opt/tollvision/backend
EnvironmentFile=/opt/tollvision/backend/.env
ExecStart=/opt/tollvision/backend/.venv/bin/gunicorn app.main:app -k uvicorn.workers.UvicornWorker -w 1 -b 127.0.0.1:8000
Restart=always

[Install]
WantedBy=multi-user.target
```
Use **one worker** (or sticky sessions + a shared pub/sub such as Redis) because the WebSocket hub and login rate-limiter are in-process.

nginx: copy `frontend/nginx.conf`, change `root` to `/opt/tollvision/frontend/dist` and `proxy_pass` to `http://127.0.0.1:8000`.
```bash
sudo systemctl daemon-reload && sudo systemctl enable --now tollvision
sudo nginx -t && sudo systemctl reload nginx
```

---

## 4. HTTPS
- **Render:** automatic TLS certificates on `*.onrender.com` and custom domains.
- **Own server:** Let's Encrypt via Certbot:
  ```bash
  sudo apt install certbot python3-certbot-nginx
  sudo certbot --nginx -d toll.example.com
  ```
  Certificates auto-renew (systemd timer). Redirect HTTP→HTTPS and add HSTS: `add_header Strict-Transport-Security "max-age=31536000" always;`
- Use `wss://` for WebSockets — the frontend derives the WS URL from `VITE_API_URL`, so an `https://` API URL yields `wss://`.

---

## 5. CI/CD with GitHub Actions

`.github/workflows/ci.yml` (suggested):
```yaml
name: CI
on: [push, pull_request]
jobs:
  backend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -r backend/requirements.txt
      - run: cd backend && pytest -q
      - run: python -m pytest ai_module/tests -q
  frontend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: 22, cache: npm, cache-dependency-path: frontend/package-lock.json }
      - run: cd frontend && npm ci && npm run lint && npm run build
```
Render auto-deploys on push to `main` once tests pass (enable "Auto-Deploy" or use a deploy hook in a final job).

Branching: `main` (deployable) ← `develop` ← feature branches; PR review before merge.

---

## 6. Production Checklist

**Secrets & configuration**
- [ ] `SECRET_KEY` long random value; never committed (`.env` in `.gitignore`).
- [ ] New `AI_API_KEY`, set identically on backend and every AI node.
- [ ] Demo passwords for `admin`/`operator` changed or demo users removed; `SEED_ON_STARTUP=false` after first seed.
- [ ] `ENV=production`, `LOG_LEVEL=INFO`.
- [ ] Dedicated MySQL user with privileges only on `tollvision`; strong password; SSL to DB when remote.

**Network & security**
- [ ] HTTPS everywhere, HSTS, HTTP→HTTPS redirect.
- [ ] `CORS_ORIGINS` = exact frontend origin(s) only (no `*`).
- [ ] Login rate limit active (5/min/IP); consider nginx `limit_req` for all of `/api/`.
- [ ] `STREAM_REQUIRE_AUTH=true` so camera streams are not public.
- [ ] Upload size limit (`client_max_body_size 20m`), image MIME check.
- [ ] Firewall: only 80/443 open; MySQL 3306 not exposed publicly.
- [ ] Swagger `/docs` restricted or disabled in public deployments if required.

**Data**
- [ ] Daily `mysqldump --single-transaction` backup, 7 daily + 4 weekly retained, stored off-server; restore tested.
- [ ] Media/report volume backed up; retention policy for plate images (privacy — DPDP Act 2023).
- [ ] Indexes present (see Database doc); slow-query log enabled.

**Operations**
- [ ] `/health` monitored (UptimeRobot / Render health check).
- [ ] Logs shipped/rotated (`logrotate` or platform logs).
- [ ] Camera heartbeat alerts reviewed; NTP time sync on edge nodes and server.
- [ ] Load test passed (see Testing Guide §8).
