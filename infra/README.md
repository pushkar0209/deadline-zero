# Infrastructure

Local dependencies are defined in the root `docker-compose.yml`:

- PostgreSQL 16 with pgvector extension available in the image
- Redis 7 for future background tasks and caching

Before production, move to managed services, rotate all credentials, configure private networking, TLS, backups, restore tests, monitoring, and tenant-aware access controls.
