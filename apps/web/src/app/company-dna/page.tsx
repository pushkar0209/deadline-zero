"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  addCompanyCertification,
  addCompanyFinancial,
  addCompanyProject,
  addCompanyService,
  CompanyDnaResponse,
  deleteCompanyDnaItem,
  fetchCompanyDna,
  fetchMe,
  getStoredOrgId,
  getStoredToken,
  MembershipSummary,
  setStoredOrgId,
  updateCompanyDnaEvidenceStatus,
  upsertCompanyProfile,
} from "@/lib/api";

const SERVICE_CATEGORIES = [
  "Campus ERP",
  "LMS",
  "Smart classrooms",
  "Digital libraries",
  "Cloud infrastructure",
  "Cybersecurity",
  "Networking",
  "Software development",
  "AI/ML",
  "Institutional automation",
];

const CERTIFICATION_TYPES = [
  "ISO 9001",
  "ISO 27001",
  "OEM Authorization",
  "GST Certificate",
  "PAN",
  "Company Registration",
  "Other",
];

export default function CompanyDnaPage() {
  const [token, setToken] = useState<string | null>(null);
  const [memberships, setMemberships] = useState<MembershipSummary[]>([]);
  const [orgId, setOrgId] = useState<string | null>(null);
  const [dna, setDna] = useState<CompanyDnaResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  // Profile form
  const [registeredName, setRegisteredName] = useState("");
  const [website, setWebsite] = useState("");
  const [registrationNumber, setRegistrationNumber] = useState("");
  const [gstin, setGstin] = useState("");
  const [pan, setPan] = useState("");
  const [incorporationYear, setIncorporationYear] = useState("");
  const [employeeStrength, setEmployeeStrength] = useState("");
  const [companySize, setCompanySize] = useState("11-50");
  const [registeredOffice, setRegisteredOffice] = useState("");

  // Service form
  const [serviceCategory, setServiceCategory] = useState(SERVICE_CATEGORIES[0]);
  const [serviceYears, setServiceYears] = useState("");
  const [serviceDescription, setServiceDescription] = useState("");

  // Financial form
  const [financialYear, setFinancialYear] = useState("2025-26");
  const [turnoverInr, setTurnoverInr] = useState("");
  const [netWorthInr, setNetWorthInr] = useState("");
  const [auditedAvailable, setAuditedAvailable] = useState(true);

  // Project form
  const [projectTitle, setProjectTitle] = useState("");
  const [clientName, setClientName] = useState("");
  const [clientCategory, setClientCategory] = useState("university");
  const [contractValue, setContractValue] = useState("");
  const [durationMonths, setDurationMonths] = useState("");
  const [technologiesUsed, setTechnologiesUsed] = useState("");
  const [scopeOfWork, setScopeOfWork] = useState("");
  const [completionStatus, setCompletionStatus] = useState("completed");
  const [hasWorkOrder, setHasWorkOrder] = useState(true);
  const [hasCompletionCert, setHasCompletionCert] = useState(true);

  // Certification form
  const [certType, setCertType] = useState(CERTIFICATION_TYPES[0]);
  const [certIssuer, setCertIssuer] = useState("");
  const [certNumber, setCertNumber] = useState("");
  const [certIssuedDate, setCertIssuedDate] = useState("");
  const [certExpiryDate, setCertExpiryDate] = useState("");

  const loadDna = useCallback(async (authToken: string, targetOrgId: string) => {
    const data = await fetchCompanyDna(authToken, targetOrgId);
    setDna(data);
    if (data.profile) {
      setRegisteredName(data.profile.registered_name);
      setWebsite(data.profile.website ?? "");
      setRegistrationNumber(data.profile.registration_number ?? "");
      setGstin(data.profile.gstin ?? "");
      setPan(data.profile.pan ?? "");
      setIncorporationYear(data.profile.incorporation_year?.toString() ?? "");
      setEmployeeStrength(data.profile.employee_strength?.toString() ?? "");
      setCompanySize(data.profile.company_size ?? "11-50");
      setRegisteredOffice(data.profile.registered_office ?? "");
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
        setMemberships(me.memberships);

        const preferred = getStoredOrgId();
        const active =
          me.memberships.find((m) => m.organization_id === preferred)?.organization_id ??
          me.memberships[0]?.organization_id ??
          null;

        setOrgId(active);
        setStoredOrgId(active);
        if (active) {
          await loadDna(storedToken, active);
        }
      } catch (err: unknown) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load Company DNA");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void init();
    return () => {
      cancelled = true;
    };
  }, [loadDna]);

  const activeOrg = memberships.find((m) => m.organization_id === orgId);
  const canVerify = activeOrg?.role === "owner" || activeOrg?.role === "admin";
  const canEdit = activeOrg?.role !== "viewer";

  async function handleSaveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !orgId) return;
    setError(null);
    setMessage(null);
    try {
      await upsertCompanyProfile(token, orgId, {
        registered_name: registeredName,
        website: website || undefined,
        registration_number: registrationNumber || undefined,
        gstin: gstin || undefined,
        pan: pan || undefined,
        incorporation_year: incorporationYear ? Number(incorporationYear) : undefined,
        employee_strength: employeeStrength ? Number(employeeStrength) : undefined,
        company_size: companySize || undefined,
        registered_office: registeredOffice || undefined,
      });
      await loadDna(token, orgId);
      setMessage("Company profile saved.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save profile");
    }
  }

  async function handleAddService(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !orgId) return;
    setError(null);
    setMessage(null);
    try {
      await addCompanyService(token, orgId, {
        category: serviceCategory,
        experience_years: serviceYears ? Number(serviceYears) : undefined,
        description: serviceDescription || undefined,
      });
      setServiceYears("");
      setServiceDescription("");
      await loadDna(token, orgId);
      setMessage(`Added capability "${serviceCategory}".`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to add capability");
    }
  }

  async function handleAddFinancial(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !orgId) return;
    setError(null);
    setMessage(null);
    try {
      await addCompanyFinancial(token, orgId, {
        financial_year: financialYear,
        annual_turnover_inr: turnoverInr,
        net_worth_inr: netWorthInr || undefined,
        audited_statement_available: auditedAvailable,
      });
      setTurnoverInr("");
      setNetWorthInr("");
      await loadDna(token, orgId);
      setMessage(`Added financial record for ${financialYear}.`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to add financial record");
    }
  }

  async function handleAddProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !orgId) return;
    setError(null);
    setMessage(null);
    try {
      await addCompanyProject(token, orgId, {
        title: projectTitle,
        client_name: clientName,
        client_category: clientCategory,
        contract_value_inr: contractValue || undefined,
        duration_months: durationMonths ? Number(durationMonths) : undefined,
        technologies_used: technologiesUsed || undefined,
        scope_of_work: scopeOfWork || undefined,
        completion_status: completionStatus,
        has_work_order: hasWorkOrder,
        has_completion_certificate: hasCompletionCert,
      });
      setProjectTitle("");
      setClientName("");
      setContractValue("");
      setDurationMonths("");
      setTechnologiesUsed("");
      setScopeOfWork("");
      await loadDna(token, orgId);
      setMessage("Added project experience.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to add project");
    }
  }

  async function handleAddCertification(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !orgId) return;
    setError(null);
    setMessage(null);
    try {
      await addCompanyCertification(token, orgId, {
        certification_type: certType,
        issuer: certIssuer || undefined,
        certificate_number: certNumber || undefined,
        issued_date: certIssuedDate || undefined,
        expiry_date: certExpiryDate || undefined,
      });
      setCertIssuer("");
      setCertNumber("");
      setCertIssuedDate("");
      setCertExpiryDate("");
      await loadDna(token, orgId);
      setMessage(`Added certification "${certType}".`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to add certification");
    }
  }

  async function handleDeleteItem(
    section: "services" | "financials" | "projects" | "certifications",
    itemId: string,
  ) {
    if (!token || !orgId) return;
    setError(null);
    setMessage(null);
    try {
      await deleteCompanyDnaItem(token, orgId, section, itemId);
      await loadDna(token, orgId);
      setMessage("Removed entry from Company DNA.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to delete entry");
    }
  }

  async function handleToggleEvidence(
    section: "services" | "financials" | "projects" | "certifications",
    itemId: string,
    currentStatus: string,
  ) {
    if (!token || !orgId) return;
    setError(null);
    setMessage(null);
    const next = currentStatus === "verified" ? "self_declared" : "verified";
    try {
      await updateCompanyDnaEvidenceStatus(token, orgId, section, itemId, next);
      await loadDna(token, orgId);
      setMessage(`Marked item as ${next}.`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update verification status");
    }
  }

  if (loading) {
    return (
      <main className="min-h-screen flex items-center justify-center bg-[#f7f8fb] text-xs text-[#748097]">
        Loading Company DNA...
      </main>
    );
  }

  if (!token || !orgId) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6 bg-[#f7f8fb]">
        <div className="max-w-md w-full bg-white border border-[#e8ebf1] rounded-xl p-7 text-center">
          <h1 className="text-lg font-bold text-[#1b2943] mb-2">Company DNA requires sign-in</h1>
          <p className="text-xs text-[#748097] mb-5">
            Sign in and select an organization to build your evidence-backed vendor profile.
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
      <div className="max-w-5xl mx-auto space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-4 bg-white border border-[#e8ebf1] rounded-xl px-5 py-4">
          <div>
            <div className="text-[10px] font-bold tracking-widest text-[#929caf]">
              COMPANY DNA · {activeOrg?.organization_name.toUpperCase()} ({activeOrg?.role})
            </div>
            <h1 className="text-lg font-bold text-[#1b2943]">
              Vendor Capability &amp; Evidence Profile
            </h1>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/" className="outline-button">
              Overview
            </Link>
            <Link href="/tenders" className="outline-button">
              Tender analyzer
            </Link>
            <Link href="/team" className="outline-button">
              Team &amp; roles
            </Link>
          </div>
        </header>

        {dna && (
          <section className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div className="bg-white border border-[#e8ebf1] rounded-xl p-4">
              <div className="text-[10px] font-bold text-[#929caf]">PROFILE COMPLETENESS</div>
              <div className="text-2xl font-bold text-[#1b2943] mt-1">
                {dna.summary.completeness_percent}%
              </div>
            </div>
            <div className="bg-white border border-[#e8ebf1] rounded-xl p-4">
              <div className="text-[10px] font-bold text-[#929caf]">AVG ANNUAL TURNOVER</div>
              <div className="text-lg font-bold text-[#1b2943] mt-1">
                {dna.summary.average_annual_turnover_inr
                  ? `₹${Number(dna.summary.average_annual_turnover_inr).toLocaleString("en-IN")}`
                  : "Not recorded"}
              </div>
            </div>
            <div className="bg-white border border-[#e8ebf1] rounded-xl p-4">
              <div className="text-[10px] font-bold text-[#929caf]">VERIFIED EVIDENCE</div>
              <div className="text-2xl font-bold text-[#178b69] mt-1">
                {dna.summary.verified_items_count}
              </div>
            </div>
            <div className="bg-white border border-[#e8ebf1] rounded-xl p-4">
              <div className="text-[10px] font-bold text-[#929caf]">SELF-DECLARED CLAIMS</div>
              <div className="text-2xl font-bold text-[#b7791f] mt-1">
                {dna.summary.self_declared_items_count}
              </div>
            </div>
          </section>
        )}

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
          <h2 className="text-sm font-bold text-[#1b2943] mb-4">1. Company information</h2>
          <form onSubmit={handleSaveProfile} className="grid md:grid-cols-3 gap-3">
            <input
              type="text"
              required
              disabled={!canEdit}
              value={registeredName}
              onChange={(e) => setRegisteredName(e.target.value)}
              placeholder="Registered company name"
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <input
              type="url"
              disabled={!canEdit}
              value={website}
              onChange={(e) => setWebsite(e.target.value)}
              placeholder="Website (https://...)"
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <input
              type="text"
              disabled={!canEdit}
              value={registrationNumber}
              onChange={(e) => setRegistrationNumber(e.target.value)}
              placeholder="CIN / Registration number"
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <input
              type="text"
              disabled={!canEdit}
              value={gstin}
              onChange={(e) => setGstin(e.target.value)}
              placeholder="GSTIN (e.g. 36AABCD1234E1Z5)"
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <input
              type="text"
              disabled={!canEdit}
              value={pan}
              onChange={(e) => setPan(e.target.value)}
              placeholder="PAN"
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <input
              type="number"
              disabled={!canEdit}
              value={incorporationYear}
              onChange={(e) => setIncorporationYear(e.target.value)}
              placeholder="Incorporation year"
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <input
              type="number"
              disabled={!canEdit}
              value={employeeStrength}
              onChange={(e) => setEmployeeStrength(e.target.value)}
              placeholder="Employee strength"
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <select
              disabled={!canEdit}
              value={companySize}
              onChange={(e) => setCompanySize(e.target.value)}
              className="h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs bg-white"
            >
              <option value="1-10">1-10 employees</option>
              <option value="11-50">11-50 employees</option>
              <option value="51-200">51-200 employees</option>
              <option value="201+">201+ employees</option>
            </select>
            <input
              type="text"
              disabled={!canEdit}
              value={registeredOffice}
              onChange={(e) => setRegisteredOffice(e.target.value)}
              placeholder="Registered office address"
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            {canEdit && (
              <div className="md:col-span-3">
                <button type="submit" className="primary-button h-9 cursor-pointer">
                  Save company profile
                </button>
              </div>
            )}
          </form>
        </section>

        <section className="grid md:grid-cols-2 gap-4">
          <div className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-4">
            <h2 className="text-sm font-bold text-[#1b2943]">2. Technical capabilities</h2>
            {canEdit && (
              <form onSubmit={handleAddService} className="space-y-2">
                <div className="flex gap-2">
                  <select
                    value={serviceCategory}
                    onChange={(e) => setServiceCategory(e.target.value)}
                    className="flex-1 h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs bg-white"
                  >
                    {SERVICE_CATEGORIES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min={0}
                    value={serviceYears}
                    onChange={(e) => setServiceYears(e.target.value)}
                    placeholder="Years"
                    className="w-20 h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                </div>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={serviceDescription}
                    onChange={(e) => setServiceDescription(e.target.value)}
                    placeholder="Capability notes / stack (optional)"
                    className="flex-1 h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                  <button type="submit" className="primary-button h-9 cursor-pointer">
                    Add
                  </button>
                </div>
              </form>
            )}
            <div className="space-y-2 text-xs">
              {dna?.services.map((s) => (
                <div
                  key={s.id}
                  className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg border border-[#e8ebf1]"
                >
                  <div>
                    <strong>{s.category}</strong>
                    {s.experience_years !== null ? ` · ${s.experience_years} yrs` : ""}
                    {s.description && <div className="text-[11px] text-[#748097]">{s.description}</div>}
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] uppercase text-[#748097]">{s.evidence_status}</span>
                    {canVerify && (
                      <button
                        type="button"
                        onClick={() => handleToggleEvidence("services", s.id, s.evidence_status)}
                        className="outline-button h-7 px-2 text-[10px] cursor-pointer"
                      >
                        {s.evidence_status === "verified" ? "Unverify" : "Verify"}
                      </button>
                    )}
                    {canEdit && (
                      <button
                        type="button"
                        onClick={() => handleDeleteItem("services", s.id)}
                        className="outline-button h-7 px-2 text-[10px] text-red-700 cursor-pointer"
                      >
                        Delete
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-4">
            <h2 className="text-sm font-bold text-[#1b2943]">3. Financial profile</h2>
            {canEdit && (
              <form onSubmit={handleAddFinancial} className="space-y-2">
                <div className="flex gap-2">
                  <input
                    type="text"
                    required
                    value={financialYear}
                    onChange={(e) => setFinancialYear(e.target.value)}
                    placeholder="FY (e.g. 2025-26)"
                    className="w-28 h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                  <input
                    type="number"
                    required
                    min={0}
                    value={turnoverInr}
                    onChange={(e) => setTurnoverInr(e.target.value)}
                    placeholder="Annual turnover (INR)"
                    className="flex-1 h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                  <input
                    type="number"
                    value={netWorthInr}
                    onChange={(e) => setNetWorthInr(e.target.value)}
                    placeholder="Net worth (optional)"
                    className="w-36 h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                </div>
                <div className="flex items-center justify-between">
                  <label className="flex items-center gap-1.5 text-xs text-[#748097]">
                    <input
                      type="checkbox"
                      checked={auditedAvailable}
                      onChange={(e) => setAuditedAvailable(e.target.checked)}
                    />
                    Audited financial statement available
                  </label>
                  <button type="submit" className="primary-button h-9 cursor-pointer">
                    Add
                  </button>
                </div>
              </form>
            )}
            <div className="space-y-2 text-xs">
              {dna?.financials.map((f) => (
                <div
                  key={f.id}
                  className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg border border-[#e8ebf1]"
                >
                  <div>
                    <strong>{f.financial_year}</strong> · ₹
                    {Number(f.annual_turnover_inr).toLocaleString("en-IN")}
                    <div className="text-[11px] text-[#748097]">
                      {f.audited_statement_available ? "Audited" : "Unaudited"} · {f.evidence_status}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {canVerify && (
                      <button
                        type="button"
                        onClick={() => handleToggleEvidence("financials", f.id, f.evidence_status)}
                        className="outline-button h-7 px-2 text-[10px] cursor-pointer"
                      >
                        {f.evidence_status === "verified" ? "Unverify" : "Verify"}
                      </button>
                    )}
                    {canEdit && (
                      <button
                        type="button"
                        onClick={() => handleDeleteItem("financials", f.id)}
                        className="outline-button h-7 px-2 text-[10px] text-red-700 cursor-pointer"
                      >
                        Delete
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="grid md:grid-cols-2 gap-4">
          <div className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-4">
            <h2 className="text-sm font-bold text-[#1b2943]">4. Project experience</h2>
            {canEdit && (
              <form onSubmit={handleAddProject} className="space-y-2">
                <input
                  type="text"
                  required
                  value={projectTitle}
                  onChange={(e) => setProjectTitle(e.target.value)}
                  placeholder="Project title"
                  className="w-full h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
                />
                <div className="flex gap-2">
                  <input
                    type="text"
                    required
                    value={clientName}
                    onChange={(e) => setClientName(e.target.value)}
                    placeholder="Client / institution"
                    className="flex-1 h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                  <select
                    value={clientCategory}
                    onChange={(e) => setClientCategory(e.target.value)}
                    className="h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs bg-white"
                  >
                    <option value="university">University</option>
                    <option value="government">Government</option>
                    <option value="college">College</option>
                    <option value="school">School</option>
                    <option value="research_institute">Research Institute</option>
                    <option value="enterprise">Enterprise</option>
                  </select>
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <input
                    type="number"
                    min={0}
                    value={contractValue}
                    onChange={(e) => setContractValue(e.target.value)}
                    placeholder="Value (INR)"
                    className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                  <input
                    type="number"
                    min={1}
                    value={durationMonths}
                    onChange={(e) => setDurationMonths(e.target.value)}
                    placeholder="Months"
                    className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                  <select
                    value={completionStatus}
                    onChange={(e) => setCompletionStatus(e.target.value)}
                    className="h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs bg-white"
                  >
                    <option value="completed">Completed</option>
                    <option value="ongoing">Ongoing</option>
                  </select>
                </div>
                <input
                  type="text"
                  value={technologiesUsed}
                  onChange={(e) => setTechnologiesUsed(e.target.value)}
                  placeholder="Technologies used (e.g. Python, PostgreSQL, Next.js)"
                  className="w-full h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
                />
                <input
                  type="text"
                  value={scopeOfWork}
                  onChange={(e) => setScopeOfWork(e.target.value)}
                  placeholder="Scope of work summary (optional)"
                  className="w-full h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
                />
                <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-[#748097]">
                  <div className="flex gap-3">
                    <label className="flex items-center gap-1">
                      <input
                        type="checkbox"
                        checked={hasWorkOrder}
                        onChange={(e) => setHasWorkOrder(e.target.checked)}
                      />
                      Work order
                    </label>
                    <label className="flex items-center gap-1">
                      <input
                        type="checkbox"
                        checked={hasCompletionCert}
                        onChange={(e) => setHasCompletionCert(e.target.checked)}
                      />
                      Completion cert
                    </label>
                  </div>
                  <button type="submit" className="primary-button h-9 cursor-pointer">
                    Add
                  </button>
                </div>
              </form>
            )}
            <div className="space-y-2 text-xs">
              {dna?.projects.map((p) => (
                <div
                  key={p.id}
                  className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg border border-[#e8ebf1]"
                >
                  <div>
                    <strong>{p.title}</strong>
                    <div className="text-[#748097]">
                      {p.client_name} ({p.client_category}) · {p.completion_status} ·{" "}
                      {p.evidence_status}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {canVerify && (
                      <button
                        type="button"
                        onClick={() => handleToggleEvidence("projects", p.id, p.evidence_status)}
                        className="outline-button h-7 px-2 text-[10px] cursor-pointer"
                      >
                        {p.evidence_status === "verified" ? "Unverify" : "Verify"}
                      </button>
                    )}
                    {canEdit && (
                      <button
                        type="button"
                        onClick={() => handleDeleteItem("projects", p.id)}
                        className="outline-button h-7 px-2 text-[10px] text-red-700 cursor-pointer"
                      >
                        Delete
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-4">
            <h2 className="text-sm font-bold text-[#1b2943]">5. Certifications &amp; credentials</h2>
            {canEdit && (
              <form onSubmit={handleAddCertification} className="space-y-2">
                <div className="flex gap-2">
                  <select
                    value={certType}
                    onChange={(e) => setCertType(e.target.value)}
                    className="flex-1 h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs bg-white"
                  >
                    {CERTIFICATION_TYPES.map((ct) => (
                      <option key={ct} value={ct}>
                        {ct}
                      </option>
                    ))}
                  </select>
                  <input
                    type="text"
                    value={certIssuer}
                    onChange={(e) => setCertIssuer(e.target.value)}
                    placeholder="Issuer"
                    className="flex-1 h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <input
                    type="text"
                    value={certNumber}
                    onChange={(e) => setCertNumber(e.target.value)}
                    placeholder="Certificate #"
                    className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                  <input
                    type="date"
                    title="Issued date"
                    value={certIssuedDate}
                    onChange={(e) => setCertIssuedDate(e.target.value)}
                    className="h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                  <input
                    type="date"
                    title="Expiry date"
                    value={certExpiryDate}
                    onChange={(e) => setCertExpiryDate(e.target.value)}
                    className="h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                </div>
                <button type="submit" className="primary-button h-9 cursor-pointer">
                  Add certification
                </button>
              </form>
            )}
            <div className="space-y-2 text-xs">
              {dna?.certifications.map((c) => (
                <div
                  key={c.id}
                  className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg border border-[#e8ebf1]"
                >
                  <div>
                    <strong>{c.certification_type}</strong>
                    {c.issuer ? ` · ${c.issuer}` : ""}
                    <div className="text-[11px] text-[#748097]">
                      {c.certificate_number ? `#${c.certificate_number} · ` : ""}
                      {c.evidence_status}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {canVerify && (
                      <button
                        type="button"
                        onClick={() =>
                          handleToggleEvidence("certifications", c.id, c.evidence_status)
                        }
                        className="outline-button h-7 px-2 text-[10px] cursor-pointer"
                      >
                        {c.evidence_status === "verified" ? "Unverify" : "Verify"}
                      </button>
                    )}
                    {canEdit && (
                      <button
                        type="button"
                        onClick={() => handleDeleteItem("certifications", c.id)}
                        className="outline-button h-7 px-2 text-[10px] text-red-700 cursor-pointer"
                      >
                        Delete
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>
      </div>
    </main>
  );
}
