import hashlib
import json
import re
import xml.etree.ElementTree as ET
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin

import httpx

from app.models.radar import WorkMode
from app.models.student_platform import OpportunitySource
from app.services.resume_intelligence import SKILL_LEXICON


@dataclass
class NormalizedOpportunity:
    external_id: str
    title: str
    issuing_authority: str
    category: str
    official_apply_url: str
    original_url: str
    work_mode: str = WorkMode.REMOTE.value
    location: str | None = None
    state: str | None = None
    summary: str | None = None
    submission_deadline: datetime | None = None
    published_at: datetime | None = None
    stipend_min_inr: int | None = None
    stipend_max_inr: int | None = None
    prize_amount_inr: int | None = None
    skills: list[str] = field(default_factory=list)
    raw_payload: dict = field(default_factory=dict)
    needs_review: bool = False


def parse_datetime_utc(raw: str | None) -> datetime | None:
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


def infer_category(title: str, default_cat: str = "internships") -> str:
    lower = title.lower()
    if "intern" in lower:
        return "internships"
    if "hackathon" in lower or "datathon" in lower:
        return "hackathons"
    if "scholarship" in lower:
        return "scholarships"
    if "fellowship" in lower:
        return "fellowships"
    if "workshop" in lower:
        return "workshops"
    if "research" in lower:
        return "research-internships"
    return default_cat


def extract_skills(text: str, extra_tags: list[str] | None = None) -> list[str]:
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


class BaseOpportunityAdapter(ABC):
    """Consistent interface for all independent opportunity source connectors."""

    def __init__(self, source: OpportunitySource):
        self.source = source
        self.source_id = str(source.id)
        self.source_name = source.name
        self.source_type = source.source_type

    @abstractmethod
    async def fetch_opportunities(self, client: httpx.AsyncClient) -> tuple[list[dict], dict]:
        """Return (raw_records, response_meta_headers)."""

    @abstractmethod
    def normalize_record(self, raw: dict) -> NormalizedOpportunity | None:
        """Normalize a raw source record into NormalizedOpportunity."""

    def validate_record(self, item: NormalizedOpportunity) -> bool:
        if not item.title or len(item.title.strip()) < 3:
            return False
        if not item.official_apply_url.startswith(("http://", "https://")):
            item.needs_review = True
        if not item.issuing_authority:
            item.issuing_authority = self.source_name
            item.needs_review = True
        return True

    def get_source_timestamp(self, item: NormalizedOpportunity) -> datetime:
        return item.published_at or datetime.now(UTC)

    def get_official_url(self, item: NormalizedOpportunity) -> str:
        return item.official_apply_url or item.original_url

    async def health_check(self, client: httpx.AsyncClient) -> bool:
        url = self.source.feed_url or self.source.base_url
        try:
            r = await client.head(url, timeout=8.0, follow_redirects=True)
            return r.status_code < 400
        except httpx.HTTPError:
            return False

    def sync_status(self) -> dict:
        return {
            "source_id": self.source_id,
            "source_name": self.source_name,
            "source_type": self.source_type,
            "last_synced_at": self.source.last_synced_at.isoformat() if self.source.last_synced_at else None,
            "last_sync_status": self.source.last_sync_status,
            "consecutive_failures": self.source.consecutive_failures,
        }


