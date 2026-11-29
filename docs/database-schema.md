# Database Schema & Migrations

DEADLINE ZERO uses PostgreSQL 16 (`pgvector/pgvector:pg16`) with SQLAlchemy 2 async ORM and Alembic migrations (`apps/api/alembic/`).

## Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ ORGANIZATION_MEMBERS : belongs_to
    USERS ||--o{ PASSWORD_RESET_TOKENS : resets
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERS : contains
    ORGANIZATIONS ||--o{ ORGANIZATION_INVITATIONS : invites
    ORGANIZATIONS ||--|| COMPANY_PROFILES : owns
    ORGANIZATIONS ||--o{ COMPANY_SERVICES : offers
    ORGANIZATIONS ||--o{ COMPANY_FINANCIALS : reports
    ORGANIZATIONS ||--o{ COMPANY_PROJECTS : delivered
    ORGANIZATIONS ||--o{ COMPANY_CERTIFICATIONS : holds
    ORGANIZATIONS ||--o{ CREDENTIALS : stores
    CREDENTIALS ||--o{ CREDENTIAL_VERSIONS : versions
    ORGANIZATIONS ||--o{ PROCUREMENT_SOURCES : monitors
    PROCUREMENT_SOURCES ||--o{ OPPORTUNITIES : publishes
    OPPORTUNITIES ||--o{ CORRIGENDA : amended_by
    ORGANIZATIONS ||--o{ TENDER_DOCUMENTS : uploads
    TENDER_DOCUMENTS ||--o{ TENDER_DOCUMENT_PAGES : contains
    TENDER_DOCUMENTS ||--o{ TENDER_REQUIREMENTS : extracts
    TENDER_DOCUMENTS ||--o{ COMPANY_TENDER_MATCHES : scored_by
    TENDER_REQUIREMENTS ||--o{ ELIGIBILITY_ASSESSMENTS : evaluated_by
    ORGANIZATIONS ||--o{ BID_PROJECTS : manages
    BID_PROJECTS ||--o{ BID_TASKS : tracks
    ORGANIZATIONS ||--o{ NOTIFICATIONS : notifies
    ORGANIZATIONS ||--o{ AUDIT_LOGS : audits
```

---

## Tables by Module

### 1. Auth & Tenancy (`app/models/user.py`, `app/models/organization.py`, `app/models/audit.py`)

| Table | Purpose | Key Constraints / Notes |
|---|---|---|
| `users` | User accounts | `email` unique, `password_hash` (Argon2id) |
| `password_reset_tokens` | Single-use password reset tokens | `token_hash` (SHA-256) unique, `expires_at`, `used_at` |
| `organizations` | Tenant organizations | `slug` unique, `city`, `state`, `is_active` |
| `organization_members` | User-to-organization memberships & RBAC role | Unique `(organization_id, user_id)`; roles: `owner`, `admin`, `bd_manager`, `tender_manager`, `viewer` |
| `organization_invitations` | Pending/accepted team invitations | `token_hash` (SHA-256) unique, `expires_at`, `accepted_at` |
| `audit_logs` | Immutable action audit trail | Nullable `organization_id` & `actor_user_id`, `action`, `target_type`, `target_id`, JSON `details` |

### 2. Company DNA (`app/models/company_dna.py`)

| Table | Purpose | Key Constraints / Notes |
|---|---|---|
| `company_profiles` | Core legal & tax company profile | 1:1 per `organization_id` (`uq_company_profiles_org`), `gstin`, `pan`, `incorporation_year`, `employee_strength` |
| `company_services` | Technical capability categories | `category`, `experience_years`, `evidence_status` (`self_declared` \| `verified`) |
| `company_financials` | Annual financial turnover records | Unique `(organization_id, financial_year)` (`uq_company_financials_org_fy`), `annual_turnover_inr` (`Numeric(16,2)`), `audited_statement_available` |
| `company_projects` | Historical project experience | `client_category`, `contract_value_inr`, `has_work_order`, `has_completion_certificate`, `evidence_status` |
| `company_certifications` | Quality & statutory certifications | `certification_type`, `issuer`, `certificate_number`, `issued_date`, `expiry_date`, `evidence_status` |

### 3. Tender Analyzer (`app/models/tender.py`)

| Table | Purpose | Key Constraints / Notes |
|---|---|---|
| `tender_documents` | Uploaded tender PDF metadata | `file_hash` (SHA-256), `storage_path`, `page_count`, `extraction_status` (`pending` \| `extracted` \| `ocr_required` \| `failed`), `ocr_required` |
| `tender_document_pages` | Extracted page-by-page text | Unique `(tender_document_id, page_number)`, `text_content`, `char_count`, `is_scanned_candidate` |
| `tender_requirements` | Structured extracted clauses | `category`, `is_mandatory`, `page_number`, `source_excerpt`, `extraction_confidence`, `review_status` (`pending_review` \| `confirmed` \| `rejected`) |

### 4. Intelligence Engine (`app/models/intelligence.py`)

| Table | Purpose | Key Constraints / Notes |
|---|---|---|
| `company_tender_matches` | Relevance match scores per org & tender | Unique `(organization_id, tender_document_id)`, weighted breakdown & JSON `matching_evidence`, `missing_information`, `qualification_gaps` |
| `eligibility_assessments` | Clause-level eligibility verdicts | Unique `(organization_id, tender_requirement_id)`, `status` & `human_status` (`PASS` \| `FAIL` \| `UNKNOWN` \| `REVIEW`), `calculation_detail`, `explanation`, `corrective_action` |

### 5. Credential Vault (`app/models/vault.py`)

| Table | Purpose | Key Constraints / Notes |
|---|---|---|
| `credentials` | Categorized compliance documents | `category`, `expiry_date`, `current_version`, optional `mapped_requirement_id` |
| `credential_versions` | Immutable file versions per credential | Unique `(credential_id, version_number)`, `storage_path`, `file_hash` |

### 6. Opportunity Radar (`app/models/radar.py`)

| Table | Purpose | Key Constraints / Notes |
|---|---|---|
| `procurement_sources` | Official tender portal connectors/sources | `portal_url`, `is_official`, `last_checked_at` |
| `opportunities` | Verified live tender opportunities | Unique `(organization_id, external_reference)`, `tender_status` (`live` \| `corrigendum_issued` \| `closed` \| `cancelled`), `is_verified_source` |
| `corrigenda` | Tender amendment / deadline history | Linked to `opportunity_id`, `new_submission_deadline`, `issued_at` |

### 7. Bid Workspace & Notifications (`app/models/bids.py`)

| Table | Purpose | Key Constraints / Notes |
|---|---|---|
| `bid_projects` | Bid tracking & bid/no-bid decisions | `decision` (`pending` \| `bid` \| `no_bid`), 10-stage `status`, `submission_deadline` |
| `bid_tasks` | Compliance tasks per bid project | `status` (`todo` \| `in_progress` \| `done`), optional `assignee_user_id`, `credential_id` |
| `notifications` | In-app alerts | `notification_type`, `is_read`, `entity_type`, `entity_id` |

---

## Alembic Migrations

Applied migrations in `apps/api/alembic/versions/`:

1. `1b24f760ce16_milestone_002_auth_tenancy.py` — Users, organizations, memberships, invitations, password reset tokens, audit logs
2. `66ce73b6bc88_milestone_003_company_dna.py` — Company DNA profile, services, financials, projects, certifications
3. `8a2fa6048a77_phase_3_tender_analyzer.py` — Tender documents, pages, extracted requirements
4. `845bc84f9172_phase_4_intelligence_engine.py` — Company-tender matches and eligibility assessments
5. `f2d737b4dd56_phase_5_6_p1_pilot_expansion.py` — Credential vault, opportunity radar, corrigenda, bid projects, bid tasks, notifications

Common migration commands (from `apps/api/`):

```bash
# Check current revision
.venv/Scripts/alembic.exe current

# Apply all pending migrations
.venv/Scripts/alembic.exe upgrade head

# Autogenerate a new migration after editing app/models/
.venv/Scripts/alembic.exe revision --autogenerate -m "describe_change"
```
