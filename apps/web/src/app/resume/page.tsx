"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  analyzeStudentResume,
  discoverStudentOpportunities,
  fetchStudentProfile,
  getStoredToken,
  ResumeAnalysisResult,
  setStoredToken,
  StudentOpportunityItem,
} from "@/lib/api";

export default function ResumeAnalyzerPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Student");
  const [file, setFile] = useState<File | null>(null);
  const [targetId, setTargetId] = useState("");
  const [opportunities, setOpportunities] = useState<StudentOpportunityItem[]>([]);
  const [report, setReport] = useState<ResumeAnalysisResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    fetchStudentProfile(token).then((p) => setUserName(p.full_name)).catch(() => {});
    discoverStudentOpportunities(token, { limit: 30 }).then(setOpportunities).catch(() => {});
  }, [router]);

  async function handleAnalyze(e: React.FormEvent) {
    e.preventDefault();
    const token = getStoredToken();
    if (!token || !file) return;
    setLoading(true);
    setError(null);
    const fd = new FormData();
    fd.append("file", file);
    if (targetId) fd.append("target_opportunity_id", targetId);
    try {
      setReport(await analyzeStudentResume(token, fd));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Resume analysis failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <StudentShell
      title="Resume Intelligence & JD Matcher"
      breadcrumb="Resume Analyzer"
      userName={userName}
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

      <form onSubmit={handleAnalyze} className="stat-card mb-6 space-y-4">
        <div className="grid gap-4 md:grid-cols-2">
          <label className="block text-xs font-semibold">
            Upload Resume (PDF or DOCX)
            <input
              type="file"
              accept=".pdf,.docx"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="mt-1 block w-full text-xs"
            />
          </label>
          <label className="block text-xs font-semibold">
            Compare Against Opportunity (optional)
            <select
              className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
              value={targetId}
              onChange={(e) => setTargetId(e.target.value)}
            >
              <option value="">General Resume Analysis</option>
              {opportunities.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.title} — {o.issuing_authority}
                </option>
              ))}
            </select>
          </label>
        </div>
        <button type="submit" disabled={!file || loading} className="primary-button">
          {loading ? "Analyzing..." : "Analyze Resume"}
        </button>
      </form>

      {report && (
        <div className="space-y-4">
          <div className="stat-card">
            <div className="text-xs font-bold uppercase text-[var(--muted)]">
              Resume Completeness
            </div>
            <div className="stat-number">{report.completeness_score}%</div>
            <div className="mt-2 flex flex-wrap gap-2">
              {report.extracted_skills.map((s) => (
                <span key={s} className="status-pill green">
                  {s}
                </span>
              ))}
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div className="stat-card text-xs space-y-2">
              <h2 className="text-sm font-bold">ATS Feedback</h2>
              <ul className="list-disc pl-4 space-y-1">
                {report.ats_feedback.map((f) => (
                  <li key={f}>{f}</li>
                ))}
              </ul>
            </div>
            <div className="stat-card text-xs space-y-2">
              <h2 className="text-sm font-bold">Improvement Checklist</h2>
              {report.missing_keywords.length > 0 && (
                <div>
                  <strong>Missing Keywords:</strong> {report.missing_keywords.join(", ")}
                </div>
              )}
              <ul className="list-disc pl-4 space-y-1">
                {report.improvement_checklist.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
    </StudentShell>
  );
}
