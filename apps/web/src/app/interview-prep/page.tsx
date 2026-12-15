"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  fetchStudentProfile,
  getStoredToken,
  InterviewSessionItem,
  setStoredToken,
  startInterviewSession,
  submitInterviewAnswers,
} from "@/lib/api";

export default function InterviewPrepPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Student");
  const [userRole, setUserRole] = useState("student");
  const [targetRole, setTargetRole] = useState("Software Engineer");
  const [sessionType, setSessionType] = useState("technical");
  const [session, setSession] = useState<InterviewSessionItem | null>(null);
  const [answers, setAnswers] = useState<Record<number, string>>({});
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
  }, [router]);

  return (
    <StudentShell
      title="Interview Preparation & Mock Practice"
      breadcrumb="Interview Prep"
      userName={userName}
      userRole={userRole}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      <div className="stat-card mb-6 flex flex-wrap items-center gap-3">
        <input
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          value={targetRole}
          onChange={(e) => setTargetRole(e.target.value)}
          placeholder="Target Role"
        />
        <select
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          value={sessionType}
          onChange={(e) => setSessionType(e.target.value)}
        >
          <option value="technical">Technical Interview</option>
          <option value="hr">HR / Behavioral</option>
          <option value="resume">Resume Deep Dive</option>
        </select>
        <button
          type="button"
          disabled={loading}
          className="primary-button"
          onClick={async () => {
            const token = getStoredToken();
            if (!token) return;
            setLoading(true);
            try {
              const s = await startInterviewSession(token, { target_role: targetRole, session_type: sessionType });
              setSession(s);
              setAnswers({});
            } finally {
              setLoading(false);
            }
          }}
        >
          {loading ? "Starting..." : "Start Mock Session"}
        </button>
      </div>

      {session && (
        <div className="stat-card space-y-4 text-xs">
          <strong className="text-sm">{session.target_role} ({session.session_type})</strong>
          {session.questions.map((q) => (
            <div key={q.id} className="space-y-1.5">
              <div className="font-semibold">Q{q.id} [{q.focus_area}]: {q.question}</div>
              <textarea
                rows={2}
                className="w-full rounded-lg border border-[var(--line)] p-2.5 text-xs"
                placeholder="Write your response using the STAR / architecture method..."
                value={answers[q.id] || ""}
                onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
              />
            </div>
          ))}
          <button
            type="button"
            className="primary-button"
            onClick={async () => {
              const token = getStoredToken();
              if (!token) return;
              const payload = session.questions.map((q) => ({ id: q.id, answer: answers[q.id] || "" }));
              const res = await submitInterviewAnswers(token, session.id, payload);
              setSession((prev) => (prev ? { ...prev, feedback: res.feedback } : prev));
            }}
          >
            Submit &amp; Get Feedback
          </button>

          {session.feedback && session.feedback.clarity_note && (
            <div className="rounded-xl border border-[var(--line)] bg-[var(--surface-alt)] p-3 space-y-1">
              <strong>Feedback: {session.feedback.clarity_note}</strong>
              <ul className="list-disc pl-4 text-[var(--muted)]">
                {(session.feedback.next_steps || []).map((step: string) => (
                  <li key={step}>{step}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </StudentShell>
  );
}
