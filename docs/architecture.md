# System Architecture

DEADLINE ZERO is structured as a monorepo with a Next.js App Router frontend (`apps/web`), an asynchronous FastAPI backend (`apps/api`), and Docker-managed PostgreSQL (`pgvector/pgvector:pg16`) + Redis (`redis:7-alpine`) services (`docker-compose.yml`, `infra/`).

## Repository Layout

```text
deadline-zero/
├── docker-compose.yml            # Local PostgreSQL (pgvector) & Redis services
├── .env.example                  # Docker Compose environment template
├── README.md
├── docs/                         # Project documentation
├── infra/
│   ├── init-db.sql               # Enables pgvector extension on first boot
│   └── README.md
└── apps/
    ├── api/                      # FastAPI backend
    │   ├── alembic/              # Database migration scripts
    │   ├── alembic.ini
    │   ├── pyproject.toml
    │   ├── .env.example
    │   ├── tests/                # Pytest async integration tests
    │   └── app/
    │       ├── main.py           # FastAPI application & CORS configuration
    │       ├── core/             # Settings (config.py) & security (security.py)
    │       ├── db/               # Async SQLAlchemy engine, session, declarative Base
    │       ├── models/           # SQLAlchemy ORM models
    │       ├── schemas/          # Pydantic v2 request/response contracts
    │       ├── services/         # Domain logic (PDF processor, extractor, intelligence, audit)
    │       └── api/
    │           ├── deps.py       # Auth, tenant isolation & RBAC dependencies
    │           └── routes/       # Versioned API routers (/api/v1)
    └── web/                      # Next.js 16 frontend
        ├── package.json
        ├── .env.example
        └── src/
            ├── lib/api.ts        # Typed REST API client & token/org storage helpers
            ├── components/       # Shared UI components (DashboardOverview, ApiStatusPill)
            └── app/              # App Router pages (/, /login, /signup, /team, /company-dna, /tenders, /eligibility, /vault, /radar, /bids, /notifications)
```

---

## High-Level Data Flow

```mermaid
flowchart LR
    A["User Registers & Creates Organization"] --> B["Company DNA Profile & Credentials"]
    C["Upload Tender PDF (max 20 MB)"] --> D["PyMuPDF Page Extraction & OCR Check"]
    D --> E["Evidence-Backed Requirement Extraction"]
    B --> F["Company-to-Tender Matching (30/25/20/15/10%)"]
    E --> F
    F --> G["Eligibility Engine (PASS / FAIL / UNKNOWN / REVIEW)"]
    G --> H["Bid-Readiness Report & Human Review"]
    H --> I["Bid Workspace, Tasks & Notifications"]
```

---

## Security & Tenant Isolation Model

### 1. Password & Token Security (`app/core/security.py`)

- **Password hashing**: Argon2id via `argon2-cffi` (`PasswordHasher`).
- **Access tokens**: Signed HS256 JWTs (`pyjwt`) carrying `sub` (user UUID), `email`, `type: "access"`, `iat`, `exp`, and `jti`.
- **Opaque tokens**: Password reset tokens and organization invitation tokens are generated with `secrets.token_urlsafe(32)` and stored only as SHA-256 hashes (`hash_opaque_token`).

### 2. Multi-Tenant Data Isolation (`app/api/deps.py`)

- Every organization-owned table includes a foreign key `organization_id` referencing `organizations.id`.
- Every tenant-scoped route mounts under `/api/v1/organizations/{org_id}/...` and injects `get_current_org_membership`.
- `get_current_org_membership` verifies that the authenticated user (`get_current_user`) has an active `OrganizationMember` record for `{org_id}` on an active `Organization`. Non-members receive `403 Forbidden`.
- All queries and mutations filter explicitly by `organization_id == membership.organization_id`.

### 3. Role-Based Access Control (RBAC)

`require_org_roles(*allowed_roles)` enforces role checks per endpoint:

| Role | Read Org / DNA / Tenders / Reports / Bids | Manage Org Settings / Members / Invites / Audit Logs | Edit DNA / Upload Tenders / Evaluate / Manage Bids & Vault |
|---|---|---|---|
| `owner` | Yes | Yes (including owner changes) | Yes |
| `admin` | Yes | Yes (cannot modify `owner` role) | Yes |
| `bd_manager` | Yes | No | Yes |
| `tender_manager` | Yes | No | Yes |
| `viewer` | Yes | No | No (`403 Forbidden`) |

### 4. Audit Logging (`app/services/audit.py`)

Security-sensitive and business-critical actions are persisted to `audit_logs`, including:
- User registration, login, logout, password reset requests & confirmations
- Organization creation/updates, invitations, acceptance, role updates, member removals
- Company DNA updates
- Tender uploads, downloads, and requirement reviews
- Eligibility evaluations and human status overrides
- Credential vault uploads, version additions, and downloads
- Procurement source registration, opportunity ingestion, corrigenda, and bid project actions

---

## PDF Processing & Intelligence Safeguards

1. **File validation & immutability** (`app/services/tender_processor.py`): Validates `.pdf` extension, non-empty size up to `20 MB` (`max_tender_pdf_bytes`), and `%PDF-` header. Computes SHA-256 hash and writes the original binary to private storage (`storage/<org_id>/<doc_id>.pdf`).
2. **Scanned PDF detection**: Extracts per-page text with `pymupdf`. Pages under 30 non-whitespace characters are marked `is_scanned_candidate = True`. If all pages are scanned candidates or total non-whitespace text is `< 40` characters, `ocr_required = True` (`extraction_status = "ocr_required"`), and no requirements are guessed.
3. **Evidence-backed extraction** (`app/services/tender_extractor.py`): Every extracted `TenderRequirement` stores `page_number`, `source_excerpt`, `extraction_confidence`, and `review_status = "pending_review"`.
4. **Strict separation of relevance vs. eligibility** (`app/services/intelligence_engine.py`):
   - **Relevance score** uses configurable weights (default: Technical 30%, Experience 25%, Scope 20%, Financial 15%, Geographic 10%).
   - **Mandatory eligibility** evaluates clauses individually into `PASS`, `FAIL`, `UNKNOWN`, or `REVIEW`. A high relevance score never overrides a `FAIL` or `UNKNOWN` mandatory condition.
   - **Advisory disclaimer**: All reports include the non-binding advisory notice from `ADVISORY_DISCLAIMER`.
