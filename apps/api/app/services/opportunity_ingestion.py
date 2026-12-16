import hashlib
import json
import logging
import re
from datetime import UTC, datetime, timedelta
from difflib import SequenceMatcher
from urllib.parse import urlparse, urlunparse
from urllib.robotparser import RobotFileParser

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bids import Notification
from app.models.integrations import NotificationPreference, SourceSyncLog
from app.models.pipeline_v2 import (
    IngestionError,
    OpportunityChange,
    OpportunityDuplicate,
    OpportunityRawRecord,
    OpportunitySourceReference,
)
from app.models.radar import (
    Opportunity,
    OpportunityStatus,
    OpportunityVerificationStatus,
)
from app.models.student_platform import (
    IngestionRun,
    OpportunitySkill,
    OpportunitySource,
    SavedOpportunity,
    StudentApplication,
)
from app.models.user import User
from app.services.audit import record_audit_log
from app.services.notification_engine import dispatch_smart_notification
from app.services.source_adapters import (
    ArbeitnowAdapter,
    GenericFeedAdapter,
    NormalizedOpportunity,
    RemotiveAdapter,
    get_adapter_for_source,
)

logger = logging.getLogger("deadline_zero.ingestion")


def parse_rss_or_atom(xml_text: str, source: OpportunitySource) -> list[dict]:
    items = GenericFeedAdapter(source).parse_all(xml_text)
    return [
        {
            "external_reference": i.external_id,
            "title": i.title,
            "summary": i.summary,
            "official_apply_url": i.official_apply_url,
            "original_url": i.original_url,
            "issuing_authority": i.issuing_authority,
            "category": i.category,
            "work_mode": i.work_mode,
            "submission_deadline": i.submission_deadline,
            "skills": i.skills,
        }
        for i in items
    ]


def parse_json_feed(payload_text: str, source: OpportunitySource) -> list[dict]:
    src = OpportunitySource(name=source.name, source_type="json_feed", base_url=source.base_url)
    items = GenericFeedAdapter(src).parse_all(payload_text)
    return [
        {
            "external_reference": i.external_id,
            "title": i.title,
            "summary": i.summary,
            "official_apply_url": i.official_apply_url,
            "original_url": i.original_url,
            "issuing_authority": i.issuing_authority,
            "category": i.category,
            "work_mode": i.work_mode,
            "submission_deadline": i.submission_deadline,
            "skills": i.skills,
        }
        for i in items
    ]


def parse_html_jsonld(html_text: str, source: OpportunitySource) -> list[dict]:
    items: list[dict] = []
    for match in re.finditer(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    ):
        try:
            block = json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            continue
        for node in block if isinstance(block, list) else [block]:
            if isinstance(node, dict) and str(node.get("@type") or "").lower() in {"jobposting", "event"}:
                hiring = node.get("hiringOrganization") or {}
                org_name = hiring.get("name") if isinstance(hiring, dict) else source.name
                items.append(
                    {
                        "title": str(node.get("title") or node.get("name") or ""),
                        "issuing_authority": str(org_name or source.name),
                        "official_apply_url": str(node.get("url") or source.base_url),
                    }
                )
    return items


def parse_remotive_api(payload_text: str, source: OpportunitySource) -> list[dict]:
    adapter = RemotiveAdapter(source)
    data = json.loads(payload_text)
    out = []
    for raw in list(data.get("jobs") or [])[:30]:
        norm = adapter.normalize_record(raw)
        if norm:
            out.append({"title": norm.title, "category": norm.category, "skills": norm.skills, "work_mode": norm.work_mode})
    return out


def parse_arbeitnow_api(payload_text: str, source: OpportunitySource) -> list[dict]:
    adapter = ArbeitnowAdapter(source)
    data = json.loads(payload_text)
    out = []
    for raw in list(data.get("data") or [])[:30]:
        norm = adapter.normalize_record(raw)
        if norm:
            out.append({"title": norm.title, "category": norm.category, "skills": norm.skills, "work_mode": norm.work_mode})
    return out


