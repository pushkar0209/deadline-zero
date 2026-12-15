import hashlib
import json
import logging
import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.integrations import SourceSyncLog
from app.models.radar import (
    Opportunity,
    OpportunityStatus,
    OpportunityVerificationStatus,
    WorkMode,
)
from app.models.student_platform import IngestionRun, OpportunitySkill, OpportunitySource
from app.services.audit import record_audit_log
from app.services.resume_intelligence import SKILL_LEXICON

logger = logging.getLogger("deadline_zero.ingestion")


def _parse_datetime(raw: str | None) -> datetime | None:
    if not raw:
        return None
    val = str(raw).strip()
    if not val:
        return None
    try:
        dt = datetime.fromisoformat(val)
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(val)
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except (TypeError, ValueError):
        return None


def _normalize_work_mode(raw: str | None) -> str:
    val = (raw or "").strip().lower()
    if "remote" in val:
        return WorkMode.REMOTE.value
    if "hybrid" in val:
        return WorkMode.HYBRID.value
    if "on" in val or "site" in val or "office" in val:
        return WorkMode.ONSITE.value
    return WorkMode.REMOTE.value


def _infer_category(title: str, default_cat: str = "internships") -> str:
    lower = title.lower()
    if "intern" in lower:
        return "internships"
    if "hackathon" in lower:
        return "hackathons"
    if "scholarship" in lower:
        return "scholarships"
    if "fellowship" in lower:
        return "fellowships"
    if "workshop" in lower:
        return "workshops"
    return default_cat


def _extract_skills_from_text(text: str, extra_tags: list[str] | None = None) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for tag in extra_tags or []:
        clean = str(tag).strip()
        if clean and len(clean) <= 40 and clean.lower() not in seen:
            seen.add(clean.lower())
            found.append(clean)
    lower = text.lower()
    for sk in SKILL_LEXICON:
        if sk.lower() not in seen and re.search(rf"(?<!\w){re.escape(sk.lower())}(?!\w)", lower):
            seen.add(sk.lower())
            found.append(sk)
    return found[:12]


def parse_remotive_api(payload_text: str, source: OpportunitySource) -> list[dict]:
    data = json.loads(payload_text)
    jobs = data.get("jobs") or []
    items: list[dict] = []
    for row in jobs[:30]:
        if not isinstance(row, dict):
            continue
        title = str(row.get("title") or "").strip()
        url = str(row.get("url") or "").strip()
        if not title or not url:
            continue
        desc = re.sub(r"<[^>]+>", " ", str(row.get("description") or "")).strip()
        tags = [str(t) for t in (row.get("tags") or [])]
        items.append(
            {
                "external_reference": hashlib.sha256(f"remotive:{row.get('id', url)}".encode()).hexdigest()[:32],
                "title": title[:320],
                "summary": desc[:2000],
                "official_apply_url": url,
                "original_url": url,
                "issuing_authority": str(row.get("company_name") or source.name)[:240],
                "category": _infer_category(title, "full-time-jobs"),
                "location": str(row.get("candidate_required_location") or "Remote")[:160],
                "work_mode": WorkMode.REMOTE.value,
                "submission_deadline": None,
                "skills": _extract_skills_from_text(f"{title} {desc}", tags),
            }
        )
    return items


def parse_arbeitnow_api(payload_text: str, source: OpportunitySource) -> list[dict]:
    data = json.loads(payload_text)
    jobs = data.get("data") or []
    items: list[dict] = []
    for row in jobs[:30]:
        if not isinstance(row, dict):
            continue
        title = str(row.get("title") or "").strip()
        url = str(row.get("url") or "").strip()
        if not title or not url:
            continue
        desc = re.sub(r"<[^>]+>", " ", str(row.get("description") or "")).strip()
        tags = [str(t) for t in (row.get("tags") or [])]
        is_remote = bool(row.get("remote"))
        items.append(
            {
                "external_reference": hashlib.sha256(f"arbeitnow:{row.get('slug', url)}".encode()).hexdigest()[:32],
                "title": title[:320],
                "summary": desc[:2000],
                "official_apply_url": url,
                "original_url": url,
                "issuing_authority": str(row.get("company_name") or source.name)[:240],
                "category": _infer_category(title, "full-time-jobs"),
                "location": str(row.get("location") or ("Remote" if is_remote else "Global"))[:160],
                "work_mode": WorkMode.REMOTE.value if is_remote else WorkMode.ONSITE.value,
                "submission_deadline": None,
                "skills": _extract_skills_from_text(f"{title} {desc}", tags),
            }
        )
    return items


