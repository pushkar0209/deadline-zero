"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  AdminAnalyticsData,
  adminCreateOpportunity,
  adminUpdateOpportunityStatus,
  discoverStudentOpportunities,
  fetchAdminAnalytics,
  fetchStudentProfile,
  getStoredToken,
  setStoredToken,
  StudentOpportunityItem,
} from "@/lib/api";

export default function AdminDashboardPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Admin");
  const [userRole, setUserRole] = useState("student");
  const [analytics, setAnalytics] = useState<AdminAnalyticsData | null>(null);
  const [opps, setOpps] = useState<StudentOpportunityItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [org, setOrg] = useState("");
  const [category, setCategory] = useState("internships");
  const [url, setUrl] = useState("");
  const [verification, setVerification] = useState("verified");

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

      <div className="space-y-2">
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
    </StudentShell>
  );
}