def _canonical_url(url: str) -> str:
    parsed = urlparse(url.strip())
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path.rstrip("/"), "", "", ""))


def _normalize_text(val: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", val.lower()).strip()


def _similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, _normalize_text(a), _normalize_text(b)).ratio()


async def check_robots_allowed(target_url: str, user_agent: str = "DeadlineZeroBot/1.0") -> bool:
    parsed = urlparse(target_url)
    if not parsed.scheme or not parsed.netloc:
        return False
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            resp = await client.get(robots_url, headers={"User-Agent": user_agent})
            if resp.status_code >= 400:
                return True
            rp = RobotFileParser()
            rp.parse(resp.text.splitlines())
            return rp.can_fetch(user_agent, target_url)
    except (httpx.HTTPError, ValueError):
        return True


async def seed_default_official_sources(db: AsyncSession) -> list[OpportunitySource]:
    defaults = [
        {
            "name": "Remotive Public Remote Jobs & Internships",
            "source_type": "remotive_api",
            "base_url": "https://remotive.com",
            "feed_url": "https://remotive.com/api/remote-jobs?limit=25",
            "is_official": True,
            "sync_interval_minutes": 15,
        },
        {
            "name": "Arbeitnow Public Tech & Graduate Roles",
            "source_type": "arbeitnow_api",
            "base_url": "https://www.arbeitnow.com",
            "feed_url": "https://www.arbeitnow.com/api/job-board-api",
            "is_official": True,
            "sync_interval_minutes": 15,
        },
        {
            "name": "Devpost Open Hackathons",
            "source_type": "devpost_api",
            "base_url": "https://devpost.com",
            "feed_url": "https://devpost.com/api/hackathons?status[]=open",
            "is_official": True,
            "sync_interval_minutes": 30,
        },
        {
            "name": "Hacker News / YC Startup Jobs",
            "source_type": "hackernews_api",
            "base_url": "https://news.ycombinator.com",
            "feed_url": "https://hacker-news.firebaseio.com/v0/jobstories.json",
            "is_official": True,
            "sync_interval_minutes": 30,
        },
        {
            "name": "Jobicy Remote Internships & Tech Roles",
            "source_type": "jobicy_api",
            "base_url": "https://jobicy.com",
            "feed_url": "https://jobicy.com/api/v2/remote-jobs?count=20",
            "is_official": True,
            "sync_interval_minutes": 30,
        },
    ]
    existing = {
        s.feed_url: s
        for s in (await db.execute(select(OpportunitySource))).scalars().all()
    }
    created: list[OpportunitySource] = []
    for item in defaults:
        if item["feed_url"] not in existing:
            src = OpportunitySource(**item, is_active=True, robots_checked=True)
            db.add(src)
            created.append(src)
    if created:
        await db.commit()
    return created


async def expire_past_opportunities(db: AsyncSession) -> int:
    now = datetime.now(UTC)
    rows = (
        await db.execute(
            select(Opportunity).where(
                Opportunity.submission_deadline.is_not(None),
                Opportunity.submission_deadline < now,
                Opportunity.verification_status != OpportunityVerificationStatus.EXPIRED.value,
                Opportunity.verification_status != OpportunityVerificationStatus.REMOVED.value,
            )
        )
    ).scalars().all()
    for opp in rows:
        prev = opp.verification_status
        opp.verification_status = OpportunityVerificationStatus.EXPIRED.value
        opp.tender_status = OpportunityStatus.CLOSED.value
        db.add(
            OpportunityChange(
                opportunity_id=opp.id,
                changed_fields=["verification_status", "tender_status"],
                previous_values={"verification_status": prev},
                new_values={"verification_status": OpportunityVerificationStatus.EXPIRED.value},
                change_summary="Application deadline passed; automatically marked expired.",
            )
        )
    return len(rows)


