"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  deleteTender,
  downloadAuthorizedFile,
  fetchMe,
  getStoredOrgId,
  getStoredToken,
  getTenderDetail,
  listTenders,
  setStoredOrgId,
  TenderDocumentDetail,
  TenderDocumentSummary,
  updateRequirementReview,
  uploadTenderPdf,
} from "@/lib/api";

export default function TendersPage() {
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  const [orgId, setOrgId] = useState<string | null>(null);
  const [tenders, setTenders] = useState<TenderDocumentSummary[]>([]);
  const [selectedTender, setSelectedTender] = useState<TenderDocumentDetail | null>(null);
  const [activeTab, setActiveTab] = useState<"requirements" | "pages">("requirements");
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const [titleInput, setTitleInput] = useState("");
  const [sourceUrlInput, setSourceUrlInput] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const loadTenders = useCallback(async (authToken: string, targetOrgId: string) => {
    const list = await listTenders(authToken, targetOrgId);
    setTenders(list);
    if (list[0]) {
      const detail = await getTenderDetail(authToken, targetOrgId, list[0].id);
      setSelectedTender(detail);
    } else {
      setSelectedTender(null);
    }
  }, []);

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
          await loadTenders(storedToken, active);
        }
      } catch (err: unknown) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load tenders");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void init();
    return () => {
      cancelled = true;
    };
  }, [loadTenders]);

  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !orgId || !selectedFile) return;
    setError(null);
    setMessage(null);
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", selectedFile);
      if (titleInput.trim()) formData.append("title", titleInput.trim());
      if (sourceUrlInput.trim()) formData.append("original_source_url", sourceUrlInput.trim());

      const uploaded = await uploadTenderPdf(token, orgId, formData);
      setTitleInput("");
      setSourceUrlInput("");
      setSelectedFile(null);
      setSelectedTender(uploaded);
      const list = await listTenders(token, orgId);
      setTenders(list);
      setMessage(
        uploaded.ocr_required
          ? `Uploaded "${uploaded.original_filename}" — flagged for OCR (scanned PDF detected).`
          : `Extracted ${uploaded.requirements.length} requirements across ${uploaded.page_count} pages.`,
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to upload tender PDF");
    } finally {
      setUploading(false);
    }
  }

  async function handleSelectTender(tenderId: string) {
    if (!token || !orgId) return;
    setError(null);
    try {
      const detail = await getTenderDetail(token, orgId, tenderId);
      setSelectedTender(detail);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load tender detail");
    }
  }

  async function handleDownloadOriginal() {
    if (!token || !orgId || !selectedTender) return;
    setError(null);
    try {
      await downloadAuthorizedFile(
        token,
        `/organizations/${orgId}/tenders/${selectedTender.id}/download`,
        selectedTender.original_filename,
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to download PDF");
    }
  }

  async function handleDeleteTender(tenderId: string) {
    if (!token || !orgId) return;
    setError(null);
    setMessage(null);
    try {
      await deleteTender(token, orgId, tenderId);
      await loadTenders(token, orgId);
      setMessage("Tender document deleted.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to delete tender");
    }
  }

  async function handleReview(
    requirementId: string,
    reviewStatus: "confirmed" | "rejected" | "pending_review",
  ) {
    if (!token || !orgId || !selectedTender) return;
    setError(null);
    try {
      const updated = await updateRequirementReview(
        token,
        orgId,
        selectedTender.id,
        requirementId,
        reviewStatus,
      );
      setSelectedTender({
        ...selectedTender,
        requirements: selectedTender.requirements.map((r) =>
          r.id === requirementId ? updated : r,
        ),
      });
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update review status");
    }
  }

  if (loading) {
    return (
      <main className="min-h-screen flex items-center justify-center bg-[#f7f8fb] text-xs text-[#748097]">
        Loading Tender Analyzer...
      </main>
    );
  }

  if (!token || !orgId) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6 bg-[#f7f8fb]">
        <div className="max-w-md w-full bg-white border border-[#e8ebf1] rounded-xl p-7 text-center">
          <h1 className="text-lg font-bold text-[#1b2943] mb-2">Tender Analyzer requires sign-in</h1>
          <p className="text-xs text-[#748097] mb-5">
            Sign in and select an organization to upload tender PDFs and inspect extracted clauses.
          </p>
          <div className="flex items-center justify-center gap-3">
            <Link href="/login" className="primary-button">
              Sign in
            </Link>
            <Link href="/team" className="outline-button">
              Team &amp; organizations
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
              TENDER ANALYZER · EVIDENCE-FIRST EXTRACTION
            </div>
            <h1 className="text-lg font-bold text-[#1b2943]">
              Tender Document Upload &amp; Requirement Extraction
            </h1>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/" className="outline-button">
              Overview
            </Link>
            <Link href="/company-dna" className="outline-button">
              Company DNA
            </Link>
            <Link href="/eligibility" className="outline-button">
              Eligibility report
            </Link>
          </div>
        </header>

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

        <section className="bg-white border border-[#e8ebf1] rounded-xl p-5">
          <h2 className="text-sm font-bold text-[#1b2943] mb-3">Upload tender PDF (max 20 MB)</h2>
          <form onSubmit={handleUpload} className="grid md:grid-cols-4 gap-3 items-center">
            <input
              type="text"
              value={titleInput}
              onChange={(e) => setTitleInput(e.target.value)}
              placeholder="Tender title (optional)"
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <input
              type="url"
              value={sourceUrlInput}
              onChange={(e) => setSourceUrlInput(e.target.value)}
              placeholder="Original portal URL (optional)"
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <input
              type="file"
              accept="application/pdf,.pdf"
              required
              onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              className="text-xs text-[#748097]"
            />
            <button
              type="submit"
              disabled={uploading || !selectedFile}
              className="primary-button h-9 justify-center cursor-pointer disabled:opacity-60"
            >
              {uploading ? "Extracting..." : "Upload & analyze"}
            </button>
          </form>
        </section>

        <section className="grid md:grid-cols-3 gap-4">
          <div className="bg-white border border-[#e8ebf1] rounded-xl p-4 space-y-2">
            <h2 className="text-sm font-bold text-[#1b2943] mb-2">Uploaded tenders</h2>
            {tenders.length === 0 ? (
              <p className="text-xs text-[#748097]">No tender PDFs uploaded yet.</p>
            ) : (
              tenders.map((t) => (
                <button
                  key={t.id}
                  onClick={() => handleSelectTender(t.id)}
                  className={`w-full text-left p-3 rounded-lg border text-xs cursor-pointer ${
                    selectedTender?.id === t.id
                      ? "border-[#6558d3] bg-[#f0efff]"
                      : "border-[#e8ebf1] hover:bg-[#f7f8fb]"
                  }`}
                >
                  <div className="font-semibold text-[#1b2943] truncate">
                    {t.title || t.original_filename}
                  </div>
                  <div className="text-[11px] text-[#748097] mt-1 flex justify-between">
                    <span>{t.page_count} pages</span>
                    <span>
                      {t.ocr_required ? "OCR required" : `${t.requirements_count} clauses`}
                    </span>
                  </div>
                </button>
              ))
            )}
          </div>

          <div className="md:col-span-2 bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-4">
            {!selectedTender ? (
              <p className="text-xs text-[#748097]">
                Select a tender to inspect extracted requirements.
              </p>
            ) : (
              <>
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e8ebf1] pb-3">
                  <div>
                    <h2 className="text-sm font-bold text-[#1b2943]">
                      {selectedTender.title || selectedTender.original_filename}
                    </h2>
                    <div className="text-[11px] text-[#748097]">
                      Status: <strong>{selectedTender.extraction_status}</strong> ·{" "}
                      {selectedTender.page_count} pages · SHA-256{" "}
                      {selectedTender.file_hash.slice(0, 12)}…
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={handleDownloadOriginal}
                      className="outline-button h-8 cursor-pointer"
                    >
                      Download PDF
                    </button>
                    {!selectedTender.ocr_required && (
                      <button
                        type="button"
                        onClick={() => router.push(`/eligibility?tenderId=${selectedTender.id}`)}
                        className="primary-button h-8 cursor-pointer"
                      >
                        Evaluate eligibility
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => handleDeleteTender(selectedTender.id)}
                      className="outline-button h-8 text-red-700 cursor-pointer"
                    >
                      Delete
                    </button>
                  </div>
                </div>

                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setActiveTab("requirements")}
                    className={`h-8 px-3 rounded-lg text-xs border cursor-pointer ${
                      activeTab === "requirements"
                        ? "border-[#6558d3] bg-[#f0efff] text-[#5549bc] font-semibold"
                        : "border-[#e8ebf1] text-[#748097]"
                    }`}
                  >
                    Extracted Requirements ({selectedTender.requirements.length})
                  </button>
                  <button
                    type="button"
                    onClick={() => setActiveTab("pages")}
                    className={`h-8 px-3 rounded-lg text-xs border cursor-pointer ${
                      activeTab === "pages"
                        ? "border-[#6558d3] bg-[#f0efff] text-[#5549bc] font-semibold"
                        : "border-[#e8ebf1] text-[#748097]"
                    }`}
                  >
                    Page Text ({selectedTender.pages.length})
                  </button>
                </div>

                {activeTab === "pages" ? (
                  <div className="space-y-3 max-h-[500px] overflow-y-auto">
                    {selectedTender.pages.map((page) => (
                      <div
                        key={page.id}
                        className="border border-[#e8ebf1] rounded-lg p-3 text-xs space-y-1.5"
                      >
                        <div className="flex justify-between text-[11px] text-[#748097]">
                          <strong>Page {page.page_number}</strong>
                          <span>
                            {page.char_count} chars
                            {page.is_scanned_candidate ? " · Scanned candidate" : ""}
                          </span>
                        </div>
                        <pre className="whitespace-pre-wrap font-mono text-[11px] text-[#39445a] bg-[#f7f8fb] p-2.5 rounded">
                          {page.text_content || "(No extractable text on this page)"}
                        </pre>
                      </div>
                    ))}
                  </div>
                ) : selectedTender.ocr_required ? (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
                    This PDF appears to be scanned or has insufficient extractable text. It has
                    been flagged as <strong>ocr_required</strong>—no requirements were guessed.
                  </div>
                ) : selectedTender.requirements.length === 0 ? (
                  <p className="text-xs text-[#748097]">
                    No structured requirement clauses matched in this document.
                  </p>
                ) : (
                  <div className="space-y-3">
                    {selectedTender.requirements.map((req) => (
                      <article
                        key={req.id}
                        className="border border-[#e8ebf1] rounded-lg p-3.5 text-xs space-y-2"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="px-2 py-0.5 rounded bg-[#f0efff] text-[#5549bc] text-[10px] font-bold uppercase">
                              {req.category}
                            </span>
                            <strong className="text-[#1b2943]">{req.title}</strong>
                          </div>
                          <span className="text-[10px] text-[#748097]">
                            Page {req.page_number} · Confidence{" "}
                            {Math.round(req.extraction_confidence * 100)}%
                          </span>
                        </div>
                        <p className="text-[#39445a] bg-[#f7f8fb] rounded p-2 font-mono text-[11px]">
                          &ldquo;{req.source_excerpt}&rdquo;
                        </p>
                        <div className="flex items-center justify-between">
                          <span className="text-[10px] uppercase font-semibold text-[#748097]">
                            Review: {req.review_status}
                          </span>
                          <div className="flex gap-2">
                            <button
                              onClick={() => handleReview(req.id, "confirmed")}
                              className="outline-button h-7 px-2.5 text-[10px] cursor-pointer"
                            >
                              Confirm
                            </button>
                            <button
                              onClick={() => handleReview(req.id, "rejected")}
                              className="outline-button h-7 px-2.5 text-[10px] cursor-pointer"
                            >
                              Reject
                            </button>
                            <button
                              onClick={() => handleReview(req.id, "pending_review")}
                              className="outline-button h-7 px-2.5 text-[10px] cursor-pointer"
                            >
                              Reset
                            </button>
                          </div>
                        </div>
                      </article>
                    ))}
                  </div>
                )}
              </>
            )}
          </div>
        </section>
      </div>
    </main>
  );
}
