"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  CollegeDashboardData,
  createInstitution,
  fetchCollegeDashboard,
  fetchStudentProfile,
  getStoredToken,
  setStoredToken,
} from "@/lib/api";

export default function CollegeDashboardPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Staff");
  const [userRole, setUserRole] = useState("student");
  const [dashboard, setDashboard] = useState<CollegeDashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [instName, setInstName] = useState("");
  const [instCode, setInstCode] = useState("");

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    fetchStudentProfile(token).then((p) => {
      setUserName(p.full_name);
      setUserRole(p.role);
    }).catch(() => {});
    fetchCollegeDashboard(token)
      .then(setDashboard)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Institution access required"));
  }, [router]);

  return (
    <StudentShell
      title="College & Placement Intelligence Dashboard"
      breadcrumb="College Dashboard"
      userName={userName}
      userRole={userRole}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      {error && (
        <div className="stat-card mb-6 space-y-3 text-xs">
          <div className="text-amber-700">{error}</div>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const token = getStoredToken();
              if (!token) return;
              await createInstitution(token, { name: instName, code: instCode });
              setError(null);
              setDashboard(await fetchCollegeDashboard(token));
            }}
            className="flex flex-wrap gap-2"
          >
            <input
              className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
              placeholder="Institution Name"
              value={instName}
              onChange={(e) => setInstName(e.target.value)}
              required
            />
            <input
              className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
              placeholder="Code (e.g. IIITH)"
              value={instCode}
              onChange={(e) => setInstCode(e.target.value)}
              required
            />
            <button type="submit" className="primary-button">Register Institution</button>
          </form>
        </div>
      )}

      {dashboard && (
        <>
          <div className="stats-grid mb-6">
            <div className="stat-card">
              <div className="stat-top">Consented Students</div>
              <div className="stat-number">{dashboard.aggregated_metrics.registered_students}</div>
            </div>
            <div className="stat-card">
              <div className="stat-top">Avg Profile Completeness</div>
              <div className="stat-number">{dashboard.aggregated_metrics.avg_profile_completeness}%</div>
            </div>
            <div className="stat-card">
              <div className="stat-top">Applications Tracked</div>
              <div className="stat-number">{dashboard.aggregated_metrics.applications_submitted}</div>
            </div>
            <div className="stat-card">
              <div className="stat-top">Active Opportunities</div>
              <div className="stat-number">{dashboard.aggregated_metrics.opportunities_available}</div>
            </div>
          </div>

          <div className="grid gap-6 md:grid-cols-2 text-xs">
            <div className="stat-card space-y-2">
              <h2 className="text-sm font-bold">Department Breakdown</h2>
              {(dashboard.department_breakdown || []).map((d) => (
                <div key={d.department} className="flex justify-between border-t border-[var(--line)] pt-2">
                  <span>{d.department}</span>
                  <strong>{d.students} student(s)</strong>
                </div>
              ))}
            </div>
            <div className="stat-card space-y-2">
              <h2 className="text-sm font-bold">Top Aggregated Skills</h2>
              {(dashboard.top_skills || []).map((s) => (
                <div key={s.skill} className="flex justify-between border-t border-[var(--line)] pt-2">
                  <span>{s.skill}</span>
                  <strong>{s.count}</strong>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </StudentShell>
  );
}
