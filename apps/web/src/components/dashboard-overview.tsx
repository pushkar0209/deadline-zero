"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  ArrowUpRight,
  Bell,
  BriefcaseBusiness,
  CheckCircle2,
  ChevronRight,
  CircleHelp,
  ClipboardCheck,
  FileSearch,
  LayoutDashboard,
  Plus,
  Radar,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import { ApiStatusPill } from "@/components/api-status-pill";
import {
  DashboardMetricsData,
  fetchDashboardMetrics,
  fetchMe,
  getStoredOrgId,
  getStoredToken,
  MembershipSummary,
  setStoredOrgId,
} from "@/lib/api";

function BrandMark() {
  return (
    <div className="brand-mark">
      DZ<span>.</span>
    </div>
  );
}

export function DashboardOverview() {
  const [signedIn, setSignedIn] = useState(false);
  const [userName, setUserName] = useState<string>("Workspace guest");
  const [memberships, setMemberships] = useState<MembershipSummary[]>([]);
  const [activeOrg, setActiveOrg] = useState<MembershipSummary | null>(null);
  const [metrics, setMetrics] = useState<DashboardMetricsData | null>(null);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      const token = getStoredToken();
      if (!token) {
        if (!cancelled) setLoaded(true);
        return;
      }
      try {
        const me = await fetchMe(token);
        if (cancelled) return;
        setSignedIn(true);
        setUserName(me.user.full_name);
        setMemberships(me.memberships);

        const preferred = getStoredOrgId();
        const org =
          me.memberships.find((m) => m.organization_id === preferred) ?? me.memberships[0] ?? null;
        setActiveOrg(org);
        if (org) {
          setStoredOrgId(org.organization_id);
          const dash = await fetchDashboardMetrics(token, org.organization_id);
          if (!cancelled) setMetrics(dash);
        }
      } catch {
        // invalid or expired token; treat as signed out
      } finally {
        if (!cancelled) setLoaded(true);
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSwitchOrg(nextOrgId: string) {
    const token = getStoredToken();
    const org = memberships.find((m) => m.organization_id === nextOrgId) ?? null;
    setActiveOrg(org);
    setStoredOrgId(nextOrgId);
    if (token && org) {
      try {
        const dash = await fetchDashboardMetrics(token, org.organization_id);
        setMetrics(dash);
      } catch {
        // ignore switch load errors
      }
    }
  }

  const completeness = metrics?.company_dna_completeness ?? 0;

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand-lockup">
          <BrandMark />
          <div>
            <strong>DEADLINE ZERO</strong>
            <small>BID INTELLIGENCE</small>
          </div>
        </div>
        {memberships.length > 1 ? (
          <div className="workspace-switch">
            <div className="workspace-avatar">
              {activeOrg ? activeOrg.organization_name.slice(0, 1).toUpperCase() : "DZ"}
            </div>
            <div className="min-w-0 flex-1">
              <select
                aria-label="Switch organization"
                value={activeOrg?.organization_id ?? ""}
                onChange={(e) => handleSwitchOrg(e.target.value)}
                className="w-full text-[11px] font-bold bg-transparent focus:outline-none cursor-pointer"
              >
                {memberships.map((m) => (
                  <option key={m.organization_id} value={m.organization_id}>
                    {m.organization_name}
                  </option>
                ))}
              </select>
              <small>{activeOrg ? `${activeOrg.role} · Pilot` : ""}</small>
            </div>
          </div>
        ) : (
          <Link className="workspace-switch" href="/team">
            <div className="workspace-avatar">
              {activeOrg ? activeOrg.organization_name.slice(0, 1).toUpperCase() : "DZ"}
            </div>
            <div>
              <strong>{activeOrg ? activeOrg.organization_name : "Select workspace"}</strong>
              <small>{activeOrg ? `${activeOrg.role} · Pilot` : "Sign in to start"}</small>
            </div>
            <ChevronRight size={15} />
          </Link>
        )}

        <div className="nav-label">WORKSPACE</div>
        <nav className="nav-list">
          <Link className="nav-item active" href="/">
            <LayoutDashboard size={17} /> Overview
          </Link>
          <Link className="nav-item" href="/radar">
            <Radar size={17} /> Opportunity radar
            {metrics !== null && <span className="nav-count">{metrics.total_opportunities}</span>}
          </Link>
          <Link className="nav-item" href="/tenders">
            <FileSearch size={17} /> Tender analyzer
          </Link>
          <Link className="nav-item" href="/eligibility">
            <ClipboardCheck size={17} /> Eligibility report
          </Link>
          <Link className="nav-item" href="/bids">
            <BriefcaseBusiness size={17} /> Bid workspace
            {metrics !== null && metrics.active_bids > 0 && (
              <span className="nav-count">{metrics.active_bids}</span>
            )}
          </Link>
          <Link className="nav-item" href="/company-dna">
            <ShieldCheck size={17} /> Company DNA
          </Link>
        </nav>

        <div className="nav-label second-label">MANAGE</div>
        <nav className="nav-list">
          <Link className="nav-item" href="/vault">
            <CheckCircle2 size={17} /> Credential vault
          </Link>
          <Link className="nav-item" href="/team">
            <Users size={17} /> Team &amp; roles
          </Link>
          <Link className="nav-item" href="/notifications">
            <Bell size={17} /> Alerts &amp; deadlines
            {metrics && metrics.unread_notifications > 0 && <span className="unread-dot" />}
          </Link>
        </nav>

        <div className="sidebar-bottom">
          <div className="help-card">
            <div className="help-icon">
              <CircleHelp size={16} />
            </div>
            <strong>Evidence-first policy</strong>
            <p>
              Missing evidence is flagged UNKNOWN—never assumed eligible. Always verify source
              PDFs.
            </p>
          </div>
          <Link className="profile-row" href="/login">
            <div className="profile-avatar">
              {userName
                .split(" ")
                .map((p) => p[0])
                .join("")
                .slice(0, 2)
                .toUpperCase()}
            </div>
            <div>
              <strong>{userName}</strong>
              <small>{signedIn ? "Switch account" : "Sign in / sign up"}</small>
            </div>
            <ChevronRight size={15} />
          </Link>
        </div>
      </aside>

      <section className="main-panel">
        <header className="topbar">
          <div className="breadcrumb">
            Workspace <span>/</span> <strong>Overview</strong>
          </div>
          <div className="top-actions">
            <ApiStatusPill />
            <Link className="icon-button" href="/notifications" aria-label="Notifications">
              <Bell size={17} />
              {metrics && metrics.unread_notifications > 0 && <i />}
            </Link>
          </div>
        </header>

        <div className="content-wrap">
          <section className="welcome-row">
            <div>
              <div className="eyebrow">
                HYDERABAD PILOT <span>·</span> EDUCATION &amp; INSTITUTIONAL IT
              </div>
              <h1>Find. Qualify. Prepare. Pursue.</h1>
              <p className="subheading">
                Live procurement pipeline, Company DNA completeness, and evidence-backed readiness.
              </p>
            </div>
            <Link className="primary-button" href="/tenders">
              <Plus size={17} /> Analyze tender PDF
            </Link>
          </section>

          {loaded && !signedIn ? (
            <section className="focus-banner">
              <div className="focus-symbol">
                <Sparkles size={19} />
              </div>
              <div className="focus-copy">
                <strong>Welcome to DEADLINE ZERO</strong>
                <p>
                  Create an organization account or sign in to view live calculated metrics, upload
                  tender PDFs, and run eligibility assessments.
                </p>
              </div>
              <div className="flex gap-2">
                <Link className="primary-button" href="/signup">
                  Create workspace
                </Link>
                <Link className="outline-button" href="/login">
                  Sign in
                </Link>
              </div>
            </section>
          ) : (
            <>
              <section className="stats-grid">
                <Link href="/radar" className="stat-card block">
                  <div className="stat-top">
                    <span>Verified opportunities</span>
                    <span className="stat-icon purple">
                      <Radar size={17} />
                    </span>
                  </div>
                  <div className="stat-number">{metrics?.total_opportunities ?? 0}</div>
                  <div className="stat-foot">
                    <span className="positive">{metrics?.new_opportunities ?? 0}</span> added past 7
                    days
                  </div>
                </Link>
                <Link href="/eligibility" className="stat-card block">
                  <div className="stat-top">
                    <span>Relevant matches</span>
                    <span className="stat-icon green">
                      <ShieldCheck size={17} />
                    </span>
                  </div>
                  <div className="stat-number">{metrics?.relevant_opportunities ?? 0}</div>
                  <div className="stat-foot">
                    {metrics?.opportunities_requiring_review ?? 0} tenders needing review
                  </div>
                </Link>
                <Link href="/notifications" className="stat-card block">
                  <div className="stat-top">
                    <span>Deadlines approaching</span>
                    <span className="stat-icon amber">
                      <Bell size={17} />
                    </span>
                  </div>
                  <div className="stat-number">{metrics?.upcoming_deadlines ?? 0}</div>
                  <div className="stat-foot">Next 7 calendar days</div>
                </Link>
                <Link href="/bids" className="stat-card block">
                  <div className="stat-top">
                    <span>Active bids</span>
                    <span className="stat-icon blue">
                      <BriefcaseBusiness size={17} />
                    </span>
                  </div>
                  <div className="stat-number">{metrics?.active_bids ?? 0}</div>
                  <div className="stat-foot">
                    {metrics?.pending_documentation ?? 0} open tasks ·{" "}
                    {metrics?.expiring_credentials ?? 0} expiring docs
                  </div>
                </Link>
              </section>

              <section className="focus-banner">
                <div className="focus-symbol">
                  <Sparkles size={19} />
                </div>
                <div className="focus-copy">
                  <strong>Your Company DNA is {completeness}% complete</strong>
                  <p>
                    Add financial records, project completion certificates, and ISO/OEM credentials
                    to unlock accurate eligibility evaluations.
                  </p>
                  <div className="progress-track">
                    <span style={{ width: `${completeness}%` }} />
                  </div>
                </div>
                <Link className="text-button" href="/company-dna">
                  Manage Company DNA <ArrowUpRight size={15} />
                </Link>
              </section>

              <section className="opportunities-section">
                <div className="section-heading">
                  <div>
                    <div className="eyebrow">LIVE RECORDS</div>
                    <h2>Recent verified opportunities</h2>
                    <p>Calculated directly from your organization&apos;s workspace database.</p>
                  </div>
                  <Link className="outline-button" href="/radar">
                    Open opportunity radar <ArrowUpRight size={15} />
                  </Link>
                </div>

                <div className="opportunity-list mt-4">
                  {metrics && metrics.recent_opportunities.length > 0 ? (
                    metrics.recent_opportunities.map((item) => (
                      <article className="opportunity-card" key={item.id}>
                        <div className="opportunity-main">
                          <div className="tender-id">{item.external_reference}</div>
                          <h3>{item.title}</h3>
                          <div className="buyer-line">
                            {item.issuing_authority}
                            <span>·</span>
                            {item.category}
                          </div>
                        </div>
                        <div className="fit-block">
                          <div className="fit-label">STATUS</div>
                          <span className="status-pill blue">{item.tender_status}</span>
                        </div>
                        <div className="deadline-block">
                          <div className="fit-label">SUBMISSION DEADLINE</div>
                          <strong>
                            {item.submission_deadline
                              ? new Date(item.submission_deadline).toLocaleDateString("en-IN")
                              : "Not specified"}
                          </strong>
                        </div>
                        <Link className="row-arrow" href="/radar" aria-label="Open radar">
                          <ArrowUpRight size={18} />
                        </Link>
                      </article>
                    ))
                  ) : (
                    <div className="opportunity-card">
                      <div className="opportunity-main">
                        <div className="tender-id">NO LIVE OPPORTUNITIES YET</div>
                        <h3>Start by uploading a tender PDF or registering an official portal</h3>
                        <div className="buyer-line">
                          Use Tender Analyzer to extract clauses or Opportunity Radar to track
                          official tenders.
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </section>

              <section className="grid md:grid-cols-2 gap-4 mt-8">
                <div className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-bold text-[#1b2943]">Recent tender analyses</h2>
                    <Link className="text-button" href="/tenders">
                      View all <ArrowUpRight size={14} />
                    </Link>
                  </div>
                  {metrics && metrics.recent_tenders.length > 0 ? (
                    <div className="space-y-2 text-xs">
                      {metrics.recent_tenders.map((t) => (
                        <Link
                          key={t.id}
                          href={`/eligibility?tenderId=${t.id}`}
                          className="flex items-center justify-between px-3 py-2 rounded-lg border border-[#e8ebf1] hover:bg-[#f7f8fb]"
                        >
                          <span className="font-medium text-[#1b2943] truncate">{t.title}</span>
                          <span className="text-[10px] uppercase text-[#748097]">
                            {t.extraction_status} · {t.page_count}p
                          </span>
                        </Link>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-[#748097]">No tender PDFs uploaded yet.</p>
                  )}
                </div>

                <div className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-bold text-[#1b2943]">Active bid pipeline</h2>
                    <Link className="text-button" href="/bids">
                      Open bids <ArrowUpRight size={14} />
                    </Link>
                  </div>
                  {metrics && metrics.active_bid_pipeline.length > 0 ? (
                    <div className="space-y-2 text-xs">
                      {metrics.active_bid_pipeline.map((b) => (
                        <Link
                          key={b.id}
                          href="/bids"
                          className="flex items-center justify-between px-3 py-2 rounded-lg border border-[#e8ebf1] hover:bg-[#f7f8fb]"
                        >
                          <span className="font-medium text-[#1b2943] truncate">{b.title}</span>
                          <span className="text-[10px] uppercase text-[#5549bc] font-semibold">
                            {b.decision} · {b.status.replaceAll("_", " ")}
                          </span>
                        </Link>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-[#748097]">No active bid projects yet.</p>
                  )}
                </div>
              </section>
            </>
          )}

          <footer className="footer">
            <span>© 2026 DEADLINE ZERO</span>
            <span>Find. Qualify. Prepare. Pursue.</span>
            <span>Built for evidence-led decisions.</span>
          </footer>
        </div>
      </section>
    </main>
  );
}
