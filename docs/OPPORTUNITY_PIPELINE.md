# DEADLINE ZERO — Real-Time Opportunity Aggregation Pipeline

## Architecture Overview
`BaseOpportunityAdapter` ([source_adapters.py](../apps/api/app/services/source_adapters.py)) provides a uniform connector interface (`fetch_opportunities`, `normalize_record`, `validate_record`, `get_source_timestamp`, `get_official_url`, `health_check`, `sync_status`).

### Configured Authorized Public Adapters
1. `remotive_api` — Remotive Public Remote Jobs & Internships API
2. `arbeitnow_api` — Arbeitnow Public Tech & Graduate Roles API
3. `devpost_api` — Devpost Open Hackathons API
4. `hackernews_api` — Hacker News / YC Startup Jobs Firebase API
5. `jobicy_api` — Jobicy Remote Internships & Tech Roles API
6. `GenericFeedAdapter` — RSS/Atom, JSON Feed, and HTML JSON-LD (`Schema.org`)

## Data Versioning, Deduplication & Reliability
- **Raw Preservation:** `opportunity_raw_records` stores raw payloads & SHA-256 hashes per `(source_id, external_id)`.
- **Deduplication:** Matches across `(source_id, external_id)`, canonical URL, and normalized `(organization, title)` similarity (`>= 0.88`), retaining cross-source attribution in `opportunity_source_references` and logging merges in `opportunity_duplicates`.
- **Change Tracking & Expiry:** `opportunity_changes` records deadline & status transitions; `expire_past_opportunities` marks expired opportunities and removes them from active feeds while preserving historical records.
- **Circuit Breaker & Failure Recovery:** Repeated source failures (`consecutive_failures >= 3`) open a 60-minute circuit breaker without halting other sources, logging failures to `ingestion_errors` and `source_sync_logs`.
- **Live Frontend Updates:** `GET /api/v1/opportunities/stream` emits Server-Sent Events (`stats`) whenever `total_live` or `last_checked_at` changes, with 60s client polling fallback in `OpportunityExplorer`.

## Adding a New Source Adapter
1. Subclass `BaseOpportunityAdapter` in `apps/api/app/services/source_adapters.py`.
2. Register the adapter key in `ADAPTER_REGISTRY`.
3. Add the source via `/admin` (**Add Source**) or `POST /api/v1/admin/sources`.