async def seed_default_official_sources(db: AsyncSession) -> list[OpportunitySource]:
    defaults = [
        {
            "name": "Remotive Public Remote Jobs & Internships",
            "source_type": "remotive_api",
            "base_url": "https://remotive.com",
            "feed_url": "https://remotive.com/api/remote-jobs?limit=25",
            "is_official": True,
            "sync_interval_minutes": 180,
        },
        {
            "name": "Arbeitnow Public Tech & Graduate Roles",
            "source_type": "arbeitnow_api",
            "base_url": "https://www.arbeitnow.com",
            "feed_url": "https://www.arbeitnow.com/api/job-board-api",
            "is_official": True,
            "sync_interval_minutes": 180,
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


def parse_rss_or_atom(xml_text: str, source: OpportunitySource) -> list[dict]:
    root = ET.fromstring(xml_text)
    items: list[dict] = []

    # RSS 2.0 <item>
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = (item.findtext("description") or "").strip()
        guid = (item.findtext("guid") or link or title).strip()
        deadline = _parse_datetime(item.findtext("deadline") or item.findtext("pubDate"))
        if title and link:
            items.append(
                {
                    "external_reference": hashlib.sha256(guid.encode()).hexdigest()[:32],
                    "title": title[:320],
                    "summary": re.sub(r"<[^>]+>", " ", desc).strip()[:2000],
                    "official_apply_url": urljoin(source.base_url, link),
                    "original_url": urljoin(source.base_url, link),
                    "issuing_authority": source.name,
                    "category": "internships",
                    "work_mode": WorkMode.REMOTE.value,
                    "submission_deadline": deadline,
                    "skills": [],
                }
            )

    # Atom <entry>
    if not items:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        for entry in root.findall(".//atom:entry", ns) or root.findall(".//entry"):
            title = (
                entry.findtext("atom:title", default="", namespaces=ns)
                or entry.findtext("title")
                or ""
            ).strip()
            link_el = entry.find("atom:link", ns) or entry.find("link")
            link = (link_el.attrib.get("href") if link_el is not None else "") or ""
            summary = (
                entry.findtext("atom:summary", default="", namespaces=ns)
                or entry.findtext("summary")
                or ""
            ).strip()
            entry_id = (
                entry.findtext("atom:id", default="", namespaces=ns)
                or entry.findtext("id")
                or link
                or title
            ).strip()
            if title and link:
                items.append(
                    {
                        "external_reference": hashlib.sha256(entry_id.encode()).hexdigest()[:32],
                        "title": title[:320],
                        "summary": re.sub(r"<[^>]+>", " ", summary).strip()[:2000],
                        "official_apply_url": urljoin(source.base_url, link),
                        "original_url": urljoin(source.base_url, link),
                        "issuing_authority": source.name,
                        "category": "internships",
                        "work_mode": WorkMode.REMOTE.value,
                        "submission_deadline": None,
                        "skills": [],
                    }
                )
    return items


def parse_json_feed(payload_text: str, source: OpportunitySource) -> list[dict]:
    data = json.loads(payload_text)
    raw_items = (
        data
        if isinstance(data, list)
        else data.get("items") or data.get("opportunities") or data.get("results") or []
    )
    items: list[dict] = []
    for row in raw_items:
        if not isinstance(row, dict):
            continue
        title = str(row.get("title") or row.get("name") or "").strip()
        url = str(row.get("official_apply_url") or row.get("url") or row.get("link") or "").strip()
        if not title or not url:
            continue
        ref = str(row.get("external_reference") or row.get("id") or url).strip()
        items.append(
            {
                "external_reference": hashlib.sha256(ref.encode()).hexdigest()[:32],
                "title": title[:320],
                "summary": str(row.get("summary") or row.get("description") or "").strip()[:2000],
                "official_apply_url": urljoin(source.base_url, url),
                "original_url": urljoin(source.base_url, str(row.get("original_url") or url)),
                "issuing_authority": str(row.get("organization") or row.get("issuing_authority") or source.name)[:240],
                "category": str(row.get("category") or "internships").strip().lower(),
                "location": row.get("location"),
                "state": row.get("state"),
                "work_mode": _normalize_work_mode(row.get("work_mode")),
                "submission_deadline": _parse_datetime(
                    row.get("deadline") or row.get("submission_deadline")
                ),
                "stipend_min_inr": row.get("stipend_min_inr"),
                "stipend_max_inr": row.get("stipend_max_inr"),
                "prize_amount_inr": row.get("prize_amount_inr"),
                "skills": [str(s).strip() for s in (row.get("skills") or []) if str(s).strip()],
            }
        )
    return items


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
        nodes = block if isinstance(block, list) else [block]
        for node in nodes:
            if not isinstance(node, dict):
                continue
            node_type = str(node.get("@type") or "").lower()
            if node_type not in {"jobposting", "event", "educationaloccupationalprogram"}:
                continue
            title = str(node.get("title") or node.get("name") or "").strip()
            url = str(node.get("url") or source.feed_url or source.base_url).strip()
            if not title:
                continue
            hiring_org = node.get("hiringOrganization") or node.get("organizer") or {}
            org_name = (
                hiring_org.get("name") if isinstance(hiring_org, dict) else source.name
            ) or source.name
            items.append(
                {
                    "external_reference": hashlib.sha256(f"{url}:{title}".encode()).hexdigest()[:32],
                    "title": title[:320],
                    "summary": re.sub(r"<[^>]+>", " ", str(node.get("description") or "")).strip()[:2000],
                    "official_apply_url": urljoin(source.base_url, url),
                    "original_url": urljoin(source.base_url, url),
                    "issuing_authority": str(org_name)[:240],
                    "category": "hackathons" if node_type == "event" else "internships",
                    "work_mode": _normalize_work_mode(str(node.get("jobLocationType") or "")),
                    "submission_deadline": _parse_datetime(
                        node.get("validThrough") or node.get("endDate")
                    ),
                    "skills": [],
                }
            )
    return items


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
        opp.verification_status = OpportunityVerificationStatus.EXPIRED.value
        opp.tender_status = OpportunityStatus.CLOSED.value
    return len(rows)


async def sync_opportunity_source(
    db: AsyncSession,
    source: OpportunitySource,
    *,
    actor_user_id=None,
) -> IngestionRun:
    run = IngestionRun(source_id=source.id, status="running", started_at=datetime.now(UTC))
    db.add(run)
    await db.flush()

    target_url = source.feed_url or source.base_url
    try:
        allowed = await check_robots_allowed(target_url)
        if not allowed:
            raise PermissionError(f"Blocked by robots.txt on {target_url}")

        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get(
                target_url,
                headers={"User-Agent": "DeadlineZeroBot/1.0 (+https://deadline-zero-lime.vercel.app)"},
            )
            resp.raise_for_status()
            body = resp.text

        src_type = source.source_type.lower()
        if src_type == "remotive_api":
            parsed = parse_remotive_api(body, source)
        elif src_type == "arbeitnow_api":
            parsed = parse_arbeitnow_api(body, source)
        elif src_type in {"rss", "atom", "xml"}:
            parsed = parse_rss_or_atom(body, source)
        elif src_type in {"json", "json_feed", "api"}:
            parsed = parse_json_feed(body, source)
        else:
            parsed = parse_html_jsonld(body, source)

        run.fetched_count = len(parsed)
        now = datetime.now(UTC)
        created = 0
        updated = 0

        for item in parsed:
            existing = (
                await db.execute(
                    select(Opportunity).where(
                        Opportunity.external_reference == item["external_reference"]
                    )
                )
            ).scalar_one_or_none()

            is_expired = bool(
                item["submission_deadline"] and item["submission_deadline"] < now
            )
            ver_status = (
                OpportunityVerificationStatus.EXPIRED.value
                if is_expired
                else (
                    OpportunityVerificationStatus.VERIFIED.value
                    if source.is_official
                    else OpportunityVerificationStatus.SOURCE_CHECKED.value
                )
            )
            if existing is None:
                opp = Opportunity(
                    source_id=None,
                    external_reference=item["external_reference"],
                    title=item["title"],
                    category=item["category"],
                    issuing_authority=item["issuing_authority"],
                    location=item.get("location"),
                    state=item.get("state"),
                    work_mode=item["work_mode"],
                    original_url=item["original_url"],
                    official_apply_url=item["official_apply_url"],
                    submission_deadline=item["submission_deadline"],
                    stipend_min_inr=item.get("stipend_min_inr"),
                    stipend_max_inr=item.get("stipend_max_inr"),
                    prize_amount_inr=item.get("prize_amount_inr"),
                    verification_status=ver_status,
                    is_verified_source=source.is_official,
                    tender_status=(
                        OpportunityStatus.CLOSED.value if is_expired else OpportunityStatus.LIVE.value
                    ),
                    summary=item.get("summary"),
                    last_checked_at=now,
                    metadata_json={"source_id": str(source.id), "source_name": source.name},
                )
                db.add(opp)
                await db.flush()
                for sk in item.get("skills") or []:
                    db.add(OpportunitySkill(opportunity_id=opp.id, skill_name=sk, is_mandatory=True))
                created += 1
            else:
                if (
                    item["submission_deadline"]
                    and existing.submission_deadline != item["submission_deadline"]
                ):
                    await record_audit_log(
                        db,
                        action="ingestion.deadline_updated",
                        actor_user_id=actor_user_id,
                        target_type="opportunity",
                        target_id=str(existing.id),
                        details={
                            "source_id": str(source.id),
                            "previous_deadline": (
                                existing.submission_deadline.isoformat()
                                if existing.submission_deadline
                                else None
                            ),
                            "new_deadline": item["submission_deadline"].isoformat(),
                        },
                    )
                    existing.submission_deadline = item["submission_deadline"]
                existing.last_checked_at = now
                existing.summary = item.get("summary") or existing.summary
                if is_expired:
                    existing.verification_status = OpportunityVerificationStatus.EXPIRED.value
                    existing.tender_status = OpportunityStatus.CLOSED.value
                updated += 1

        expired_count = await expire_past_opportunities(db)
        source.robots_checked = True
        source.last_synced_at = now
        source.last_sync_status = "completed"
        source.last_error = None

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
    except Exception as exc:  # noqa: BLE001
        logger.warning("Source sync failed for %s: %s", source.name, exc)
        source.last_synced_at = datetime.now(UTC)
        source.last_sync_status = "failed"
        source.last_error = str(exc)[:500]
        run.status = "failed"
        run.error_message = str(exc)[:500]
        run.finished_at = datetime.now(UTC)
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
