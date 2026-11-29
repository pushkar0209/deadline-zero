"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import {
  BidReadinessReportData,
  createBid,
  evaluateTenderReadinessWithWeights,
  fetchBidReadinessReport,
  fetchMe,
  getStoredOrgId,
  getStoredToken,
  listTenders,
  reviewEligibilityAssessment,
  ScoringWeightsInput,
  setStoredOrgId,
  TenderDocumentSummary,
} from "@/lib/api";

const STATUS_STYLE: Record<string, string> = {
  PASS: "bg-[#eaf7f1] text-[#218765]",
  FAIL: "bg-red-50 text-red-700",
  UNKNOWN: "bg-[#edf3ff] text-[#3e72c9]",
  REVIEW: "bg-[#fff4e5] text-[#a96e1e]",
};

function EligibilityContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const requestedTenderId = searchParams.get("tenderId");

  const [token, setToken] = useState<string | null>(null);
  const [orgId, setOrgId] = useState<string | null>(null);
  const [tenders, setTenders] = useState<TenderDocumentSummary[]>([]);
  const [selectedTenderId, setSelectedTenderId] = useState<string>("");
  const [report, setReport] = useState<BidReadinessReportData | null>(null);
  const [loading, setLoading] = useState(true);
  const [evaluating, setEvaluating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const [showWeights, setShowWeights] = useState(false);
  const [weights, setWeights] = useState<ScoringWeightsInput>({
    technical: 30,
    experience: 25,
    scope: 20,
    financial: 15,
    geographic: 10,
  });
  const [notesByAssessment, setNotesByAssessment] = useState<Record<string, string>>({});

  const loadReportIfExists = useCallback(
    async (authToken: string, targetOrgId: string, tenderId: string) => {
      try {
        const existing = await fetchBidReadinessReport(authToken, targetOrgId, tenderId);
        setReport(existing);
        const notesMap: Record<string, string> = {};
        for (const a of existing.assessments) {
          notesMap[a.id] = a.human_notes ?? "";
        }
        setNotesByAssessment(notesMap);
      } catch {
        setReport(null);
      }
    },
    [],
  );

  useEffect(() => {
    let cancelled = false;

    async function init() {
      const storedToken = getStoredToken();
      if (!storedToken) {
        if (!cancelled) setLoading(false);
        return;
      }
      try {
        const me = await fetchMe(storedToken);
        if (cancelled) return;
        setToken(storedToken);
        const preferred = getStoredOrgId();
        const active =
          me.memberships.find((m) => m.organization_id === preferred)?.organization_id ??
          me.memberships[0]?.organization_id ??
          null;
        setOrgId(active);
        setStoredOrgId(active);
        if (active) {
          const list = await listTenders(storedToken, active);
          if (cancelled) return;
          setTenders(list);
          const initialId =
            (requestedTenderId && list.some((t) => t.id === requestedTenderId)
              ? requestedTenderId
              : list[0]?.id) ?? "";
          if (initialId) {
            setSelectedTenderId(initialId);
            await loadReportIfExists(storedToken, active, initialId);
          }
        }
      } catch (err: unknown) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to initialize eligibility view");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void init();
    return () => {
      cancelled = true;
    };
  }, [loadReportIfExists, requestedTenderId]);

  async function handleSelectTender(tenderId: string) {
    setSelectedTenderId(tenderId);
    setError(null);
    setMessage(null);
    if (token && orgId && tenderId) {
      await loadReportIfExists(token, orgId, tenderId);
    }
  }

  async function handleEvaluate() {
    if (!token || !orgId || !selectedTenderId) return;
    setError(null);
    setMessage(null);
    const weightSum =
      weights.technical +
      weights.experience +
      weights.scope +
      weights.financial +
      weights.geographic;
    if (Math.abs(weightSum - 100) > 0.01) {
      setError(`Scoring weights must sum to 100 (currently ${weightSum}).`);
      return;
    }
    setEvaluating(true);
    try {
      const result = await evaluateTenderReadinessWithWeights(
        token,
        orgId,
        selectedTenderId,
        weights,
      );
      setReport(result);
      setMessage("Bid-readiness evaluation completed.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to evaluate tender");
    } finally {
      setEvaluating(false);
    }
  }

  async function handleHumanStatus(
    assessmentId: string,
    humanStatus: "PASS" | "FAIL" | "UNKNOWN" | "REVIEW",
  ) {
    if (!token || !orgId || !selectedTenderId) return;
    setError(null);
    try {
      await reviewEligibilityAssessment(token, orgId, selectedTenderId, assessmentId, {
        human_status: humanStatus,
        human_notes: notesByAssessment[assessmentId] ?? undefined,
      });
      await loadReportIfExists(token, orgId, selectedTenderId);
      setMessage(`Updated assessment review to ${humanStatus}.`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update assessment review");
    }
  }

  async function handleSaveNotesOnly(assessmentId: string) {
    if (!token || !orgId || !selectedTenderId) return;
    setError(null);
    try {
      await reviewEligibilityAssessment(token, orgId, selectedTenderId, assessmentId, {
        human_notes: notesByAssessment[assessmentId] ?? "",
      });
      await loadReportIfExists(token, orgId, selectedTenderId);
      setMessage("Saved reviewer notes.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save notes");
    }
  }

  async function handleCreateBidProject() {
    if (!token || !orgId || !selectedTenderId || !report) return;
    setError(null);
    try {
      const hasFail = (report.status_counts.FAIL ?? 0) > 0;
      await createBid(token, orgId, {
        title: report.tender_title || "Tender Bid Project",
        tender_document_id: selectedTenderId,
        decision: hasFail ? "pending" : "bid",
        status: hasFail ? "under_review" : "qualified",
        notes: `Created from Eligibility Report (Relevance ${report.match.overall_score}%).`,
      });
      router.push("/bids");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to create bid project");
    }
  }

  if (loading) {
    return (
      <main className="min-h-screen flex items-center justify-center bg-[#f7f8fb] text-xs text-[#748097]">
        Loading Eligibility Engine...
      </main>
    );
  }

  if (!token || !orgId) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6 bg-[#f7f8fb]">
        <div className="max-w-md w-full bg-white border border-[#e8ebf1] rounded-xl p-7 text-center">
          <h1 className="text-lg font-bold text-[#1b2943] mb-2">
            Eligibility Report requires sign-in
          </h1>
          <p className="text-xs text-[#748097] mb-5">
            Sign in to compare your Company DNA against extracted tender requirements.
          </p>
          <div className="flex items-center justify-center gap-3">
            <Link href="/login" className="primary-button">
              Sign in
            </Link>
            <Link href="/tenders" className="outline-button">
              Tender analyzer
            </Link>
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[#f7f8fb] p-6 md:p-10">
      <div className="max-w-6xl mx-auto space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-4 bg-white border border-[#e8ebf1] rounded-xl px-5 py-4">
          <div>
            <div className="text-[10px] font-bold tracking-widest text-[#929caf]">
              INTELLIGENCE ENGINE · BID-READINESS REPORT
            </div>
            <h1 className="text-lg font-bold text-[#1b2943]">
              Company-to-Tender Match &amp; Eligibility Assessment
            </h1>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/" className="outline-button">
              Overview
            </Link>
            <Link href="/company-dna" className="outline-button">
              Company DNA
            </Link>
            <Link href="/tenders" className="outline-button">
              Tender analyzer
            </Link>
          </div>
        </header>

        <section className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3 flex-1">
              <label htmlFor="tenderSelect" className="text-xs font-semibold text-[#39445a]">
                Select tender:
              </label>
              <select
                id="tenderSelect"
                value={selectedTenderId}
                onChange={(e) => handleSelectTender(e.target.value)}
                className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs bg-white min-w-[260px]"
              >
                {tenders.length === 0 && <option value="">No uploaded tenders</option>}
                {tenders.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.title || t.original_filename} ({t.page_count} pages)
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={() => setShowWeights((prev) => !prev)}
                className="outline-button h-9 cursor-pointer"
              >
                {showWeights ? "Hide weights" : "Configure weights"}
              </button>
            </div>
            <div className="flex gap-2">
              {report && (
                <button
                  type="button"
                  onClick={handleCreateBidProject}
                  className="outline-button h-9 cursor-pointer"
                >
                  Start bid project
                </button>
              )}
              <button
                onClick={handleEvaluate}
                disabled={evaluating || !selectedTenderId}
                className="primary-button h-9 cursor-pointer disabled:opacity-60"
              >
                {evaluating ? "Evaluating..." : "Run eligibility assessment"}
              </button>
            </div>
          </div>

          {showWeights && (
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3 pt-3 border-t border-[#e8ebf1] text-xs">
              {(
                [
                  ["technical", "Technical (%)"],
                  ["experience", "Experience (%)"],
                  ["scope", "Scope (%)"],
                  ["financial", "Financial (%)"],
                  ["geographic", "Geographic (%)"],
                ] as const
              ).map(([key, label]) => (
                <label key={key} className="space-y-1">
                  <span className="block text-[11px] font-semibold text-[#39445a]">{label}</span>
                  <input
                    type="number"
                    min={0}
                    max={100}
                    value={weights[key]}
                    onChange={(e) =>
                      setWeights((prev) => ({ ...prev, [key]: Number(e.target.value) || 0 }))
                    }
                    className="w-full h-8 px-2 rounded border border-[#e8ebf1]"
                  />
                </label>
              ))}
            </div>
          )}
        </section>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">
            {error}
          </div>
        )}
        {message && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800">
            {message}
          </div>
        )}

        {report && (
          <>
            <div className="rounded-lg border border-[#e6e3ff] bg-[#fbfaff] px-4 py-3 text-xs text-[#5549bc]">
              {report.disclaimer}
            </div>

            <section className="grid grid-cols-2 md:grid-cols-6 gap-3">
              <div className="bg-white border border-[#e8ebf1] rounded-xl p-4 col-span-2 md:col-span-1">
                <div className="text-[10px] font-bold text-[#929caf]">RELEVANCE SCORE</div>
                <div className="text-2xl font-bold text-[#6558d3] mt-1">
                  {report.match.overall_score}%
                </div>
              </div>
              <div className="bg-white border border-[#e8ebf1] rounded-xl p-4">
                <div className="text-[10px] font-bold text-[#929caf]">
                  TECHNICAL ({report.match.weights_json.technical ?? 30}%)
                </div>
                <div className="text-lg font-bold text-[#1b2943] mt-1">
                  {report.match.technical_score}%
                </div>
              </div>
              <div className="bg-white border border-[#e8ebf1] rounded-xl p-4">
                <div className="text-[10px] font-bold text-[#929caf]">
                  EXPERIENCE ({report.match.weights_json.experience ?? 25}%)
                </div>
                <div className="text-lg font-bold text-[#1b2943] mt-1">
                  {report.match.experience_score}%
                </div>
              </div>
              <div className="bg-white border border-[#e8ebf1] rounded-xl p-4">
                <div className="text-[10px] font-bold text-[#929caf]">
                  SCOPE ({report.match.weights_json.scope ?? 20}%)
                </div>
                <div className="text-lg font-bold text-[#1b2943] mt-1">
                  {report.match.scope_score}%
                </div>
              </div>
              <div className="bg-white border border-[#e8ebf1] rounded-xl p-4">
                <div className="text-[10px] font-bold text-[#929caf]">
                  FINANCIAL ({report.match.weights_json.financial ?? 15}%)
                </div>
                <div className="text-lg font-bold text-[#1b2943] mt-1">
                  {report.match.financial_score}%
                </div>
              </div>
              <div className="bg-white border border-[#e8ebf1] rounded-xl p-4">
                <div className="text-[10px] font-bold text-[#929caf]">
                  GEOGRAPHIC ({report.match.weights_json.geographic ?? 10}%)
                </div>
                <div className="text-lg font-bold text-[#1b2943] mt-1">
                  {report.match.geographic_score}%
                </div>
              </div>
            </section>

            <section className="grid md:grid-cols-3 gap-4 text-xs">
              <div className="bg-white border border-[#e8ebf1] rounded-xl p-4">
                <h2 className="font-bold text-[#1b2943] mb-2">Matching evidence</h2>
                <ul className="list-disc pl-4 space-y-1 text-[#39445a]">
                  {report.match.matching_evidence.length === 0 ? (
                    <li>None matched yet</li>
                  ) : (
                    report.match.matching_evidence.map((item, i) => <li key={i}>{item}</li>)
                  )}
                </ul>
              </div>
              <div className="bg-white border border-[#e8ebf1] rounded-xl p-4">
                <h2 className="font-bold text-[#1b2943] mb-2">Missing information</h2>
                <ul className="list-disc pl-4 space-y-1 text-[#39445a]">
                  {report.match.missing_information.length === 0 ? (
                    <li>No missing profile data detected</li>
                  ) : (
                    report.match.missing_information.map((item, i) => <li key={i}>{item}</li>)
                  )}
                </ul>
              </div>
              <div className="bg-white border border-[#e8ebf1] rounded-xl p-4">
                <h2 className="font-bold text-[#1b2943] mb-2">Qualification gaps</h2>
                <ul className="list-disc pl-4 space-y-1 text-[#39445a]">
                  {report.match.qualification_gaps.length === 0 ? (
                    <li>No mandatory gaps flagged</li>
                  ) : (
                    report.match.qualification_gaps.map((item, i) => <li key={i}>{item}</li>)
                  )}
                </ul>
              </div>
            </section>

            <section className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-bold text-[#1b2943]">
                  Clause-by-clause eligibility assessment
                </h2>
                <div className="flex gap-2 text-[11px]">
                  {(["PASS", "FAIL", "UNKNOWN", "REVIEW"] as const).map((st) => (
                    <span
                      key={st}
                      className={`px-2.5 py-0.5 rounded-full font-semibold ${STATUS_STYLE[st]}`}
                    >
                      {st}: {report.status_counts[st] ?? 0}
                    </span>
                  ))}
                </div>
              </div>

              <div className="space-y-3">
                {report.assessments.map((a) => (
                  <article
                    key={a.id}
                    className="border border-[#e8ebf1] rounded-lg p-4 text-xs space-y-2.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span
                          className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold ${
                            STATUS_STYLE[a.effective_status] ?? ""
                          }`}
                        >
                          {a.effective_status}
                        </span>
                        <strong className="text-[#1b2943]">
                          {a.requirement_title || a.category}
                        </strong>
                      </div>
                      <span className="text-[11px] text-[#748097]">Page {a.page_number}</span>
                    </div>

                    <p className="bg-[#f7f8fb] rounded p-2 font-mono text-[11px] text-[#39445a]">
                      &ldquo;{a.source_excerpt}&rdquo;
                    </p>

                    <div className="grid md:grid-cols-2 gap-2 text-[11px] text-[#39445a]">
                      <div>
                        <strong>Company evidence:</strong> {a.company_evidence_summary}
                      </div>
                      {a.calculation_detail && (
                        <div>
                          <strong>Calculation:</strong> {a.calculation_detail}
                        </div>
                      )}
                    </div>

                    <div className="text-[11px] text-[#1b2943]">
                      <strong>Assessment:</strong> {a.explanation}
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#e8ebf1]">
                      <span className="text-[11px] text-[#748097]">
                        <strong>Next step:</strong> {a.corrective_action}
                      </span>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <input
                          type="text"
                          value={notesByAssessment[a.id] ?? ""}
                          onChange={(e) =>
                            setNotesByAssessment((prev) => ({ ...prev, [a.id]: e.target.value }))
                          }
                          placeholder="Reviewer notes..."
                          className="h-7 px-2 rounded border border-[#e8ebf1] text-[11px] w-44"
                        />
                        <button
                          type="button"
                          onClick={() => handleSaveNotesOnly(a.id)}
                          className="outline-button h-7 px-2 text-[10px] cursor-pointer"
                        >
                          Save note
                        </button>
                        {(["PASS", "FAIL", "UNKNOWN", "REVIEW"] as const).map((st) => (
                          <button
                            key={st}
                            onClick={() => handleHumanStatus(a.id, st)}
                            className={`px-2 py-0.5 rounded border text-[10px] cursor-pointer ${
                              a.effective_status === st
                                ? "border-[#6558d3] bg-[#f0efff] text-[#5549bc] font-bold"
                                : "border-[#e8ebf1] text-[#748097]"
                            }`}
                          >
                            {st}
                          </button>
                        ))}
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            </section>
          </>
        )}
      </div>
    </main>
  );
}

export default function EligibilityPage() {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen flex items-center justify-center bg-[#f7f8fb] text-xs text-[#748097]">
          Loading Eligibility Engine...
        </main>
      }
    >
      <EligibilityContent />
    </Suspense>
  );
}