async def _find_duplicate_opportunity(
    db: AsyncSession,
    *,
    source: OpportunitySource,
    item: NormalizedOpportunity,
) -> tuple[Opportunity | None, float]:
    # 1. Exact external reference match
    by_ext = (
        await db.execute(
            select(Opportunity).where(Opportunity.external_reference == item.external_id)
        )
    ).scalar_one_or_none()
    if by_ext is not None:
        return by_ext, 1.0

    # 2. Canonical URL match across sources
    target_canon = _canonical_url(item.official_apply_url)
    recent_opps = (
        await db.execute(
            select(Opportunity)
            .where(Opportunity.verification_status != OpportunityVerificationStatus.REMOVED.value)
            .order_by(Opportunity.created_at.desc())
            .limit(120)
        )
    ).scalars().all()
    for candidate in recent_opps:
        cand_url = _canonical_url(candidate.official_apply_url or candidate.original_url)
        if cand_url and target_canon and cand_url == target_canon:
            return candidate, 0.98

    # 3. Normalized org + title similarity
    for candidate in recent_opps:
        if _normalize_text(candidate.issuing_authority) == _normalize_text(item.issuing_authority):
            sim = _similarity(candidate.title, item.title)
            if sim >= 0.88:
                return candidate, sim
    return None, 0.0


async def _notify_affected_students_on_change(
    db: AsyncSession,
    opp: Opportunity,
    summary: str,
) -> None:
    saved_users = list(
        (await db.execute(select(SavedOpportunity.user_id).where(SavedOpportunity.opportunity_id == opp.id)))
        .scalars()
        .all()
    )
    app_users = list(
        (await db.execute(select(StudentApplication.user_id).where(StudentApplication.opportunity_id == opp.id)))
        .scalars()
        .all()
    )
    for uid in set(saved_users + app_users):
        user = (await db.execute(select(User).where(User.id == uid))).scalar_one_or_none()
        if user is None:
            continue
        pref = (
            await db.execute(select(NotificationPreference).where(NotificationPreference.user_id == uid))
        ).scalar_one_or_none()
        await dispatch_smart_notification(
            db,
            user=user,
            pref=pref,
            notification_type="opportunity_updated",
            dedup_key=f"opp-change:{opp.id}:{int(datetime.now(UTC).timestamp()) // 3600}:{uid}",
            title=f"Opportunity Updated: {opp.title}",
            message=summary,
            opportunity_id=opp.id,
            apply_url=opp.official_apply_url or opp.original_url,
            organization=opp.issuing_authority,
            deadline_str=opp.submission_deadline.strftime("%Y-%m-%d") if opp.submission_deadline else "Check portal",
        )


