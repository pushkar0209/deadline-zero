"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Bookmark, ExternalLink, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { StudentShell } from "./student-shell";
import {
  discoverStudentOpportunities,
  fetchOpportunityCategories,
  fetchStudentProfile,
  getStoredToken,
  OpportunityCategoryItem,
  setStoredToken,
  StudentOpportunityItem,
  toggleSaveOpportunity,
} from "@/lib/api";

interface OpportunityExplorerProps {
  title: string;
  breadcrumb: string;
  defaultCategory?: string;
  hideCategorySelect?: boolean;
}

export function OpportunityExplorer({
  title,
  breadcrumb,
  defaultCategory = "",
  hideCategorySelect = false,
}: OpportunityExplorerProps) {
  const router = useRouter();
  const [userName, setUserName] = useState("Student");
  const [userEmail, setUserEmail] = useState("");
  const [userRole, setUserRole] = useState("student");
  const [categories, setCategories] = useState<OpportunityCategoryItem[]>([]);
  const [items, setItems] = useState<StudentOpportunityItem[]>([]);
  const [loading, setLoading] = useState(true);

  const [q, setQ] = useState("");
  const [category, setCategory] = useState(defaultCategory);
  const [workMode, setWorkMode] = useState("");
  const [branch, setBranch] = useState("");
  const [sortBy, setSortBy] = useState("recent");
  const [paidOnly, setPaidOnly] = useState(false);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    fetchStudentProfile(token)
      .then((prof) => {
        setUserName(prof.full_name);
        setUserEmail(prof.email);
        setUserRole(prof.role);
      })
      .catch(() => {
        setStoredToken(null);
        router.replace("/login");
      });

    fetchOpportunityCategories().then(setCategories).catch(() => {});
  }, [router]);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) return;
    let cancelled = false;
    discoverStudentOpportunities(token, {
      q: q || undefined,
      category: category || undefined,
      work_mode: workMode || undefined,
      branch: branch || undefined,
      paid_only: paidOnly || undefined,
      sort_by: sortBy,
    })
      .then((rows) => {
        if (!cancelled) {
          setItems(rows);
          setLoading(false);
        }
      })
      .catch(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [q, category, workMode, branch, paidOnly, sortBy]);

  async function handleSaveToggle(opp: StudentOpportunityItem) {
    const token = getStoredToken();
    if (!token) return;
    await toggleSaveOpportunity(token, opp.id, opp.is_saved);
    setItems((prev) =>
      prev.map((row) => (row.id === opp.id ? { ...row, is_saved: !row.is_saved } : row)),
    );
  }

  return (
    <StudentShell
      title={title}
      breadcrumb={breadcrumb}
      userName={userName}
      userEmail={userEmail}
      userRole={userRole}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      <div className="stat-card mb-5 space-y-3">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex flex-1 items-center gap-2 rounded-lg border border-[var(--line)] px-3 py-2">
            <Search size={14} className="text-[var(--muted)]" />
            <input
              className="w-full bg-transparent text-xs outline-none"
              placeholder="Search title, organization, or skill..."
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>

          {!hideCategorySelect && (
            <select
              className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              <option value="">All Categories</option>
              {categories.map((c) => (
                <option key={c.slug} value={c.slug}>
                  {c.name}
                </option>
              ))}
            </select>
          )}

          <select
            className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
            value={workMode}
            onChange={(e) => setWorkMode(e.target.value)}
          >
            <option value="">All Work Modes</option>
            <option value="remote">Remote</option>
            <option value="onsite">On-site</option>
            <option value="hybrid">Hybrid</option>
          </select>

          <input
            className="w-36 rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
            placeholder="Branch (e.g. CSE)"
            value={branch}
            onChange={(e) => setBranch(e.target.value)}
          />

          <select
            className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
          >
            <option value="recent">Recently Added</option>
            <option value="deadline">Deadline Approaching</option>
            <option value="stipend">Highest Stipend</option>
            <option value="popular">Most Popular</option>
          </select>

          <label className="flex items-center gap-1.5 text-xs">
            <input
              type="checkbox"
              checked={paidOnly}
              onChange={(e) => setPaidOnly(e.target.checked)}
            />
            Paid / Prize Only
          </label>
        </div>
      </div>

      {loading ? (
        <div className="stat-card text-xs text-[var(--muted)]">Loading opportunities...</div>
      ) : items.length === 0 ? (
        <div className="stat-card text-xs text-[var(--muted)]">
          No matching opportunities found yet. Adjust your filters or add verified sources in the
          Admin Console.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((opp) => (
            <div key={opp.id} className="stat-card flex flex-wrap items-center justify-between gap-4">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2 text-[10px] font-bold uppercase tracking-wider text-[var(--muted)]">
                  <span>{opp.category}</span>
                  <span>·</span>
                  <span>{opp.work_mode}</span>
                  <span>·</span>
                  <span
                    className={`status-pill ${
                      opp.verification_status === "verified" ? "green" : "amber"
                    }`}
                  >
                    {opp.verification_status}
                  </span>
                  {opp.is_open_to_all && <span className="status-pill blue">Open to All</span>}
                </div>
                <Link
                  href={`/opportunities/${opp.id}`}
                  className="mt-1 block text-sm font-bold hover:underline"
                >
                  {opp.title}
                </Link>
                <div className="mt-1 text-xs text-[var(--muted)]">
                  {opp.issuing_authority}
                  {opp.location ? ` · ${opp.location}` : ""}
                  {opp.submission_deadline
                    ? ` · Deadline: ${new Date(opp.submission_deadline).toLocaleDateString()}`
                    : ""}
                </div>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => handleSaveToggle(opp)}
                  className="outline-button"
                >
                  <Bookmark size={13} />
                  {opp.is_saved ? "Saved" : "Save"}
                </button>
                <Link href={`/opportunities/${opp.id}`} className="primary-button">
                  Details
                  <ExternalLink size={13} />
                </Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </StudentShell>
  );
}
