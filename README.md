# DEADLINE ZERO

**AI-Powered Institutional & Educational Procurement Intelligence Platform**

> **Find. Qualify. Prepare. Pursue.**

DEADLINE ZERO helps small and medium-sized Indian IT companies and software agencies discover verified government and education-sector tenders, analyze tender PDFs with page-level evidence, assess eligibility (`PASS`, `FAIL`, `UNKNOWN`, `REVIEW`) against their Company DNA, manage credentials, and run bid workflows.

---

## Implemented Capabilities (MVP + P1 Pilot Expansion)

- **Authentication & Multi-Tenant Isolation** (`FR-01`): Registration, login/logout, Argon2id password hashing, JWT bearer auth, password reset token flow, multi-organization membership, invitations, audit logs, and 5-tier RBAC (`owner`, `admin`, `bd_manager`, `tender_manager`, `viewer`).
- **Company DNA** (`FR-02`): Company registration & tax profile (GSTIN, PAN), technical capability categories, multi-year financial turnover records with automatic 3-year average calculation, project experience, certifications, live completeness score, and strict distinction between `self_declared` claims and `verified` evidence.
- **Tender Analyzer** (`FR-03`, `FR-04`): Immutable PDF upload (up to 20 MB), SHA-256 hashing, PyMuPDF (`pymupdf`) page-level text extraction, scanned PDF detection (`ocr_required` flagging), structured requirement extraction with exact page numbers and excerpts, and human review confirmation.
- **Intelligence Engine & Bid-Readiness Report** (`FR-05`, `FR-06`): Configurable 5-dimension relevance scoring (30% Technical, 25% Experience, 20% Scope, 15% Financial, 10% Geographic), clause-by-clause `PASS` / `FAIL` / `UNKNOWN` / `REVIEW` evaluation with Indian Lakh/Crore parsing, corrective actions, human override, and explicit non-legal advisory disclaimer.
- **Credential Vault** (`FR-07`): Categorized compliance document storage, immutable file versioning (`v1`, `v2`, ...), expiry tracking (`is_expired`, `is_expiring_soon`), requirement mapping, and audited downloads.
- **Opportunity Radar** (`FR-08`): Official procurement source registry, verified-source-only opportunity ingestion with duplicate prevention, multi-filter search, and corrigenda history with automatic deadline updates.
- **Bid Workspace, Notifications & Live Dashboard** (`FR-09`, `FR-10`, Section 8): Bid/no-bid tracking, 10-stage bid pipeline, compliance tasks linked to credentials/team members, in-app notifications, and real-time PostgreSQL-computed dashboard metrics.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, `lucide-react` |
| Backend | Python 3.11+, FastAPI, SQLAlchemy 2 (async), Pydantic v2, Alembic, PyMuPDF |
| Security | Argon2id (`argon2-cffi`), JWT (`pyjwt`), SHA-256 token & file hashing |
| Database | PostgreSQL 16 (`pgvector/pgvector:pg16`, `asyncpg`) |
| Cache / Queue | Redis 7 (`redis:7-alpine`) |

---

## Documentation Index

- [System Architecture & Security](docs/architecture.md)
- [REST API Reference](docs/api-reference.md)
- [Database Schema & Migrations](docs/database-schema.md)
- [Production Deployment Guide (Docker + Caddy)](docs/deployment.md)
- [User & Pilot Operator Guide](docs/user-guide.md)
- [Infrastructure Notes](infra/README.md)

---

## Local Development Setup

### Prerequisites

- Node.js 20.9+ and npm
- Python 3.11+ (or `uv`)
- Docker Desktop / Docker Engine
- `psql` (optional, for direct DB inspection)

### 1. Start PostgreSQL and Redis

```bash
cp .env.example .env
docker compose up -d db redis
```

PostgreSQL initializes automatically with `infra/init-db.sql` (`CREATE EXTENSION IF NOT EXISTS vector;`).

### 2. Configure, Migrate, and Start the API

```bash
cd apps/api
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

- API Base URL: `http://localhost:8000/api/v1`
- Swagger UI: `http://localhost:8000/docs`
- DB Readiness Check: `http://localhost:8000/api/v1/health/ready`

### 3. Configure and Start the Web App

```bash
cd apps/web
npm install
cp .env.example .env.local
npm run dev
```

- Web App: `http://localhost:3000`

---

## Verification & Quality Checks

### Backend (`apps/api`)

```bash
cd apps/api
.venv/Scripts/ruff.exe check .
.venv/Scripts/pytest.exe -v
```

### Frontend (`apps/web`)

```bash
cd apps/web
npm run lint
npm run build
```

---

## Engineering & Product Guardrails

1. **Evidence before AI conclusions**: Every extracted requirement retains source document ID, page number, and exact text excerpt.
2. **`UNKNOWN` is never `PASS`**: Missing or partial company evidence (e.g., 2 years of turnover when 3 are required) is flagged `UNKNOWN`.
3. **Advisory output only**: Eligibility reports are decision-support tools and are never represented as legally binding eligibility certificates.
4. **Tenant isolation by design**: Every organization-owned record enforces `organization_id` scoping and membership/role checks.
5. **Verified sources only**: Opportunity Radar accepts live opportunities exclusively from verified official procurement sources.
6. **Immutable source documents**: Uploaded tender PDFs and credential file versions are preserved intact.
