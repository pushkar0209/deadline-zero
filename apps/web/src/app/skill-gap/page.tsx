"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  createSkillGap,
  fetchStudentProfile,
  getStoredToken,
  listSkillGaps,
  setStoredToken,
  SkillGapReportItem,
} from "@/lib/api";

const ROLES = [
  "AI/ML Engineer",
  "Software Engineer",
  "Full-Stack Developer",
  "Data Scientist",
  "Android Developer",
  "Cloud Engineer",
  "Cybersecurity Analyst",
];

export default function SkillGapPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Student");
  const [userRole, setUserRole] = useState("student");
  const [targetRole, setTargetRole] = useState("AI/ML Engineer");
  const [reports, setReports] = useState<SkillGapReportItem[]>([]);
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
    listSkillGaps(token).then(setReports).catch(() => {});
  }, [router]);

  async function handleAnalyze(e: React.FormEvent) {
    e.preventDefault();
    const token = getStoredToken();
    if (!token) return;
    setLoading(true);
    try {
      const created = await createSkillGap(token, targetRole);
      setReports((prev) => [created, ...prev]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <StudentShell
      title="Skill Gap Analyzer & Project Recommendations"
      breadcrumb="Skill Gap"
      userName={userName}
      userRole={userRole}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      <form onSubmit={handleAnalyze} className="stat-card mb-6 flex flex-wrap items-center gap-3">
        <select
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          value={targetRole}
          onChange={(e) => setTargetRole(e.target.value)}
        >
          {ROLES.map((r) => (
            <option key={r} value={r}>{r}</option>
          ))}
        </select>
        <button type="submit" disabled={loading} className="primary-button">
          {loading ? "Analyzing..." : "Analyze Skill Gap"}
        </button>
      </form>

      <div className="space-y-4">
        {reports.map((rep) => (
          <div key={rep.id} className="stat-card space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <strong className="text-sm">{rep.target_role}</strong>
              <span className="status-pill green">Readiness: {rep.readiness_score}%</span>
            </div>
            <div>
              <strong>Missing Skills:</strong>{" "}
              {rep.missing_skills.length ? rep.missing_skills.join(", ") : "All core skills covered!"}
            </div>
            <div>
              <strong>Priority Learning Order:</strong> {rep.learning_order.join(" → ")}
            </div>
            {rep.suggested_projects?.map((proj, idx) => (
              <div key={idx} className="rounded-xl border border-[var(--line)] bg-[var(--surface-alt)] p-3">
                <strong>Project Idea: {proj.title}</strong>
                <p className="text-[var(--muted)] mt-1">{proj.problem_statement}</p>
                <div className="mt-1">Stack: {(proj.stack || []).join(", ")}</div>
              </div>
            ))}
          </div>
        ))}
      </div>
    </StudentShell>
  );
}
