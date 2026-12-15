"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  DeadlineCalendarEvent,
  discoverStudentOpportunities,
  fetchDeadlineCalendar,
  fetchRecommendedOpportunities,
  fetchStudentApplications,
  getApiBaseUrl,
  getStoredToken,
  RecommendedOpportunityItem,
  setStoredToken,
  StudentApplicationItem,
  StudentOpportunityItem,
} from "@/lib/api";

interface StudentDashboardData {
  user: {
    id: string;
    full_name: string;
    email: string;
    role: string;
  };
  onboarding_completed: boolean;
  profile_completeness: number;
  metrics: {
    matching_opportunities: number;
    new_opportunities: number;
    saved_opportunities: number;
    applications_submitted: number;
    upcoming_deadlines: number;
    registered_hackathons: number;
    active_internships: number;
    completed_certifications: number;
    skills_count: number;
    unread_notifications: number;
  };
}

export default function StudentDashboardPage() {
  const router = useRouter();
  const [data, setData] = useState<StudentDashboardData | null>(null);
  const [recommended, setRecommended] = useState<RecommendedOpportunityItem[]>([]);
  const [trending, setTrending] = useState<StudentOpportunityItem[]>([]);
  const [deadlines, setDeadlines] = useState<DeadlineCalendarEvent[]>([]);
  const [apps, setApps] = useState<StudentApplicationItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    const baseUrl = getApiBaseUrl();
    fetch(`${baseUrl}/student/dashboard`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async (res) => {
        if (res.status === 401) {
          setStoredToken(null);
          router.replace("/login");
          return null;
        }
        if (!res.ok) throw new Error(`Failed to load student dashboard (${res.status})`);
        return (await res.json()) as StudentDashboardData;
      })
      .then((payload) => {
        if (payload) setData(payload);
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to load dashboard");
      });

    fetchRecommendedOpportunities(token).then((r) => setRecommended(r.slice(0, 4))).catch(() => {});
    discoverStudentOpportunities(token, { sort_by: "popular", limit: 4 })
      .then(setTrending)
      .catch(() => {});
    fetchDeadlineCalendar(token).then((d) => setDeadlines(d.slice(0, 4))).catch(() => {});
    fetchStudentApplications(token).then((a) => setApps(a.slice(0, 4))).catch(() => {});
  }, [router]);

  return (
    <StudentShell
      title={data ? `Welcome back, ${data.user.full_name}` : "Student Dashboard"}
      breadcrumb="Dashboard"
      userName={data?.user.full_name}
      userEmail={data?.user.email}
      userRole={data?.user.role}
      unreadNotifications={data?.metrics.unread_notifications ?? 0}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      {error && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {data && !data.onboarding_completed && (
        <div className="focus-banner mb-6">
          <div className="focus-copy">
            <strong>Complete your Student &amp; Academic Profile ({data.profile_completeness}%)</strong>
            <p>
              Add your degree, branch, year, skills, and career interests to unlock personalized
              internship, hackathon, and scholarship matching.
            </p>
            <div className="progress-track">
              <span style={{ width: `${Math.max(8, data.profile_completeness)}%` }} />
            </div>
          </div>
          <Link href="/onboarding" className="primary-button">
            Start Onboarding
          </Link>
        </div>
      )}

      <div className="stats-grid mb-6">
        <div className="stat-card">
          <div className="stat-top">
            <span>Matching Opportunities</span>
            <span className="stat-icon purple">★</span>
          </div>
          <div className="stat-number">{data?.metrics.matching_opportunities ?? 0}</div>
          <div className="stat-foot">Personalized from your profile</div>
        </div>
        <div className="stat-card">
          <div className="stat-top">
            <span>New This Week</span>
            <span className="stat-icon green">✦</span>
          </div>
          <div className="stat-number">{data?.metrics.new_opportunities ?? 0}</div>
          <div className="stat-foot">{data?.metrics.saved_opportunities ?? 0} saved</div>
        </div>
        <div className="stat-card">
          <div className="stat-top">
            <span>Applications Submitted</span>
            <span className="stat-icon blue">↗</span>
          </div>
          <div className="stat-number">{data?.metrics.applications_submitted ?? 0}</div>
          <div className="stat-foot">{data?.metrics.completed_certifications ?? 0} certifications</div>
        </div>
        <div className="stat-card">
          <div className="stat-top">
            <span>Upcoming Deadlines</span>
            <span className="stat-icon amber">⏱</span>
          </div>
          <div className="stat-number">{data?.metrics.upcoming_deadlines ?? 0}</div>
          <div className="stat-foot">Profile {data?.profile_completeness ?? 0}% complete</div>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="stat-card space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold">Recommended for You</h2>
            <Link href="/opportunities" className="text-xs font-semibold text-[var(--purple)]">
              Explore all →
            </Link>
          </div>
          {recommended.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[var(--line)] bg-[var(--surface-alt)] p-4 text-xs text-[var(--muted)] space-y-2.5">
              <p>No recommended opportunities matched yet.</p>
              <div className="flex flex-wrap gap-2">
                <Link href="/opportunities" className="outline-button">
                  Browse Opportunities
                </Link>
                <Link href="/profile" className="outline-button">
                  Update Skills
                </Link>
              </div>
            </div>
          ) : (
            recommended.map((item) => (
              <Link
                key={item.opportunity.id}
                href={`/opportunities/${item.opportunity.id}`}
                className="flex items-center justify-between rounded-lg border border-[var(--line)] p-3 text-xs hover:border-[var(--purple)]"
              >
                <div>
                  <strong>{item.opportunity.title}</strong>
                  <div className="text-[var(--muted)]">
                    {item.opportunity.issuing_authority} · {item.eligibility_status}
                  </div>
                </div>
                <span className="status-pill green">{item.match_score}% match</span>
              </Link>
            ))
          )}
        </div>

        <div className="stat-card space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold">Deadline Tracker</h2>
            <Link href="/calendar" className="text-xs text-[var(--purple)]">
              Open calendar
            </Link>
          </div>
          {deadlines.length === 0 ? (
            <p className="text-xs text-[var(--muted)]">No upcoming deadlines tracked yet.</p>
          ) : (
            deadlines.map((d) => (
              <div
                key={d.id}
                className="flex items-center justify-between rounded-lg border border-[var(--line)] p-3 text-xs"
              >
                <div>
                  <strong>{d.title}</strong>
                  <div className="text-[var(--muted)]">{d.organization}</div>
                </div>
                <span className="font-semibold">
                  {d.deadline_at ? new Date(d.deadline_at).toLocaleDateString() : "TBD"}
                </span>
              </div>
            ))
          )}
        </div>

        <div className="stat-card space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold">Trending Opportunities</h2>
            <Link href="/internships" className="text-xs text-[var(--purple)]">
              Internships Hub
            </Link>
          </div>
          {trending.length === 0 ? (
            <p className="text-xs text-[var(--muted)]">No active opportunities published yet.</p>
          ) : (
            trending.map((opp) => (
              <Link
                key={opp.id}
                href={`/opportunities/${opp.id}`}
                className="flex items-center justify-between rounded-lg border border-[var(--line)] p-3 text-xs"
              >
                <span>
                  <strong>{opp.title}</strong> · {opp.issuing_authority}
                </span>
                <span className="status-pill blue">{opp.category}</span>
              </Link>
            ))
          )}
        </div>

        <div className="stat-card space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold">Continue Your Applications &amp; AI Assistant</h2>
            <Link href="/applications" className="text-xs text-[var(--purple)]">
              Open tracker
            </Link>
          </div>
          {apps.length === 0 ? (
            <p className="text-xs text-[var(--muted)]">
              No tracked applications yet. Add applications or ask the AI Career Assistant for
              guidance.
            </p>
          ) : (
            apps.map((a) => (
              <div
                key={a.id}
                className="flex items-center justify-between rounded-lg border border-[var(--line)] p-3 text-xs"
              >
                <span>
                  <strong>{a.title}</strong> · {a.organization_name}
                </span>
                <span className="status-pill amber">{a.status.replaceAll("_", " ")}</span>
              </div>
            ))
          )}
          <div className="pt-2">
            <Link href="/assistant" className="primary-button inline-flex">
              Ask AI Career Assistant
            </Link>
          </div>
        </div>
      </div>
    </StudentShell>
  );
}
