# Production Deployment Guide

DEADLINE ZERO supports two production deployment architectures:
1. **Option A — Split Managed Cloud (Vercel + Render)** — fastest public deployment with zero server maintenance (`render.yaml` + `apps/web/vercel.json`).
2. **Option B — Self-Hosted Single VM (Docker Compose + Caddy)** — full stack with persistent local disk and automatic Let's Encrypt HTTPS (`docker-compose.prod.yml`).

---

## Option A: Vercel (Frontend) + Render (Backend, PostgreSQL, Redis)

### 1. Push Repository to GitHub
Ensure `.env`, `.env.local`, and `.env.prod` are excluded (`.gitignore` already ignores them), commit the repository, and push to GitHub.

### 2. Deploy Backend, PostgreSQL & Redis via Render Blueprint (`render.yaml`)
1. Open the Render Dashboard → **New +** → **Blueprint**.
2. Connect your GitHub repository; Render reads `render.yaml` and provisions:
   - `deadline-zero-db` (PostgreSQL)
   - `deadline-zero-redis` (Key Value / Redis)
   - `deadline-zero-api` (Docker Web Service from `apps/api/Dockerfile`, running `alembic upgrade head` on startup and health-checking `/api/v1/health/ready`)
3. Set `CORS_ORIGINS` on `deadline-zero-api` to your Vercel production URL (e.g. `https://your-app.vercel.app` or `https://app.deadlinezero.in`).
4. Note your live Render backend URL (e.g. `https://deadline-zero-api.onrender.com`).

### 3. Deploy Next.js Frontend on Vercel (`apps/web`)
1. Import the same GitHub repository in Vercel.
2. Set **Root Directory** to `apps/web` (Vercel reads `apps/web/vercel.json`).
3. Add Environment Variable:
   - `NEXT_PUBLIC_API_URL=https://deadline-zero-api.onrender.com/api/v1` (or `https://api.deadlinezero.in/api/v1`)
4. Deploy and copy your live Vercel URL into `CORS_ORIGINS` on Render.

### Cost & Limitations (Free Tier)
- **Vercel Hobby**: \$0/mo (non-commercial evaluation; Pro is \$20/mo for commercial teams).
- **Render Free Tier**: \$0/mo for web service (sleeps after 15 min idle; **ephemeral disk** means uploaded PDFs/credentials reset on redeploy unless upgraded to Starter \$7/mo + Persistent Disk or Cloudflare R2) and Free Postgres expires after 30 days (Starter Postgres \$7/mo or Neon Free Tier \$0/mo).

---

## Option B: Self-Hosted VPS / Cloud VM (Docker Compose + Caddy)

This guide covers deploying the full DEADLINE ZERO stack (`web`, `api`, `db`, `redis`, `proxy`) on any Linux VPS or Cloud VM (Ubuntu/Debian) with automatic HTTPS via Caddy.

---

## 1. Server Requirements

- Ubuntu 22.04+ or Debian 12+ (2 vCPU, 4 GB RAM recommended)
- Docker Engine + Docker Compose plugin (`docker compose version`)
- Open firewall ports `80/tcp` (HTTP) and `443/tcp` (HTTPS)
- A domain DNS `A` record pointing to your server IP (e.g., `app.deadlinezero.in`)

---

## 2. Configure Production Secrets

```bash
git clone <your-repo-url> deadline-zero
cd deadline-zero
cp .env.prod.example .env.prod
```

Generate strong secrets and edit `.env.prod`:

```bash
# Generate SECRET_KEY and POSTGRES_PASSWORD
openssl rand -hex 32
openssl rand -base64 24
```

Set in `.env.prod`:
- `POSTGRES_PASSWORD=<generated>`
- `SECRET_KEY=<generated>`
- `SITE_ADDRESS=app.deadlinezero.in` (your domain for automatic Let's Encrypt TLS)
- `CORS_ORIGINS=https://app.deadlinezero.in`
- `NEXT_PUBLIC_API_URL=/api/v1`

---

## 3. Build & Start Production Stack

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml up --build -d
```

On startup:
- `db` initializes PostgreSQL 16 with `pgvector` (`infra/init-db.sql`).
- `api` automatically runs `alembic upgrade head` and launches `uvicorn` with 2 workers.
- `web` launches the standalone Next.js 16 production server.
- `proxy` (Caddy) routes `/api/*` and `/docs` to `api:8000` and all UI routes to `web:3000`, automatically provisioning TLS certificates when `SITE_ADDRESS` is a domain name.

---

## 4. Verify Deployment

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml ps
curl -s https://app.deadlinezero.in/api/v1/health/ready
```

Expected response:
```json
{"status":"ok","service":"deadline-zero-api","database":"connected"}
```

---

## 5. Backups & Operations

### PostgreSQL Backup

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml exec -T db \
  pg_dump -U deadline_zero deadline_zero > backup_$(date +%F).sql
```

### View Logs

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml logs -f api web proxy
```

### Zero-Config Rolling Update

```bash
git pull
docker compose --env-file .env.prod -f docker-compose.prod.yml up --build -d
```
