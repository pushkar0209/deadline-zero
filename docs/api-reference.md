# REST API Reference

Base URL (local development): `http://localhost:8000/api/v1`

Interactive OpenAPI / Swagger UI is available at `http://localhost:8000/docs` when the API server is running.

All authenticated endpoints require:
```http
Authorization: Bearer <access_token>
```

---

## 1. System Health (`app/api/routes/health.py`)

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/` (root, outside `/api/v1`) | None | Service metadata (`name`, `docs`, `health`) |
| `GET` | `/api/v1/health` | None | API liveness check (`status`, `service`, `environment`) |
| `GET` | `/api/v1/health/ready` | None | Executes `SELECT 1` against PostgreSQL (`database: "connected"` or `"unavailable"`) |

---

## 2. Authentication (`app/api/routes/auth.py`)

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | None | Register user (`email`, `full_name`, `password`, optional `organization_name`). Hashes password with Argon2id and returns JWT + memberships. |
| `POST` | `/api/v1/auth/login` | None | Authenticate user and return JWT + memberships. |
| `POST` | `/api/v1/auth/logout` | Bearer | Records `user.logged_out` audit event. |
| `GET` | `/api/v1/auth/me` | Bearer | Returns current `UserSummary` and active `memberships`. |
| `POST` | `/api/v1/auth/password-reset/request` | None | Issues a 30-minute opaque reset token (returned in response body only in `development`/`test`). |
| `POST` | `/api/v1/auth/password-reset/confirm` | None | Verifies reset token, updates Argon2id hash, and invalidates token. |

---

## 3. Organizations, Memberships, RBAC & Audit (`app/api/routes/organizations.py`)

| Method | Path | Required Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/organizations` | Any authenticated | Lists active organizations the caller belongs to. |
| `POST` | `/api/v1/organizations` | Any authenticated | Creates a new organization with the caller as `owner`. |
| `POST` | `/api/v1/organizations/invitations/accept` | Any authenticated | Accepts an invitation token (verifies email matches signed-in user). |
| `GET` | `/api/v1/organizations/{org_id}` | Member | Returns organization details and caller's role. |
| `PATCH` | `/api/v1/organizations/{org_id}` | `owner`, `admin` | Updates `name`, `city`, or `state`. |
| `GET` | `/api/v1/organizations/{org_id}/members` | Member | Lists organization members and roles. |
| `POST` | `/api/v1/organizations/{org_id}/invitations` | `owner`, `admin` | Creates a 7-day invitation (`owner` invite requires `owner`). |
| `GET` | `/api/v1/organizations/{org_id}/invitations` | `owner`, `admin` | Lists organization invitations. |
| `PATCH` | `/api/v1/organizations/{org_id}/members/{member_id}` | `owner`, `admin` | Updates member role (prevents demoting the last owner). |
| `DELETE` | `/api/v1/organizations/{org_id}/members/{member_id}` | `owner`, `admin` | Removes member (prevents removing the last owner). |
| `GET` | `/api/v1/organizations/{org_id}/audit-logs` | `owner`, `admin` | Lists up to 100 latest audit events for `{org_id}`. |

---

## 4. Company DNA (`app/api/routes/company_dna.py`)

Write operations require `owner`, `admin`, `bd_manager`, or `tender_manager`.