async def sync_opportunity_source(
    db: AsyncSession,
    source: OpportunitySource,
    *,
    actor_user_id=None,
) -> IngestionRun:
    now = datetime.now(UTC)
    if source.circuit_open_until and source.circuit_open_until > now:
        run = IngestionRun(
            source_id=source.id,
            status="skipped",
            error_message="Circuit breaker open after repeated failures; waiting cooldown.",
            started_at=now,
            finished_at=now,
        )
        db.add(run)
        await db.commit()
        await db.refresh(run)
        return run

    run = IngestionRun(source_id=source.id, status="running", started_at=now)
    db.add(run)
    await db.flush()

    target_url = source.feed_url or source.base_url
    try:
        allowed = await check_robots_allowed(target_url)
        if not allowed:
            raise PermissionError(f"Blocked by robots.txt on {target_url}")

        adapter = get_adapter_for_source(source)
        async with httpx.AsyncClient(timeout=18.0, follow_redirects=True) as client:
            raw_items, meta = await adapter.fetch_opportunities(client)

        if meta.get("not_modified"):
            source.last_synced_at = now
            source.last_sync_status = "not_modified"
            source.consecutive_failures = 0
            run.status = "completed"
            run.finished_at = now
            await db.commit()
            await db.refresh(run)
            return run

        if meta.get("etag"):
            source.etag = str(meta["etag"])[:255]

        normalized_items: list[NormalizedOpportunity] = []
        if isinstance(adapter, GenericFeedAdapter) and raw_items and "_raw_text" in raw_items[0]:
            normalized_items = [
                n for n in adapter.parse_all(raw_items[0]["_raw_text"]) if adapter.validate_record(n)
            ]
        else:
            for raw in raw_items:
                try:
                    norm = adapter.normalize_record(raw)
                    if norm and adapter.validate_record(norm):
                        normalized_items.append(norm)
                except Exception as exc:  # noqa: BLE001
                    db.add(
                        IngestionError(
                            source_id=source.id,
                            run_id=run.id,
                            stage="normalize",
                            error_message=str(exc)[:500],
                            payload_snippet={"title": str(raw.get("title", ""))[:120]},
                        )
                    )

        run.fetched_count = len(normalized_items)
        created = 0
        updated = 0
        new_opps: list[Opportunity] = []

        for item in normalized_items:
            payload_hash = hashlib.sha256(json.dumps(item.raw_payload, sort_keys=True, default=str).encode()).hexdigest()
            existing_raw = (
                await db.execute(
                    select(OpportunityRawRecord).where(
                        OpportunityRawRecord.source_id == source.id,
                        OpportunityRawRecord.external_id == item.external_id,
                    )
                )
            ).scalar_one_or_none()
            if existing_raw is None:
                db.add(
                    OpportunityRawRecord(
                        source_id=source.id,
                        external_id=item.external_id,
                        payload_hash=payload_hash,
                        raw_payload=item.raw_payload,
                        fetched_at=now,
                    )
                )
            else:
                existing_raw.payload_hash = payload_hash
                existing_raw.raw_payload = item.raw_payload
                existing_raw.fetched_at = now

            existing, sim_score = await _find_duplicate_opportunity(db, source=source, item=item)
            is_expired = bool(item.submission_deadline and item.submission_deadline < now)
            ver_status = (
                OpportunityVerificationStatus.EXPIRED.value
                if is_expired
                else (
                    OpportunityVerificationStatus.NEEDS_REVIEW.value
                    if item.needs_review
                    else (
                        OpportunityVerificationStatus.VERIFIED.value
                        if source.is_official
                        else OpportunityVerificationStatus.SOURCE_CHECKED.value
                    )
                )
            )

            if existing is None:
                opp = Opportunity(
                    student_source_id=source.id,
                    external_reference=item.external_id,
                    title=item.title,
                    category=item.category,
                    issuing_authority=item.issuing_authority,
                    location=item.location,
                    state=item.state,
                    work_mode=item.work_mode,
                    original_url=item.original_url,
                    official_apply_url=item.official_apply_url,
                    published_at=item.published_at or now,
                    submission_deadline=item.submission_deadline,
                    stipend_min_inr=item.stipend_min_inr,
                    stipend_max_inr=item.stipend_max_inr,
                    prize_amount_inr=item.prize_amount_inr,
                    verification_status=ver_status,
                    freshness_score=100,
                    is_verified_source=source.is_official and not item.needs_review,
                    tender_status=OpportunityStatus.CLOSED.value if is_expired else OpportunityStatus.LIVE.value,
                    summary=item.summary,
                    last_checked_at=now,
                    metadata_json={"source_id": str(source.id), "source_name": source.name},
                )
                db.add(opp)
                await db.flush()
                for sk in item.skills:
                    db.add(OpportunitySkill(opportunity_id=opp.id, skill_name=sk, is_mandatory=True))
                db.add(
                    OpportunitySourceReference(
                        opportunity_id=opp.id,
                        source_id=source.id,
                        external_id=item.external_id,
                        source_url=item.official_apply_url,
                        last_seen_at=now,
                    )
                )
                created += 1
                if not is_expired and ver_status == OpportunityVerificationStatus.VERIFIED.value:
                    new_opps.append(opp)
            else:
                # Retain source reference for deduplicated cross-source matches
                ref = (
                    await db.execute(
                        select(OpportunitySourceReference).where(
                            OpportunitySourceReference.opportunity_id == existing.id,
                            OpportunitySourceReference.source_id == source.id,
                        )
                    )
                ).scalar_one_or_none()
                if ref is None:
                    db.add(
                        OpportunitySourceReference(
                            opportunity_id=existing.id,
                            source_id=source.id,
                            external_id=item.external_id,
                            source_url=item.official_apply_url,
                            last_seen_at=now,
                        )
                    )
                    if sim_score < 0.99:
                        db.add(
                            OpportunityDuplicate(
                                canonical_opportunity_id=existing.id,
                                source_id=source.id,
                                duplicate_external_id=item.external_id,
                                duplicate_title=item.title,
                                duplicate_url=item.official_apply_url,
                                similarity_score=sim_score,
                                status="merged",
                            )
                        )
                else:
                    ref.last_seen_at = now

                changed_fields: list[str] = []
                prev_vals: dict = {}
                new_vals: dict = {}
                if item.submission_deadline and existing.submission_deadline != item.submission_deadline:
                    changed_fields.append("submission_deadline")
                    prev_vals["submission_deadline"] = existing.submission_deadline.isoformat() if existing.submission_deadline else None
                    new_vals["submission_deadline"] = item.submission_deadline.isoformat()
                    existing.submission_deadline = item.submission_deadline
                    await record_audit_log(
                        db,
                        action="ingestion.deadline_updated",
                        actor_user_id=actor_user_id,
                        target_type="opportunity",
                        target_id=str(existing.id),
                        details={"previous": prev_vals["submission_deadline"], "new": new_vals["submission_deadline"]},
                    )
                if changed_fields:
                    summary = f"Updated {', '.join(changed_fields)} from {source.name}."
                    db.add(
                        OpportunityChange(
                            opportunity_id=existing.id,
                            changed_fields=changed_fields,
                            previous_values=prev_vals,
                            new_values=new_vals,
                            change_summary=summary,
                        )
                    )
                    await _notify_affected_students_on_change(db, existing, summary)

                existing.last_checked_at = now
                existing.freshness_score = 100
                if is_expired:
                    existing.verification_status = OpportunityVerificationStatus.EXPIRED.value
                    existing.tender_status = OpportunityStatus.CLOSED.value
                updated += 1

        expired_count = await expire_past_opportunities(db)
        source.robots_checked = True
        source.last_synced_at = now
        source.last_sync_status = "completed"
        source.last_error = None
        source.consecutive_failures = 0
        source.circuit_open_until = None

        run.created_count = created
        run.updated_count = updated
        run.expired_count = expired_count
        run.status = "completed"
        run.finished_at = now
        db.add(
            SourceSyncLog(
                source_id=source.id,
                run_id=run.id,
                level="info",
                message=f"Synced {run.fetched_count} items (created {created}, updated {updated}, expired {expired_count}).",
                payload={"fetched": run.fetched_count, "created": created, "updated": updated},
            )
        )

        # Notify eligible students about newly discovered opportunities (capped for safety)
        if new_opps:
            recent_users = list((await db.execute(select(User).where(User.is_active.is_(True)).limit(50))).scalars().all())
            for opp in new_opps[:3]:
                for u in recent_users:
                    db.add(
                        Notification(
                            user_id=u.id,
                            opportunity_id=opp.id,
                            notification_type="new_opportunity",
                            channel="in_app",
                            title=f"New Opportunity: {opp.title}",
                            message=f"{opp.issuing_authority} ({opp.category}) — Check eligibility and apply.",
                            scheduled_for=now,
                        )
                    )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Source sync failed for %s: %s", source.name, exc)
        source.last_synced_at = now
        source.last_sync_status = "failed"
        source.last_error = str(exc)[:500]
        source.consecutive_failures += 1
        if source.consecutive_failures >= 3:
            source.circuit_open_until = now + timedelta(minutes=60)
        run.status = "failed"
        run.error_message = str(exc)[:500]
        run.finished_at = now
        db.add(
            IngestionError(
                source_id=source.id,
                run_id=run.id,
                stage="fetch",
                error_message=str(exc)[:500],
                payload_snippet={"url": target_url},
            )
        )
        db.add(
            SourceSyncLog(
                source_id=source.id,
                run_id=run.id,
                level="error",
                message=str(exc)[:500],
                payload={},
            )
        )

    await db.commit()
    await db.refresh(run)
    return run