class RemotiveAdapter(BaseOpportunityAdapter):
    async def fetch_opportunities(self, client: httpx.AsyncClient) -> tuple[list[dict], dict]:
        headers = {"User-Agent": "DeadlineZeroBot/1.0"}
        if self.source.etag:
            headers["If-None-Match"] = self.source.etag
        resp = await client.get(self.source.feed_url or self.source.base_url, headers=headers)
        if resp.status_code == 304:
            return [], {"not_modified": True}
        resp.raise_for_status()
        data = resp.json()
        return list(data.get("jobs") or [])[:30], {"etag": resp.headers.get("etag")}

    def normalize_record(self, raw: dict) -> NormalizedOpportunity | None:
        title = str(raw.get("title") or "").strip()
        url = str(raw.get("url") or "").strip()
        if not title or not url:
            return None
        desc = re.sub(r"<[^>]+>", " ", str(raw.get("description") or "")).strip()
        tags = [str(t) for t in (raw.get("tags") or [])]
        return NormalizedOpportunity(
            external_id=hashlib.sha256(f"remotive:{raw.get('id', url)}".encode()).hexdigest()[:32],
            title=title[:320],
            issuing_authority=str(raw.get("company_name") or self.source_name)[:240],
            category=infer_category(title, "full-time-jobs"),
            official_apply_url=url,
            original_url=url,
            work_mode=WorkMode.REMOTE.value,
            location=str(raw.get("candidate_required_location") or "Remote")[:160],
            summary=desc[:2000],
            published_at=parse_datetime_utc(raw.get("publication_date")),
            skills=extract_skills(f"{title} {desc}", tags),
            raw_payload=raw,
        )


class ArbeitnowAdapter(BaseOpportunityAdapter):
    async def fetch_opportunities(self, client: httpx.AsyncClient) -> tuple[list[dict], dict]:
        headers = {"User-Agent": "DeadlineZeroBot/1.0"}
        if self.source.etag:
            headers["If-None-Match"] = self.source.etag
        resp = await client.get(self.source.feed_url or self.source.base_url, headers=headers)
        if resp.status_code == 304:
            return [], {"not_modified": True}
        resp.raise_for_status()
        data = resp.json()
        return list(data.get("data") or [])[:30], {"etag": resp.headers.get("etag")}

    def normalize_record(self, raw: dict) -> NormalizedOpportunity | None:
        title = str(raw.get("title") or "").strip()
        url = str(raw.get("url") or "").strip()
        if not title or not url:
            return None
        desc = re.sub(r"<[^>]+>", " ", str(raw.get("description") or "")).strip()
        tags = [str(t) for t in (raw.get("tags") or [])]
        is_remote = bool(raw.get("remote"))
        return NormalizedOpportunity(
            external_id=hashlib.sha256(f"arbeitnow:{raw.get('slug', url)}".encode()).hexdigest()[:32],
            title=title[:320],
            issuing_authority=str(raw.get("company_name") or self.source_name)[:240],
            category=infer_category(title, "full-time-jobs"),
            official_apply_url=url,
            original_url=url,
            work_mode=WorkMode.REMOTE.value if is_remote else WorkMode.ONSITE.value,
            location=str(raw.get("location") or ("Remote" if is_remote else "Global"))[:160],
            summary=desc[:2000],
            skills=extract_skills(f"{title} {desc}", tags),
            raw_payload=raw,
        )


class DevpostAdapter(BaseOpportunityAdapter):
    async def fetch_opportunities(self, client: httpx.AsyncClient) -> tuple[list[dict], dict]:
        resp = await client.get(
            self.source.feed_url or "https://devpost.com/api/hackathons?status[]=open",
            headers={"User-Agent": "DeadlineZeroBot/1.0"},
        )
        resp.raise_for_status()
        data = resp.json()
        return list(data.get("hackathons") or [])[:25], {}

    def normalize_record(self, raw: dict) -> NormalizedOpportunity | None:
        title = str(raw.get("title") or "").strip()
        url = str(raw.get("url") or "").strip()
        if not title or not url:
            return None
        themes = [str(t.get("name") if isinstance(t, dict) else t) for t in (raw.get("themes") or [])]
        loc = str(raw.get("displayed_location") or "Online")
        prize_raw = re.sub(r"[^\d]", "", str(raw.get("prize_amount") or ""))
        prize_val = int(prize_raw) if prize_raw.isdigit() else None
        return NormalizedOpportunity(
            external_id=hashlib.sha256(f"devpost:{raw.get('id', url)}".encode()).hexdigest()[:32],
            title=title[:320],
            issuing_authority=str(raw.get("organization_name") or "Devpost Hackathon")[:240],
            category="hackathons",
            official_apply_url=url,
            original_url=url,
            work_mode=WorkMode.REMOTE.value if "online" in loc.lower() else WorkMode.HYBRID.value,
            location=loc[:160],
            prize_amount_inr=prize_val,
            summary=f"Submission period: {raw.get('submission_period_dates') or 'Open'}. Themes: {', '.join(themes) or 'Open Innovation'}.",
            skills=extract_skills(f"{title} {' '.join(themes)}", themes),
            raw_payload=raw,
        )


