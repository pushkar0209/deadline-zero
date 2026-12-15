"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  CareerRoadmapItem,
  createCareerRoadmap,
  fetchStudentProfile,
  getStoredToken,
  listCareerRoadmaps,
  setStoredToken,
  toggleRoadmapWeek,
} from "@/lib/api";

export default function RoadmapPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Student");
  const [userRole, setUserRole] = useState("student");
  const [targetRole, setTargetRole] = useState("AI/ML Engineer");
  const [weeklyHours, setWeeklyHours] = useState(10);
  const [durationWeeks, setDurationWeeks] = useState(6);
  const [roadmaps, setRoadmaps] = useState<CareerRoadmapItem[]>([]);
  const [loading, setLoading] = useState(false);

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
    listCareerRoadmaps(token).then(setRoadmaps).catch(() => {});
  }, [router]);

  return (
    <StudentShell
      title="Personalized Learning Roadmaps"
      breadcrumb="Career Roadmap"
      userName={userName}
      userRole={userRole}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          const token = getStoredToken();
          if (!token) return;
          setLoading(true);
          try {
            const created = await createCareerRoadmap(token, {
              target_role: targetRole,
              weekly_hours: weeklyHours,
              duration_weeks: durationWeeks,
            });
            setRoadmaps((prev) => [created, ...prev]);
          } finally {
            setLoading(false);
          }
        }}
        className="stat-card mb-6 grid gap-3 sm:grid-cols-4"
      >
        <input
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          value={targetRole}
          onChange={(e) => setTargetRole(e.target.value)}
          placeholder="Target Role"
        />
        <input
          type="number"
          min={2}
          max={50}
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          value={weeklyHours}
          onChange={(e) => setWeeklyHours(Number(e.target.value))}
          placeholder="Hours/week"
        />
        <input
          type="number"
          min={2}
          max={16}
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          value={durationWeeks}
          onChange={(e) => setDurationWeeks(Number(e.target.value))}
          placeholder="Weeks"
        />
        <button type="submit" disabled={loading} className="primary-button">
          {loading ? "Generating..." : "Generate Roadmap"}
        </button>
      </form>

      <div className="space-y-5">
        {roadmaps.map((rm) => (
          <div key={rm.id} className="stat-card space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <strong className="text-sm">{rm.target_role} ({rm.duration_weeks} weeks · {rm.weekly_hours} hrs/wk)</strong>
              <span className="status-pill blue">
                {(rm.completed_weeks || []).length}/{rm.weeks.length} completed
              </span>
            </div>
            <div className="grid gap-2 md:grid-cols-2">
              {rm.weeks.map((w) => {
                const done = (rm.completed_weeks || []).includes(w.week);
                return (
                  <div key={w.week} className="rounded-xl border border-[var(--line)] p-3 space-y-1.5">
                    <div className="flex items-center justify-between">
                      <strong>Week {w.week}</strong>
                      <button
                        type="button"
                        className="outline-button h-7 text-[10px]"
                        onClick={async () => {
                          const token = getStoredToken();
                          if (!token) return;
                          const res = await toggleRoadmapWeek(token, rm.id, w.week);
                          setRoadmaps((prev) =>
                            prev.map((item) => (item.id === rm.id ? { ...item, completed_weeks: res.completed_weeks } : item)),
                          );
                        }}
                      >
                        {done ? "Completed ✓" : "Mark Done"}
                      </button>
                    </div>
                    <p>{w.goal}</p>
                    <p className="text-[var(--muted)]">Milestone: {w.project_milestone}</p>
                  </div>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </StudentShell>
  );
}
