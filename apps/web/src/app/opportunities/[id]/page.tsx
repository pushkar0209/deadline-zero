"use client";

import { useParams, useRouter } from "next/navigation";
import { Bookmark, ExternalLink } from "lucide-react";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  evaluateOpportunityMatch,
  fetchOpportunityDetail,
  fetchStudentProfile,
  getStoredToken,
  OpportunityMatchEvaluation,
  setStoredToken,
  StudentOpportunityItem,
  toggleSaveOpportunity,
} from "@/lib/api";

export default function OpportunityDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const [opp, setOpp] = useState<StudentOpportunityItem | null>(null);
  const [match, setMatch] = useState<OpportunityMatchEvaluation | null>(null);
  const [matching, setMatching] = useState(false);
  const [userName, setUserName] = useState("Student");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    fetchStudentProfile(token)
      .then((p) => setUserName(p.full_name))
      .catch(() => {});

    if (params?.id) {
      fetchOpportunityDetail(token, params.id)
        .then(setOpp)
        .catch((err: unknown) => {
          setError(err instanceof Error ? err.message : "Opportunity not found");
        });
    }
  }, [params?.id, router]);

  return (
    <StudentShell
      title={opp?.title ?? "Opportunity Details"}
      breadcrumb="Opportunity Details"
      userName={userName}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-xs text-red-700">
          {error}
        </div>
      )}

      {opp && (
        <div className="space-y-4">
          <div className="stat-card space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="text-xs font-bold uppercase text-[var(--muted)]">
                  {opp.category} · {opp.issuing_authority} · {opp.work_mode}
                </div>
                <div className="mt-1 text-xs text-[var(--muted)]">
                  Verification: <strong>{opp.verification_status}</strong> · Last checked:{" "}
                  {new Date(opp.last_checked_at).toLocaleString()}
                </div>
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  className="outline-button"
                  disabled={matching}
                  onClick={async () => {
                    const token = getStoredToken();
                    if (!token) return;
                    setMatching(true);
                    try {
                      setMatch(await evaluateOpportunityMatch(token, opp.id));
                    } finally {
                      setMatching(false);
                    }
                  }}
                >
                  {matching ? "Checking..." : "Check Eligibility & Match"}
                </button>
                <button
                  type="button"
                  className="outline-button"
                  onClick={async () => {
                    const token = getStoredToken();
                    if (!token) return;
                    await toggleSaveOpportunity(token, opp.id, opp.is_saved);
                    setOpp({ ...opp, is_saved: !opp.is_saved });
                  }}
                >
                  <Bookmark size={14} />
                  {opp.is_saved ? "Saved" : "Save"}
                </button>
                <a
                  href={opp.official_apply_url || opp.original_url}
                  target="_blank"
                  rel="noreferrer"
                  className="primary-button"
                >
                  Official Application
                  <ExternalLink size={14} />
                </a>
              </div>
            </div>

            {opp.summary && <p className="text-sm leading-relaxed">{opp.summary}</p>}

            <div className="grid gap-3 pt-2 text-xs sm:grid-cols-3">
              <div>
                <strong>Location:</strong> {opp.location || "Flexible / Online"}
              </div>
              <div>
                <strong>Deadline:</strong>{" "}
                {opp.submission_deadline
                  ? new Date(opp.submission_deadline).toLocaleString()
                  : "Check official portal"}
              </div>
              <div>
                <strong>Eligibility Scope:</strong>{" "}
                {opp.is_open_to_all ? "Open to all students" : "Specific criteria apply"}
              </div>
            </div>
          </div>

          {match && (
            <div className="stat-card space-y-3 border-[var(--purple)]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-bold">
                  AI Match &amp; Eligibility Analysis: {match.match_score}%
                </h2>
                <span className="status-pill blue uppercase">{match.eligibility_status}</span>
              </div>
              <div className="grid gap-3 text-xs md:grid-cols-2">
                <div>
                  <strong>Satisfied Requirements</strong>
                  <ul className="mt-1 list-disc pl-4">
                    {match.satisfied_requirements.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <strong>Missing Skills &amp; Gaps</strong>
                  <ul className="mt-1 list-disc pl-4">
                    {match.missing_skills.map((s) => (
                      <li key={s}>Missing skill: {s}</li>
                    ))}
                    {match.missing_documents.map((d) => (
                      <li key={d}>Missing document: {d}</li>
                    ))}
                    {match.eligibility_concerns.map((c) => (
                      <li key={c}>{c}</li>
                    ))}
                  </ul>
                </div>
              </div>
              <div className="text-xs">
                <strong>Recommended Steps:</strong> {match.recommended_steps.join(" · ")}
              </div>
              <p className="text-[11px] text-[var(--muted)]">{match.advisory_note}</p>
            </div>
          )}

          <div className="grid gap-4 md:grid-cols-2">
            <div className="stat-card">
              <h2 className="mb-2 text-sm font-bold">Required &amp; Preferred Skills</h2>
              {opp.skills.length === 0 ? (
                <p className="text-xs text-[var(--muted)]">No specific skills listed.</p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {opp.skills.map((s) => (
                    <span
                      key={s.skill_name}
                      className="rounded-full border border-[var(--line)] px-3 py-1 text-xs"
                    >
                      {s.skill_name} {s.is_mandatory ? "(Required)" : "(Preferred)"}
                    </span>
                  ))}
                </div>
              )}
            </div>

            <div className="stat-card space-y-1 text-xs">
              <h2 className="mb-2 text-sm font-bold">Academic Eligibility</h2>
              {opp.eligibility ? (
                <>
                  <div>
                    <strong>Degrees:</strong>{" "}
                    {opp.eligibility.eligible_degrees.join(", ") || "Open"}
                  </div>
                  <div>
                    <strong>Branches:</strong>{" "}
                    {opp.eligibility.eligible_branches.join(", ") || "Open"}
                  </div>
                  <div>
                    <strong>Years:</strong>{" "}
                    {opp.eligibility.eligible_years.join(", ") || "All years"}
                  </div>
                  {opp.eligibility.min_cgpa !== null && (
                    <div>
                      <strong>Minimum CGPA:</strong> {opp.eligibility.min_cgpa}
                    </div>
                  )}
                  {opp.eligibility.eligibility_notes && (
                    <p className="pt-1 text-[var(--muted)]">{opp.eligibility.eligibility_notes}</p>
                  )}
                </>
              ) : (
                <p className="text-[var(--muted)]">
                  {opp.is_open_to_all
                    ? "Open to all college students."
                    : "See official source link for full eligibility rules."}
                </p>
              )}
            </div>
          </div>
        </div>
      )}
    </StudentShell>
  );
}