class HackerNewsJobsAdapter(BaseOpportunityAdapter):
    async def fetch_opportunities(self, client: httpx.AsyncClient) -> tuple[list[dict], dict]:
        resp = await client.get(self.source.feed_url or "https://hacker-news.firebaseio.com/v0/jobstories.json")
        resp.raise_for_status()
        ids = list(resp.json() or [])[:15]
        items: list[dict] = []
        for item_id in ids:
            item_resp = await client.get(f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json")
            if item_resp.status_code == 200 and isinstance(item_resp.json(), dict):
                items.append(item_resp.json())
        return items, {}

    def normalize_record(self, raw: dict) -> NormalizedOpportunity | None:
        title = str(raw.get("title") or "").strip()
        item_id = raw.get("id")
        url = str(raw.get("url") or f"https://news.ycombinator.com/item?id={item_id}").strip()
        if not title:
            return None
        desc = re.sub(r"<[^>]+>", " ", str(raw.get("text") or "")).strip()
        return NormalizedOpportunity(
            external_id=hashlib.sha256(f"hn:{item_id}".encode()).hexdigest()[:32],
            title=title[:320],
            issuing_authority="YC / Hacker News Startup",
            category=infer_category(title, "full-time-jobs"),
            official_apply_url=url,
            original_url=f"https://news.ycombinator.com/item?id={item_id}",
            work_mode=WorkMode.HYBRID.value,
            summary=desc[:2000] or title,
            skills=extract_skills(f"{title} {desc}"),
            raw_payload=raw,
        )


class JobicyAdapter(BaseOpportunityAdapter):
    async def fetch_opportunities(self, client: httpx.AsyncClient) -> tuple[list[dict], dict]:
        resp = await client.get(
            self.source.feed_url or "https://jobicy.com/api/v2/remote-jobs?count=20",
            headers={"User-Agent": "DeadlineZeroBot/1.0"},
        )
        resp.raise_for_status()
        data = resp.json()
        return list(data.get("jobs") or [])[:25], {}

    def normalize_record(self, raw: dict) -> NormalizedOpportunity | None:
        title = str(raw.get("jobTitle") or "").strip()
        url = str(raw.get("url") or "").strip()
        if not title or not url:
            return None
        desc = re.sub(r"<[^>]+>", " ", str(raw.get("jobDescription") or raw.get("jobExcerpt") or "")).strip()
        return NormalizedOpportunity(
            external_id=hashlib.sha256(f"jobicy:{raw.get('id', url)}".encode()).hexdigest()[:32],
            title=title[:320],
            issuing_authority=str(raw.get("companyName") or self.source_name)[:240],
            category=infer_category(f"{title} {raw.get('jobLevel', '')}", "internships" if "intern" in str(raw.get("jobType", "")).lower() else "full-time-jobs"),
            official_apply_url=url,
            original_url=url,
            work_mode=WorkMode.REMOTE.value,
            location=str(raw.get("jobGeo") or "Remote")[:160],
            summary=desc[:2000],
            published_at=parse_datetime_utc(raw.get("pubDate")),
            submission_deadline=parse_datetime_utc(raw.get("expiryDate")),
            skills=extract_skills(f"{title} {desc}"),
            raw_payload=raw,
        )


class GenericFeedAdapter(BaseOpportunityAdapter):
    """Handles RSS/Atom, generic JSON feeds, and HTML JSON-LD Schema.org."""

    async def fetch_opportunities(self, client: httpx.AsyncClient) -> tuple[list[dict], dict]:
        resp = await client.get(
            self.source.feed_url or self.source.base_url,
            headers={"User-Agent": "DeadlineZeroBot/1.0"},
        )
        resp.raise_for_status()
        return [{"_raw_text": resp.text}], {}

    def normalize_record(self, raw: dict) -> NormalizedOpportunity | None:
        return None

    def parse_all(self, raw_text: str) -> list[NormalizedOpportunity]:
        src_type = self.source_type.lower()
        out: list[NormalizedOpportunity] = []
        if src_type in {"rss", "atom", "xml"}:
            root = ET.fromstring(raw_text)
            for item in root.findall(".//item"):
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                desc = (item.findtext("description") or "").strip()
                guid = (item.findtext("guid") or link or title).strip()
                if title and link:
                    full_url = urljoin(self.source.base_url, link)
                    out.append(
                        NormalizedOpportunity(
                            external_id=hashlib.sha256(guid.encode()).hexdigest()[:32],
                            title=title[:320],
                            issuing_authority=self.source_name,
                            category=infer_category(title, "internships"),
                            official_apply_url=full_url,
                            original_url=full_url,
                            summary=re.sub(r"<[^>]+>", " ", desc).strip()[:2000],
                            submission_deadline=parse_datetime_utc(item.findtext("deadline") or item.findtext("pubDate")),
                            skills=extract_skills(f"{title} {desc}"),
                            raw_payload={"title": title, "link": link, "guid": guid},
                        )
                    )
        elif src_type in {"json", "json_feed", "api"}:
            data = json.loads(raw_text)
            rows = data if isinstance(data, list) else data.get("items") or data.get("opportunities") or data.get("results") or []
            for row in rows:
                if not isinstance(row, dict):
                    continue
                title = str(row.get("title") or row.get("name") or "").strip()
                url = str(row.get("official_apply_url") or row.get("url") or row.get("link") or "").strip()
                if not title or not url:
                    continue
                ref = str(row.get("external_reference") or row.get("id") or url).strip()
                full_url = urljoin(self.source.base_url, url)
                out.append(
                    NormalizedOpportunity(
                        external_id=hashlib.sha256(ref.encode()).hexdigest()[:32],
                        title=title[:320],
                        issuing_authority=str(row.get("organization") or row.get("issuing_authority") or self.source_name)[:240],
                        category=str(row.get("category") or infer_category(title, "internships")).strip().lower(),
                        official_apply_url=full_url,
                        original_url=urljoin(self.source.base_url, str(row.get("original_url") or url)),
                        location=row.get("location"),
                        state=row.get("state"),
                        work_mode=WorkMode.REMOTE.value if "remote" in str(row.get("work_mode", "")).lower() else WorkMode.HYBRID.value,
                        summary=str(row.get("summary") or row.get("description") or "").strip()[:2000],
                        submission_deadline=parse_datetime_utc(row.get("deadline") or row.get("submission_deadline")),
                        skills=[str(s).strip() for s in (row.get("skills") or []) if str(s).strip()],
                        raw_payload=row,
                    )
                )
        return out


ADAPTER_REGISTRY: dict[str, type[BaseOpportunityAdapter]] = {
    "remotive_api": RemotiveAdapter,
    "arbeitnow_api": ArbeitnowAdapter,
    "devpost_api": DevpostAdapter,
    "hackernews_api": HackerNewsJobsAdapter,
    "jobicy_api": JobicyAdapter,
}


def get_adapter_for_source(source: OpportunitySource) -> BaseOpportunityAdapter:
    cls = ADAPTER_REGISTRY.get(source.source_type.lower(), GenericFeedAdapter)
    return cls(source)
