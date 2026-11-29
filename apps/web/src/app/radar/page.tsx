"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  addCorrigendum,
  createBid,
  createOpportunity,
  createProcurementSource,
  fetchMe,
  getStoredOrgId,
  getStoredToken,
  listOpportunities,
  listProcurementSources,
  OpportunityData,
  ProcurementSourceData,
  setStoredOrgId,
} from "@/lib/api";

export default function RadarPage() {
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  const [orgId, setOrgId] = useState<string | null>(null);
  const [sources, setSources] = useState<ProcurementSourceData[]>([]);
  const [opportunities, setOpportunities] = useState<OpportunityData[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  // Filters
  const [keyword, setKeyword] = useState("");
  const [filterCategory, setFilterCategory] = useState("");
  const [filterState, setFilterState] = useState("");
  const [filterStatus, setFilterStatus] = useState("");

  // Add source form
  const [sourceName, setSourceName] = useState("");
  const [portalUrl, setPortalUrl] = useState("");
  const [jurisdiction, setJurisdiction] = useState("Telangana");

  // Add opportunity form
  const [selectedSourceId, setSelectedSourceId] = useState("");
  const [extRef, setExtRef] = useState("");
  const [oppTitle, setOppTitle] = useState("");
  const [oppCategory, setOppCategory] = useState("Universities");
  const [authority, setAuthority] = useState("");
  const [oppUrl, setOppUrl] = useState("");
  const [oppValueInr, setOppValueInr] = useState("");
  const [oppDeadline, setOppDeadline] = useState("");

  // Inline corrigendum state per opportunity
  const [corrOpenId, setCorrOpenId] = useState<string | null>(null);
  const [corrTitle, setCorrTitle] = useState("");
  const [corrSummary, setCorrSummary] = useState("");
  const [corrDeadline, setCorrDeadline] = useState("");

  const loadRadar = useCallback(
    async (
      authToken: string,
      targetOrgId: string,
      filters?: { keyword?: string; category?: string; state?: string; tender_status?: string },
    ) => {
      const [srcList, oppList] = await Promise.all([
        listProcurementSources(authToken, targetOrgId),
        listOpportunities(authToken, targetOrgId, filters),
      ]);
      setSources(srcList);
      setOpportunities(oppList);
      if (srcList[0]) setSelectedSourceId((prev) => prev || srcList[0].id);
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
        if (active) await loadRadar(storedToken, active);
      } catch (err: unknown) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load radar");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void init();
    return () => {
      cancelled = true;
    };
  }, [loadRadar]);

  function currentFilters() {
    return {
      keyword,
      category: filterCategory,
      state: filterState,
      tender_status: filterStatus,
    };
  }

  async function handleAddSource(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !orgId) return;
    setError(null);
    setMessage(null);
    try {
      const src = await createProcurementSource(token, orgId, {
        name: sourceName,
        portal_url: portalUrl,
        jurisdiction,
        is_official: true,
      });
      setSourceName("");
      setPortalUrl("");
      setSelectedSourceId(src.id);
      await loadRadar(token, orgId, currentFilters());
      setMessage(`Registered official source "${src.name}".`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to add procurement source");
    }
  }

  async function handleAddOpportunity(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !orgId || !selectedSourceId) return;
    setError(null);
    setMessage(null);
    try {
      const opp = await createOpportunity(token, orgId, {
        source_id: selectedSourceId,
        external_reference: extRef,
        title: oppTitle,
        category: oppCategory,
        issuing_authority: authority,
        state: jurisdiction,
        original_url: oppUrl,
        estimated_value_inr: oppValueInr || undefined,
        submission_deadline: oppDeadline ? new Date(oppDeadline).toISOString() : undefined,
      });
      setExtRef("");
      setOppTitle("");
      setAuthority("");
      setOppUrl("");
      setOppValueInr("");
      setOppDeadline("");
      await loadRadar(token, orgId, currentFilters());
      setMessage(`Added verified opportunity "${opp.external_reference}".`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to ingest opportunity");
    }
  }

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !orgId) return;
    setError(null);
    try {
      const list = await listOpportunities(token, orgId, currentFilters());
      setOpportunities(list);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Search failed");
    }
  }

  async function handleAddCorrigendum(oppId: string, event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !orgId) return;
    setError(null);
    setMessage(null);
    try {
      await addCorrigendum(token, orgId, oppId, {
        title: corrTitle,
        summary: corrSummary,
        new_submission_deadline: corrDeadline ? new Date(corrDeadline).toISOString() : undefined,
      });
      setCorrOpenId(null);
      setCorrTitle("");
      setCorrSummary("");
      setCorrDeadline("");
      await loadRadar(token, orgId, currentFilters());
      setMessage("Corrigendum recorded and deadline updated.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to record corrigendum");
    }
  }

  async function handleStartBid(opp: OpportunityData) {
    if (!token || !orgId) return;
    setError(null);
    try {
      await createBid(token, orgId, {
        title: opp.title,
        opportunity_id: opp.id,
        decision: "pending",
        status: "under_review",
        submission_deadline: opp.submission_deadline ?? undefined,
        notes: `Linked from Opportunity Radar (${opp.external_reference})`,
      });
      router.push("/bids");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to create bid project");
    }
  }

  if (loading) {
    return (
      <main className="min-h-screen flex items-center justify-center bg-[#f7f8fb] text-xs text-[#748097]">
        Loading Opportunity Radar...
      </main>
    );
  }

  if (!token || !orgId) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6 bg-[#f7f8fb]">
        <div className="max-w-md w-full bg-white border border-[#e8ebf1] rounded-xl p-7 text-center">
          <h1 className="text-lg font-bold text-[#1b2943] mb-2">
            Opportunity Radar requires sign-in
          </h1>
          <p className="text-xs text-[#748097] mb-5">
            Sign in to track verified government and institutional education tenders.
          </p>
          <Link href="/login" className="primary-button inline-flex">
            Sign in
          </Link>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[#f7f8fb] p-6 md:p-10">
      <div className="max-w-5xl mx-auto space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-4 bg-white border border-[#e8ebf1] rounded-xl px-5 py-4">
          <div>
            <div className="text-[10px] font-bold tracking-widest text-[#929caf]">
              OPPORTUNITY RADAR · VERIFIED SOURCES ONLY
            </div>
            <h1 className="text-lg font-bold text-[#1b2943]">
              Institutional &amp; Education Tender Discovery
            </h1>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/" className="outline-button">
              Overview
            </Link>
            <Link href="/tenders" className="outline-button">
              Tender analyzer
            </Link>
            <Link href="/bids" className="outline-button">
              Bid workspace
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

        <section className="grid md:grid-cols-2 gap-4">
          <form
            onSubmit={handleAddSource}
            className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-3"
          >
            <h2 className="text-sm font-bold text-[#1b2943]">1. Register official portal source</h2>
            <input
              type="text"
              required
              value={sourceName}
              onChange={(e) => setSourceName(e.target.value)}
              placeholder="Portal name (e.g. Telangana eProcurement)"
              className="w-full h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <div className="flex gap-2">
              <input
                type="url"
                required
                value={portalUrl}
                onChange={(e) => setPortalUrl(e.target.value)}
                placeholder="https://tender.telangana.gov.in"
                className="flex-1 h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
              />
              <input
                type="text"
                value={jurisdiction}
                onChange={(e) => setJurisdiction(e.target.value)}
                placeholder="State"
                className="w-32 h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
              />
            </div>
            <button type="submit" className="outline-button h-9 cursor-pointer">
              Add official source
            </button>
            {sources.length > 0 && (
              <div className="pt-2 border-t border-[#e8ebf1] text-[11px] text-[#748097]">
                Registered sources: {sources.map((s) => s.name).join(", ")}
              </div>
            )}
          </form>

          <form
            onSubmit={handleAddOpportunity}
            className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-3"
          >
            <h2 className="text-sm font-bold text-[#1b2943]">2. Record verified opportunity</h2>
            <div className="grid grid-cols-2 gap-2">
              <select
                required
                value={selectedSourceId}
                onChange={(e) => setSelectedSourceId(e.target.value)}
                className="h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs bg-white"
              >
                <option value="">Select source...</option>
                {sources.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
              <input
                type="text"
                required
                value={extRef}
                onChange={(e) => setExtRef(e.target.value)}
                placeholder="Tender ref (e.g. TG/EDU/2026/01)"
                className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
              />
            </div>
            <input
              type="text"
              required
              value={oppTitle}
              onChange={(e) => setOppTitle(e.target.value)}
              placeholder="Tender title"
              className="w-full h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <div className="grid grid-cols-3 gap-2">
              <input
                type="text"
                required
                value={authority}
                onChange={(e) => setAuthority(e.target.value)}
                placeholder="Issuing authority"
                className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
              />
              <select
                value={oppCategory}
                onChange={(e) => setOppCategory(e.target.value)}
                className="h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs bg-white"
              >
                <option value="Universities">Universities</option>
                <option value="Higher education">Higher education</option>
                <option value="Technical education">Technical education</option>
                <option value="School education">School education</option>
                <option value="Government colleges">Government colleges</option>
                <option value="Research institutions">Research institutions</option>
                <option value="Institutional IT infrastructure">
                  Institutional IT infrastructure
                </option>
              </select>
              <input
                type="url"
                required
                value={oppUrl}
                onChange={(e) => setOppUrl(e.target.value)}
                placeholder="Official source URL"
                className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="number"
                min={0}
                value={oppValueInr}
                onChange={(e) => setOppValueInr(e.target.value)}
                placeholder="Estimated value INR (optional)"
                className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
              />
              <input
                type="datetime-local"
                title="Submission deadline"
                value={oppDeadline}
                onChange={(e) => setOppDeadline(e.target.value)}
                className="h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs"
              />
            </div>
            <button
              type="submit"
              disabled={!selectedSourceId}
              className="primary-button h-9 cursor-pointer disabled:opacity-60"
            >
              Add verified opportunity
            </button>
          </form>
        </section>

        <section className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-bold text-[#1b2943]">Live verified opportunities</h2>
            <form onSubmit={handleSearch} className="flex flex-wrap gap-2">
              <input
                type="text"
                value={keyword}
                onChange={(e) => setKeyword(e.target.value)}
                placeholder="Keyword or tender ref"
                className="h-8 px-3 rounded-lg border border-[#e8ebf1] text-xs w-44"
              />
              <input
                type="text"
                value={filterState}
                onChange={(e) => setFilterState(e.target.value)}
                placeholder="State"
                className="h-8 px-2.5 rounded-lg border border-[#e8ebf1] text-xs w-28"
              />
              <select
                value={filterCategory}
                onChange={(e) => setFilterCategory(e.target.value)}
                className="h-8 px-2 rounded-lg border border-[#e8ebf1] text-xs bg-white"
              >
                <option value="">All categories</option>
                <option value="Universities">Universities</option>
                <option value="Higher education">Higher education</option>
                <option value="Technical education">Technical education</option>
                <option value="School education">School education</option>
                <option value="Government colleges">Government colleges</option>
              </select>
              <select
                value={filterStatus}
                onChange={(e) => setFilterStatus(e.target.value)}
                className="h-8 px-2 rounded-lg border border-[#e8ebf1] text-xs bg-white"
              >
                <option value="">All statuses</option>
                <option value="live">Live</option>
                <option value="corrigendum_issued">Corrigendum issued</option>
                <option value="closed">Closed</option>
              </select>
              <button type="submit" className="outline-button h-8 cursor-pointer">
                Apply filters
              </button>
            </form>
          </div>

          {opportunities.length === 0 ? (
            <p className="text-xs text-[#748097]">
              No verified opportunities match your filters. Register an official portal source above
              to add one.
            </p>
          ) : (
            <div className="space-y-3">
              {opportunities.map((opp) => (
                <article
                  key={opp.id}
                  className="border border-[#e8ebf1] rounded-lg px-4 py-3 text-xs space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="text-[10px] font-bold text-[#929caf]">
                        {opp.external_reference} · {opp.tender_status.toUpperCase()}
                      </div>
                      <div className="font-semibold text-[#1b2943] mt-0.5">{opp.title}</div>
                      <div className="text-[#748097]">
                        {opp.issuing_authority} · {opp.category}
                        {opp.state ? ` · ${opp.state}` : ""}
                        {opp.estimated_value_inr
                          ? ` · ₹${Number(opp.estimated_value_inr).toLocaleString("en-IN")}`
                          : ""}
                        {opp.submission_deadline
                          ? ` · Due ${new Date(opp.submission_deadline).toLocaleString("en-IN")}`
                          : ""}
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <a
                        href={opp.original_url}
                        target="_blank"
                        rel="noreferrer"
                        className="outline-button h-8"
                      >
                        Official source
                      </a>
                      <button
                        type="button"
                        onClick={() =>
                          setCorrOpenId((prev) => (prev === opp.id ? null : opp.id))
                        }
                        className="outline-button h-8 cursor-pointer"
                      >
                        Add corrigendum
                      </button>
                      <button
                        type="button"
                        onClick={() => handleStartBid(opp)}
                        className="primary-button h-8 cursor-pointer"
                      >
                        Start bid
                      </button>
                    </div>
                  </div>

                  {opp.corrigenda.length > 0 && (
                    <div className="bg-[#fffaf0] border border-[#f5e3be] rounded p-2.5 text-[11px] space-y-1">
                      <strong>Corrigenda ({opp.corrigenda.length}):</strong>
                      {opp.corrigenda.map((c) => (
                        <div key={c.id}>
                          <strong>{c.title}:</strong> {c.summary}
                        </div>
                      ))}
                    </div>
                  )}

                  {corrOpenId === opp.id && (
                    <form
                      onSubmit={(e) => handleAddCorrigendum(opp.id, e)}
                      className="grid md:grid-cols-4 gap-2 pt-2 border-t border-[#e8ebf1]"
                    >
                      <input
                        type="text"
                        required
                        value={corrTitle}
                        onChange={(e) => setCorrTitle(e.target.value)}
                        placeholder="Corrigendum title"
                        className="h-8 px-2.5 rounded border border-[#e8ebf1]"
                      />
                      <input
                        type="text"
                        required
                        value={corrSummary}
                        onChange={(e) => setCorrSummary(e.target.value)}
                        placeholder="Amendment summary"
                        className="h-8 px-2.5 rounded border border-[#e8ebf1]"
                      />
                      <input
                        type="datetime-local"
                        title="New submission deadline"
                        value={corrDeadline}
                        onChange={(e) => setCorrDeadline(e.target.value)}
                        className="h-8 px-2 rounded border border-[#e8ebf1]"
                      />
                      <button type="submit" className="primary-button h-8 justify-center cursor-pointer">
                        Save corrigendum
                      </button>
                    </form>
                  )}
                </article>
              ))}
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
