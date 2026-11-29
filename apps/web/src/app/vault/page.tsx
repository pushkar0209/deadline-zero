"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  CredentialData,
  deleteCredential,
  downloadAuthorizedFile,
  fetchMe,
  getStoredOrgId,
  getStoredToken,
  listCredentialsFiltered,
  setStoredOrgId,
  uploadCredentialFile,
  uploadCredentialVersion,
} from "@/lib/api";

const CATEGORIES = [
  { value: "company_registration", label: "Company Registration" },
  { value: "gst_certificate", label: "GST Certificate" },
  { value: "pan_document", label: "PAN Document" },
  { value: "audited_financials", label: "Audited Financial Statements" },
  { value: "work_order", label: "Work Order" },
  { value: "completion_certificate", label: "Completion Certificate" },
  { value: "iso_certificate", label: "ISO Certificate" },
  { value: "oem_authorization", label: "OEM Authorization" },
  { value: "employee_credential", label: "Employee Credential" },
];

export default function VaultPage() {
  const [token, setToken] = useState<string | null>(null);
  const [orgId, setOrgId] = useState<string | null>(null);
  const [credentials, setCredentials] = useState<CredentialData[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const [filterCategory, setFilterCategory] = useState("");
  const [expiringOnly, setExpiringOnly] = useState(false);

  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("iso_certificate");
  const [issuer, setIssuer] = useState("");
  const [referenceNumber, setReferenceNumber] = useState("");
  const [issuedDate, setIssuedDate] = useState("");
  const [expiryDate, setExpiryDate] = useState("");
  const [notes, setNotes] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [versionFiles, setVersionFiles] = useState<Record<string, File | null>>({});

  const loadVault = useCallback(
    async (
      authToken: string,
      targetOrgId: string,
      catFilter?: string,
      expiringFilter?: boolean,
    ) => {
      const items = await listCredentialsFiltered(authToken, targetOrgId, {
        category: catFilter || undefined,
        expiring_within_days: expiringFilter ? 30 : undefined,
      });
      setCredentials(items);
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
        if (active) await loadVault(storedToken, active);
      } catch (err: unknown) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load vault");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void init();
    return () => {
      cancelled = true;
    };
  }, [loadVault]);

  async function handleFilterChange(nextCat: string, nextExpiring: boolean) {
    setFilterCategory(nextCat);
    setExpiringOnly(nextExpiring);
    if (!token || !orgId) return;
    setError(null);
    try {
      await loadVault(token, orgId, nextCat, nextExpiring);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to filter credentials");
    }
  }

  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !orgId || !file) return;
    setError(null);
    setMessage(null);
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("title", title.trim());
      formData.append("category", category);
      if (issuer.trim()) formData.append("issuer", issuer.trim());
      if (referenceNumber.trim()) formData.append("reference_number", referenceNumber.trim());
      if (issuedDate) formData.append("issued_date", issuedDate);
      if (expiryDate) formData.append("expiry_date", expiryDate);
      if (notes.trim()) formData.append("notes", notes.trim());

      await uploadCredentialFile(token, orgId, formData);
      setTitle("");
      setIssuer("");
      setReferenceNumber("");
      setIssuedDate("");
      setExpiryDate("");
      setNotes("");
      setFile(null);
      await loadVault(token, orgId, filterCategory, expiringOnly);
      setMessage("Credential uploaded and versioned securely.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to upload credential");
    } finally {
      setUploading(false);
    }
  }

  async function handleUploadNewVersion(credentialId: string) {
    const newFile = versionFiles[credentialId];
    if (!token || !orgId || !newFile) return;
    setError(null);
    setMessage(null);
    try {
      const formData = new FormData();
      formData.append("file", newFile);
      await uploadCredentialVersion(token, orgId, credentialId, formData);
      setVersionFiles((prev) => ({ ...prev, [credentialId]: null }));
      await loadVault(token, orgId, filterCategory, expiringOnly);
      setMessage("Uploaded new immutable version.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to upload version");
    }
  }

  async function handleDownload(cred: CredentialData, versionNumber?: number) {
    if (!token || !orgId) return;
    setError(null);
    const v = versionNumber ?? cred.current_version;
    const verMeta = cred.versions.find((item) => item.version_number === v);
    try {
      await downloadAuthorizedFile(
        token,
        `/organizations/${orgId}/credentials/${cred.id}/download?version=${v}`,
        verMeta?.original_filename || `${cred.title}-v${v}.pdf`,
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to download credential");
    }
  }

  async function handleDelete(credentialId: string) {
    if (!token || !orgId) return;
    setError(null);
    setMessage(null);
    try {
      await deleteCredential(token, orgId, credentialId);
      await loadVault(token, orgId, filterCategory, expiringOnly);
      setMessage("Credential deleted.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to delete credential");
    }
  }

  if (loading) {
    return (
      <main className="min-h-screen flex items-center justify-center bg-[#f7f8fb] text-xs text-[#748097]">
        Loading Credential Vault...
      </main>
    );
  }

  if (!token || !orgId) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6 bg-[#f7f8fb]">
        <div className="max-w-md w-full bg-white border border-[#e8ebf1] rounded-xl p-7 text-center">
          <h1 className="text-lg font-bold text-[#1b2943] mb-2">
            Credential Vault requires sign-in
          </h1>
          <p className="text-xs text-[#748097] mb-5">
            Sign in to store versioned compliance documents and track certificate expiries.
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
              CREDENTIAL VAULT · VERSIONED EVIDENCE
            </div>
            <h1 className="text-lg font-bold text-[#1b2943]">
              Company Credentials &amp; Expiry Tracking
            </h1>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/" className="outline-button">
              Overview
            </Link>
            <Link href="/company-dna" className="outline-button">
              Company DNA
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

        <section className="bg-white border border-[#e8ebf1] rounded-xl p-5">
          <h2 className="text-sm font-bold text-[#1b2943] mb-3">Upload credential document</h2>
          <form onSubmit={handleUpload} className="grid md:grid-cols-4 gap-3 items-center">
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Document title"
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs bg-white"
            >
              {CATEGORIES.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>
            <input
              type="text"
              value={issuer}
              onChange={(e) => setIssuer(e.target.value)}
              placeholder="Issuer (optional)"
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <input
              type="text"
              value={referenceNumber}
              onChange={(e) => setReferenceNumber(e.target.value)}
              placeholder="Certificate / ref # (optional)"
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <input
              type="date"
              title="Issued date"
              value={issuedDate}
              onChange={(e) => setIssuedDate(e.target.value)}
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <input
              type="date"
              title="Expiry date"
              value={expiryDate}
              onChange={(e) => setExpiryDate(e.target.value)}
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
            />
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Notes (optional)"
              className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs md:col-span-2"
            />
            <input
              type="file"
              required
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="text-xs text-[#748097] md:col-span-3"
            />
            <button
              type="submit"
              disabled={uploading || !file}
              className="primary-button h-9 justify-center cursor-pointer disabled:opacity-60"
            >
              {uploading ? "Uploading..." : "Upload"}
            </button>
          </form>
        </section>

        <section className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-bold text-[#1b2943]">Stored credentials</h2>
            <div className="flex flex-wrap items-center gap-3 text-xs">
              <select
                value={filterCategory}
                onChange={(e) => handleFilterChange(e.target.value, expiringOnly)}
                className="h-8 px-2 rounded-lg border border-[#e8ebf1] bg-white"
              >
                <option value="">All categories</option>
                {CATEGORIES.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
              <label className="flex items-center gap-1.5 text-[#39445a] cursor-pointer">
                <input
                  type="checkbox"
                  checked={expiringOnly}
                  onChange={(e) => handleFilterChange(filterCategory, e.target.checked)}
                />
                Expiring within 30 days
              </label>
            </div>
          </div>

          {credentials.length === 0 ? (
            <p className="text-xs text-[#748097]">No credentials match the current filter.</p>
          ) : (
            <div className="space-y-3">
              {credentials.map((cred) => (
                <div
                  key={cred.id}
                  className="border border-[#e8ebf1] rounded-lg px-4 py-3 text-xs space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="font-semibold text-[#1b2943]">{cred.title}</div>
                      <div className="text-[11px] text-[#748097]">
                        {cred.category} · v{cred.current_version}
                        {cred.issuer ? ` · ${cred.issuer}` : ""}
                        {cred.reference_number ? ` · #${cred.reference_number}` : ""}
                        {cred.expiry_date ? ` · Expires ${cred.expiry_date}` : ""}
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      {cred.is_expired && (
                        <span className="px-2.5 py-0.5 rounded-full bg-red-50 text-red-700 text-[10px] font-bold">
                          EXPIRED
                        </span>
                      )}
                      {!cred.is_expired && cred.is_expiring_soon && (
                        <span className="px-2.5 py-0.5 rounded-full bg-[#fff4e5] text-[#a96e1e] text-[10px] font-bold">
                          EXPIRING SOON
                        </span>
                      )}
                      <button
                        type="button"
                        onClick={() => handleDownload(cred)}
                        className="outline-button h-7 px-2.5 text-[11px] cursor-pointer"
                      >
                        Download v{cred.current_version}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDelete(cred.id)}
                        className="outline-button h-7 px-2.5 text-[11px] text-red-700 cursor-pointer"
                      >
                        Delete
                      </button>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#e8ebf1]">
                    <div className="flex flex-wrap gap-1.5">
                      {cred.versions.map((ver) => (
                        <button
                          key={ver.id}
                          type="button"
                          onClick={() => handleDownload(cred, ver.version_number)}
                          className="px-2 py-0.5 rounded border border-[#e8ebf1] text-[10px] text-[#39445a] hover:bg-[#f7f8fb] cursor-pointer"
                        >
                          v{ver.version_number} ({ver.original_filename})
                        </button>
                      ))}
                    </div>
                    <div className="flex items-center gap-2">
                      <input
                        type="file"
                        onChange={(e) =>
                          setVersionFiles((prev) => ({
                            ...prev,
                            [cred.id]: e.target.files?.[0] ?? null,
                          }))
                        }
                        className="text-[11px] text-[#748097] w-44"
                      />
                      <button
                        type="button"
                        disabled={!versionFiles[cred.id]}
                        onClick={() => handleUploadNewVersion(cred.id)}
                        className="outline-button h-7 px-2 text-[10px] cursor-pointer disabled:opacity-50"
                      >
                        Upload new version
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
