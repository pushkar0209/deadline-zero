"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  AdminAnalyticsData,
  adminBootstrapDefaultSources,
  AdminControlCenterData,
  adminCreateOpportunity,
  adminCreateSource,
  adminExpireOpportunities,
  adminListIngestionRuns,
  adminListSources,
  adminSyncSource,
  adminToggleSource,
  adminUpdateOpportunityStatus,
  adminVerificationQueue,
  adminVerifyOpportunity,
  discoverStudentOpportunities,
  fetchAdminAnalytics,
  fetchAdminControlCenter,
  fetchStudentProfile,
  getStoredToken,
  IngestionRunItem,
  OpportunitySourceItem,
  setStoredToken,
  StudentOpportunityItem,
} from "@/lib/api";

export default function AdminDashboardPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Admin");
  const [userRole, setUserRole] = useState("student");
  const [analytics, setAnalytics] = useState<AdminAnalyticsData | null>(null);
  const [controlCenter, setControlCenter] = useState<AdminControlCenterData | null>(null);
  const [queue, setQueue] = useState<Array<{ id: string; title: string; issuing_authority: string; category: string; verification_status: string }>>([]);
  const [opps, setOpps] = useState<StudentOpportunityItem[]>([]);
  const [sources, setSources] = useState<OpportunitySourceItem[]>([]);
  const [runs, setRuns] = useState<IngestionRunItem[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [org, setOrg] = useState("");
  const [category, setCategory] = useState("internships");
  const [url, setUrl] = useState("");
  const [verification, setVerification] = useState("verified");

  const [srcName, setSrcName] = useState("");
  const [srcType, setSrcType] = useState("rss");
  const [srcBaseUrl, setSrcBaseUrl] = useState("");
  const [srcFeedUrl, setSrcFeedUrl] = useState("");

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    fetchStudentProfile(token)
      .then((p) => {
        setUserName(p.full_name);
        setUserRole(p.role);
      })
      .catch(() => {});

    fetchAdminAnalytics(token)
      .then(setAnalytics)
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Admin access required");
      });

    discoverStudentOpportunities(token, { include_expired: true, limit: 50 })
      .then(setOpps)
      .catch(() => {});
    adminListSources(token).then(setSources).catch(() => {});
    adminListIngestionRuns(token).then(setRuns).catch(() => {});
    fetchAdminControlCenter(token).then(setControlCenter).catch(() => {});
    adminVerificationQueue(token).then(setQueue).catch(() => {});
  }, [router]);

  async function handleAddOpportunity(e: React.FormEvent) {
    e.preventDefault();
    const token = getStoredToken();
    if (!token) return;
    setError(null);
    await adminCreateOpportunity(token, {
      external_reference: `ADM-${Date.now()}`,
      title: title.trim(),
      category,
      issuing_authority: org.trim(),
      original_url: url.trim(),
      official_apply_url: url.trim(),
      verification_status: verification,
      is_open_to_all: true,
    });
    setTitle("");
    setOrg("");
    setUrl("");
    setOpps(await discoverStudentOpportunities(token, { include_expired: true, limit: 50 }));
  }

  return (
    <StudentShell
      title="Platform Admin Console"
      breadcrumb="Admin"
      userName={userName}
      userRole={userRole}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      {error && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
          {error}
        </div>
      )}
      {notice && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">
          {notice}
        </div>
      )}

      {analytics && (
        <div className="stats-grid mb-6">
          <div className="stat-card">
            <div className="stat-top">Students</div>
            <div className="stat-number">{analytics.total_students}</div>
          </div>
          <div className="stat-card">
            <div className="stat-top">Total Opportunities</div>
            <div className="stat-number">{analytics.total_opportunities}</div>
          </div>
          <div className="stat-card">
            <div className="stat-top">Verified Opportunities</div>
            <div className="stat-number">{analytics.verified_opportunities}</div>
          </div>
          <div className="stat-card">
            <div className="stat-top">Tracked Applications</div>
            <div className="stat-number">{analytics.total_applications}</div>
          </div>
        </div>
      )}

      <form onSubmit={handleAddOpportunity} className="stat-card mb-6 grid gap-3 sm:grid-cols-5">
        <input
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          placeholder="Opportunity Title"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          required
        />
        <input
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          placeholder="Organization"
          value={org}
          onChange={(e) => setOrg(e.target.value)}
          required
        />
        <select
          className="rounded-lg border border-[var(--line)] px-2 py-2 text-xs"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
        >
          <option value="internships">Internships</option>
          <option value="full-time-jobs">Full-time jobs</option>
          <option value="hackathons">Hackathons</option>
          <option value="scholarships">Scholarships</option>
          <option value="government-opportunities">Government</option>
        </select>
        <input
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          placeholder="Official URL (https://...)"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          required
        />
        <div className="flex gap-2">
          <select
            className="rounded-lg border border-[var(--line)] px-2 py-2 text-xs"
            value={verification}
            onChange={(e) => setVerification(e.target.value)}
          >
            <option value="verified">verified</option>
            <option value="source_checked">source_checked</option>
            <option value="unverified">unverified</option>
          </select>
          <button type="submit" className="primary-button">
            Publish
          </button>
        </div>
      </form>

      <div className="space-y-2 mb-8">
        {opps.map((o) => (
          <div key={o.id} className="stat-card flex flex-wrap items-center justify-between gap-3 text-xs">
            <div>
              <strong>{o.title}</strong> · {o.issuing_authority} ({o.verification_status})
            </div>
            <div className="flex gap-2">
              {["verified", "source_checked", "expired", "removed"].map((nextStatus) => (
                <button
                  key={nextStatus}
                  type="button"
                  className="outline-button"
                  onClick={async () => {
                    const token = getStoredToken();
                    if (!token) return;
                    await adminUpdateOpportunityStatus(token, o.id, nextStatus);
                    setOpps(
                      await discoverStudentOpportunities(token, {
                        include_expired: true,
                        limit: 50,
                      }),
                    );
                  }}
                >
                  Mark {nextStatus}
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>

      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold">Opportunity Sources &amp; Live Ingestion</h2>
            <p className="text-xs text-[var(--muted)]">
              Add official RSS, JSON Feed, or Schema.org HTML sources and sync them on demand.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className="primary-button"
              onClick={async () => {
                const token = getStoredToken();
                if (!token) return;
                const res = await adminBootstrapDefaultSources(token);
                setNotice(`Synced ${res.sources_count} official feed(s).`);
                setSources(await adminListSources(token));
                setRuns(await adminListIngestionRuns(token));
                setOpps(await discoverStudentOpportunities(token, { include_expired: true, limit: 50 }));
              }}
            >
              Bootstrap &amp; Sync Public Feeds
            </button>
            <button
              type="button"
              className="outline-button"
              onClick={async () => {
                const token = getStoredToken();
                if (!token) return;
                const res = await adminExpireOpportunities(token);
                setNotice(`Expired ${res.expired_count} past-deadline opportunity record(s).`);
                setOpps(await discoverStudentOpportunities(token, { include_expired: true, limit: 50 }));
              }}
            >
              Expire Past Deadlines
            </button>
          </div>
        </div>

        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const token = getStoredToken();
            if (!token) return;
            setError(null);
            await adminCreateSource(token, {
              name: srcName.trim(),
              source_type: srcType,
              base_url: srcBaseUrl.trim(),
              feed_url: srcFeedUrl.trim() || null,
              is_official: true,
            });
            setSrcName("");
            setSrcBaseUrl("");
            setSrcFeedUrl("");
            setSources(await adminListSources(token));
            setNotice("Source added.");
          }}
          className="stat-card grid gap-3 sm:grid-cols-5"
        >
          <input
            className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
            placeholder="Source Name"
            value={srcName}
            onChange={(e) => setSrcName(e.target.value)}
            required
          />
          <select
            className="rounded-lg border border-[var(--line)] px-2 py-2 text-xs"
            value={srcType}
            onChange={(e) => setSrcType(e.target.value)}
          >
            <option value="rss">RSS / Atom</option>
            <option value="json_feed">JSON Feed</option>
            <option value="html_meta">HTML JSON-LD</option>
          </select>
          <input
            className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
            placeholder="Base URL (https://...)"
            value={srcBaseUrl}
            onChange={(e) => setSrcBaseUrl(e.target.value)}
            required
          />
          <input
            className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
            placeholder="Feed URL (optional)"
            value={srcFeedUrl}
            onChange={(e) => setSrcFeedUrl(e.target.value)}
          />
          <button type="submit" className="primary-button">
            Add Source
          </button>
        </form>

        <div className="space-y-2">
          {sources.map((s) => (
            <div key={s.id} className="stat-card flex flex-wrap items-center justify-between gap-3 text-xs">
              <div>
                <strong>{s.name}</strong> · {s.source_type} ·{" "}
                <span className={s.is_active ? "text-emerald-600 font-semibold" : "text-amber-600 font-semibold"}>
                  {s.is_active ? "Active" : "Paused"}
                </span>{" "}
                · <span className="text-[var(--muted)]">{s.feed_url || s.base_url}</span>
                {s.last_sync_status && (
                  <div className="text-[11px] text-[var(--muted)] mt-0.5">
                    Last sync: {s.last_sync_status} {s.last_error ? `(${s.last_error})` : ""}
                  </div>
                )}
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  className="outline-button"
                  onClick={async () => {
                    const token = getStoredToken();
                    if (!token) return;
                    await adminToggleSource(token, s.id);
                    setSources(await adminListSources(token));
                  }}
                >
                  {s.is_active ? "Pause" : "Enable"}
                </button>
                <button
                  type="button"
                  className="outline-button"
                  onClick={async () => {
                    const token = getStoredToken();
                    if (!token) return;
                    const run = await adminSyncSource(token, s.id);
                    setNotice(
                      `Sync ${run.status}: fetched ${run.fetched_count}, created ${run.created_count}, updated ${run.updated_count}.`,
                    );
                    setSources(await adminListSources(token));
                    setRuns(await adminListIngestionRuns(token));
                    setOpps(await discoverStudentOpportunities(token, { include_expired: true, limit: 50 }));
                  }}
                >
                  Sync Now
                </button>
              </div>
            </div>
          ))}
        </div>

        {controlCenter && (
          <div className="stat-card space-y-2 text-xs">
            <h3 className="font-bold">Opportunity Data Control Center</h3>
            <div className="grid gap-2 sm:grid-cols-4">
              <div>Sources: <strong>{controlCenter.active_sources}/{controlCenter.total_sources}</strong> active</div>
              <div>Healthy: <strong>{controlCenter.healthy_sources}</strong> · Failed: <strong>{controlCenter.failed_sources}</strong></div>
              <div>Duplicates Merged: <strong>{controlCenter.duplicates_detected}</strong> · Changes: <strong>{controlCenter.changes_recorded}</strong></div>
              <div>Pending Review: <strong>{controlCenter.pending_verification}</strong> · Errors: <strong>{controlCenter.unresolved_errors}</strong></div>
            </div>
          </div>
        )}

        {queue.length > 0 && (
          <div className="stat-card space-y-2 text-xs">
            <h3 className="font-bold">Verification Queue ({queue.length})</h3>
            {queue.map((item) => (
              <div key={item.id} className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--line)] pt-2">
                <span>
                  <strong>{item.title}</strong> · {item.issuing_authority} ({item.verification_status})
                </span>
                <div className="flex gap-2">
                  <button
                    type="button"
                    className="primary-button h-7 text-[11px]"
                    onClick={async () => {
                      const token = getStoredToken();
                      if (!token) return;
                      await adminVerifyOpportunity(token, item.id, "verified");
                      setQueue(await adminVerificationQueue(token));
                    }}
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    className="outline-button h-7 text-[11px]"
                    onClick={async () => {
                      const token = getStoredToken();
                      if (!token) return;
                      await adminVerifyOpportunity(token, item.id, "removed");
                      setQueue(await adminVerificationQueue(token));
                    }}
                  >
                    Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {runs.length > 0 && (
          <div className="stat-card space-y-2 text-xs">
            <h3 className="font-bold">Recent Ingestion Runs</h3>
            {runs.slice(0, 5).map((r) => (
              <div key={r.id} className="flex flex-wrap justify-between border-t border-[var(--line)] pt-2">
                <span>
                  Status: <strong>{r.status}</strong> · Fetched {r.fetched_count} / Created{" "}
                  {r.created_count} / Updated {r.updated_count}
                </span>
                <span className="text-[var(--muted)]">
                  {new Date(r.started_at).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </StudentShell>
  );
}