| Method | Path | Required Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/organizations/{org_id}/company-dna` | Member | Returns profile, services, financials, projects, certifications, and computed `summary` (`completeness_percent`, `average_annual_turnover_inr`, `verified_items_count`, `self_declared_items_count`). |
| `PUT` | `/api/v1/organizations/{org_id}/company-dna/profile` | Write role | Creates or updates company registration, GSTIN, PAN, office, incorporation year, and employee strength. |
| `POST` | `/api/v1/organizations/{org_id}/company-dna/services` | Write role | Adds a technical capability category. |
| `DELETE` | `/api/v1/organizations/{org_id}/company-dna/services/{service_id}` | Write role | Deletes a technical capability. |
| `POST` | `/api/v1/organizations/{org_id}/company-dna/financials` | Write role | Adds annual turnover record (`409` if `financial_year` already exists). |
| `DELETE` | `/api/v1/organizations/{org_id}/company-dna/financials/{financial_id}` | Write role | Deletes a financial record. |
| `POST` | `/api/v1/organizations/{org_id}/company-dna/projects` | Write role | Adds past project experience with work order & completion certificate flags. |
| `DELETE` | `/api/v1/organizations/{org_id}/company-dna/projects/{project_id}` | Write role | Deletes a project record. |
| `POST` | `/api/v1/organizations/{org_id}/company-dna/certifications` | Write role | Adds ISO/OEM/tax/registration certification. |
| `DELETE` | `/api/v1/organizations/{org_id}/company-dna/certifications/{certification_id}` | Write role | Deletes a certification record. |

---

## 5. Tender Analyzer (`app/api/routes/tenders.py`)

| Method | Path | Required Role | Description |
|---|---|---|---|
| `POST` | `/api/v1/organizations/{org_id}/tenders` | Write role | Multipart upload (`file`, optional `title`, `original_source_url`). Validates PDF (<= 20 MB), extracts page text via PyMuPDF, flags `ocr_required` if scanned, and extracts cited requirements. |
| `GET` | `/api/v1/organizations/{org_id}/tenders` | Member | Lists uploaded tenders (`limit`, `offset`). |
| `GET` | `/api/v1/organizations/{org_id}/tenders/{tender_id}` | Member | Returns tender metadata, extracted `pages`, and `requirements`. |
| `GET` | `/api/v1/organizations/{org_id}/tenders/{tender_id}/download` | Member | Streams original immutable PDF and writes `tender.downloaded` audit log. |
| `PATCH` | `/api/v1/organizations/{org_id}/tenders/{tender_id}/requirements/{requirement_id}` | Write role | Updates requirement `review_status` (`pending_review`, `confirmed`, `rejected`). |

---

## 6. Intelligence Engine & Bid-Readiness Report (`app/api/routes/intelligence.py`)

| Method | Path | Required Role | Description |
|---|---|---|---|
| `POST` | `/api/v1/organizations/{org_id}/tenders/{tender_id}/evaluate` | Write role | Evaluates Company DNA against tender requirements. Accepts optional `weights` summing to 100. Returns match scores, `PASS`/`FAIL`/`UNKNOWN`/`REVIEW` assessments, and advisory disclaimer. |
| `GET` | `/api/v1/organizations/{org_id}/tenders/{tender_id}/report` | Member | Retrieves the latest Bid-Readiness Report for `{tender_id}`. |
| `PATCH` | `/api/v1/organizations/{org_id}/tenders/{tender_id}/assessments/{assessment_id}` | Write role | Sets human override (`human_status`) and `human_notes`. |

---

## 7. Credential Vault (`app/api/routes/vault.py`)

| Method | Path | Required Role | Description |
|---|---|---|---|
| `POST` | `/api/v1/organizations/{org_id}/credentials` | Write role | Multipart upload (`file`, `title`, `category`, optional `issuer`, `reference_number`, `issued_date`, `expiry_date`, `mapped_requirement_id`, `notes`). Emits `expiring_credential` notification if expiring within 30 days. |
| `POST` | `/api/v1/organizations/{org_id}/credentials/{credential_id}/versions` | Write role | Uploads a new immutable version (`v2`, `v3`, ...) and optionally updates `expiry_date`. |
| `GET` | `/api/v1/organizations/{org_id}/credentials` | Member | Lists credentials (optional filters: `category`, `expiring_within_days`). |
| `GET` | `/api/v1/organizations/{org_id}/credentials/{credential_id}/download` | Member | Streams latest or specified `?version=N` file and logs download. |

---

## 8. Opportunity Radar & Corrigenda (`app/api/routes/radar.py`)

| Method | Path | Required Role | Description |
|---|---|---|---|
| `POST` | `/api/v1/organizations/{org_id}/sources` | Write role | Registers a procurement portal source (`name`, `portal_url`, `jurisdiction`, `is_official`). |
| `GET` | `/api/v1/organizations/{org_id}/sources` | Member | Lists registered procurement sources. |
| `POST` | `/api/v1/organizations/{org_id}/opportunities` | Write role | Ingests a verified opportunity (`is_official` source required, rejects duplicate `external_reference` with `409`). |
| `GET` | `/api/v1/organizations/{org_id}/opportunities` | Member | Filters verified opportunities (`category`, `state`, `tender_status`, `issuing_authority`, `keyword`, `min_value`, `max_value`, `limit`, `offset`). |
| `POST` | `/api/v1/organizations/{org_id}/opportunities/{opportunity_id}/corrigenda` | Write role | Records a corrigendum, sets status to `corrigendum_issued`, optionally updates `submission_deadline`, and creates a `tender_corrigendum` notification. |

---

## 9. Bid Workspace, Notifications & Dashboard (`app/api/routes/bids.py`, `app/api/routes/dashboard.py`)

| Method | Path | Required Role | Description |
|---|---|---|---|
| `POST` | `/api/v1/organizations/{org_id}/bids` | Write role | Creates a bid project linked optionally to `opportunity_id` / `tender_document_id`. |
| `GET` | `/api/v1/organizations/{org_id}/bids` | Member | Lists bid projects with nested compliance tasks. |
| `PATCH` | `/api/v1/organizations/{org_id}/bids/{bid_id}` | Write role | Updates `decision` (`pending`, `bid`, `no_bid`), `status`, `submission_deadline`, and `notes`. |
| `POST` | `/api/v1/organizations/{org_id}/bids/{bid_id}/tasks` | Write role | Adds a compliance task (optionally assigned to a member and linked to a credential) and emits a `pending_bid_task` notification. |
| `PATCH` | `/api/v1/organizations/{org_id}/bids/{bid_id}/tasks/{task_id}` | Write role | Updates task `status` (`todo`, `in_progress`, `done`), assignee, credential, or notes. |
| `GET` | `/api/v1/organizations/{org_id}/notifications` | Member | Lists in-app notifications (optional `?unread_only=true`). |
| `PATCH` | `/api/v1/organizations/{org_id}/notifications/{notification_id}/read` | Member | Marks a notification as read. |
| `GET` | `/api/v1/organizations/{org_id}/dashboard` | Member | Computes live dashboard metrics, Company DNA completeness, recent opportunities, recent tenders, and active bid pipeline. |
