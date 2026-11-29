"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  acceptInvitation,
  AuditLogData,
  createInvitation,
  createOrganization,
  fetchMe,
  fetchOrganization,
  getStoredOrgId,
  getStoredToken,
  InvitationResponse,
  listAuditLogs,
  listInvitations,
  listMembers,
  logoutUser,
  MemberResponse,
  MembershipSummary,
  removeMember,
  setStoredOrgId,
  setStoredToken,
  updateMemberRole,
  updateOrganization,
  UserSummary,
} from "@/lib/api";

const ROLES = [
  { value: "owner", label: "Organization Owner" },
  { value: "admin", label: "Administrator" },
  { value: "bd_manager", label: "BD Manager" },
  { value: "tender_manager", label: "Tender Manager" },
  { value: "viewer", label: "Viewer" },
];

export default function TeamPage() {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<UserSummary | null>(null);
  const [memberships, setMemberships] = useState<MembershipSummary[]>([]);
  const [activeOrgId, setActiveOrgId] = useState<string | null>(null);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [invitations, setInvitations] = useState<InvitationResponse[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogData[]>([]);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [newOrgName, setNewOrgName] = useState("");
  const [orgSettingsName, setOrgSettingsName] = useState("");
  const [orgSettingsCity, setOrgSettingsCity] = useState("");
  const [orgSettingsState, setOrgSettingsState] = useState("");

  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("tender_manager");
  const [lastInviteToken, setLastInviteToken] = useState<string | null>(null);
  const [acceptToken, setAcceptToken] = useState("");

  const loadOrgDetails = useCallback(
    async (authToken: string, orgId: string, role: string) => {
      const [orgData, orgMembers] = await Promise.all([
        fetchOrganization(authToken, orgId),
        listMembers(authToken, orgId),
      ]);
      setOrgSettingsName(orgData.name);
      setOrgSettingsCity(orgData.city ?? "");
      setOrgSettingsState(orgData.state ?? "");
      setMembers(orgMembers);

      if (role === "owner" || role === "admin") {
        const [invList, logs] = await Promise.all([
          listInvitations(authToken, orgId),
          listAuditLogs(authToken, orgId),
        ]);
        setInvitations(invList);
        setAuditLogs(logs);
      } else {
        setInvitations([]);
        setAuditLogs([]);
      }
    },
    [],
  );

  const loadWorkspace = useCallback(
    async (authToken: string, preferredOrgId: string | null) => {
      const me = await fetchMe(authToken);
      setUser(me.user);
      setMemberships(me.memberships);

      const selected =
        me.memberships.find((m) => m.organization_id === preferredOrgId) ??
        me.memberships[0] ??
        null;

      setActiveOrgId(selected?.organization_id ?? null);
      setStoredOrgId(selected?.organization_id ?? null);

      if (selected) {
        await loadOrgDetails(authToken, selected.organization_id, selected.role);
      } else {
        setMembers([]);
        setInvitations([]);
        setAuditLogs([]);
      }
    },
    [loadOrgDetails],
  );

  useEffect(() => {
    let cancelled = false;

    async function initWorkspace() {
      const storedToken = getStoredToken();
      const storedOrgId = getStoredOrgId();
      if (!storedToken) {
        if (!cancelled) setLoading(false);
        return;
      }
      try {
        if (!cancelled) setToken(storedToken);
        await loadWorkspace(storedToken, storedOrgId);
      } catch (err: unknown) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Session expired");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void initWorkspace();
    return () => {
      cancelled = true;
    };
  }, [loadWorkspace]);

  async function handleSelectOrg(orgId: string) {
    if (!token) return;
    setError(null);
    setMessage(null);
    setActiveOrgId(orgId);
    setStoredOrgId(orgId);
    const membership = memberships.find((m) => m.organization_id === orgId);
    try {
      await loadOrgDetails(token, orgId, membership?.role ?? "viewer");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load organization details");
    }
  }

  async function handleCreateOrg(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !newOrgName.trim()) return;
    setError(null);
    setMessage(null);
    try {
      const created = await createOrganization(token, {
        name: newOrgName.trim(),
        city: "Hyderabad",
        state: "Telangana",
      });
      setNewOrgName("");
      await loadWorkspace(token, created.id);
      setMessage(`Created organization "${created.name}".`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to create organization");
    }
  }

  async function handleUpdateOrgSettings(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !activeOrgId) return;
    setError(null);
    setMessage(null);
    try {
      const updated = await updateOrganization(token, activeOrgId, {
        name: orgSettingsName,
        city: orgSettingsCity,
        state: orgSettingsState,
      });
      await loadWorkspace(token, updated.id);
      setMessage(`Updated settings for "${updated.name}".`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update organization settings");
    }
  }

  async function handleInvite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !activeOrgId) return;
    setError(null);
    setMessage(null);
    try {
      const inv = await createInvitation(token, activeOrgId, {
        email: inviteEmail,
        role: inviteRole,
      });
      setInviteEmail("");
      setLastInviteToken(inv.invite_token);
      await loadWorkspace(token, activeOrgId);
      setMessage(`Invitation issued for ${inv.email} (${inv.role}).`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to send invitation");
    }
  }

  async function handleAcceptInvite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !acceptToken.trim()) return;
    setError(null);
    setMessage(null);
    try {
      const joined = await acceptInvitation(token, acceptToken.trim());
      setAcceptToken("");
      await loadWorkspace(token, joined.id);
      setMessage(`Joined "${joined.name}" as ${joined.role}.`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to accept invitation");
    }
  }

  async function handleRoleChange(memberId: string, role: string) {
    if (!token || !activeOrgId) return;
    setError(null);
    setMessage(null);
    try {
      const updated = await updateMemberRole(token, activeOrgId, memberId, role);
      setMembers((prev) => prev.map((m) => (m.id === memberId ? updated : m)));
      await loadWorkspace(token, activeOrgId);
      setMessage(`Updated ${updated.full_name}'s role to ${updated.role}.`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update role");
    }
  }

  async function handleRemoveMember(memberId: string, name: string) {
    if (!token || !activeOrgId) return;
    setError(null);
    setMessage(null);
    try {
      await removeMember(token, activeOrgId, memberId);
      await loadWorkspace(token, activeOrgId);
      setMessage(`Removed ${name} from organization.`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to remove member");
    }
  }

  async function handleSignOut() {
    if (token) {
      try {
        await logoutUser(token);
      } catch {
        // ignore network error on sign out
      }
    }
    setStoredToken(null);
    setStoredOrgId(null);
    setToken(null);
    setUser(null);
    setMemberships([]);
    setMembers([]);
  }

  if (loading) {
    return (
      <main className="min-h-screen flex items-center justify-center bg-[#f7f8fb] text-xs text-[#748097]">
        Loading workspace...
      </main>
    );
  }

  if (!token || !user) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6 bg-[#f7f8fb]">
        <div className="max-w-md w-full bg-white border border-[#e8ebf1] rounded-xl p-7 text-center">
          <h1 className="text-lg font-bold text-[#1b2943] mb-2">Sign in required</h1>
          <p className="text-xs text-[#748097] mb-5">
            Sign in or create an account to manage organizations, roles, and team invitations.
          </p>
          <div className="flex items-center justify-center gap-3">
            <Link href="/login" className="primary-button">
              Sign in
            </Link>
            <Link href="/signup" className="outline-button">
              Create account
            </Link>
          </div>
        </div>
      </main>
    );
  }

  const activeMembership = memberships.find((m) => m.organization_id === activeOrgId) ?? null;
  const isOrgAdmin =
    activeMembership?.role === "owner" || activeMembership?.role === "admin";

  return (
    <main className="min-h-screen bg-[#f7f8fb] p-6 md:p-10">
      <div className="max-w-5xl mx-auto space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-4 bg-white border border-[#e8ebf1] rounded-xl px-5 py-4">
          <div>
            <div className="text-[10px] font-bold tracking-widest text-[#929caf]">
              TENANCY, RBAC &amp; ORGANIZATION SETTINGS
            </div>
            <h1 className="text-lg font-bold text-[#1b2943]">
              {user.full_name}{" "}
              <span className="text-xs font-normal text-[#748097]">({user.email})</span>
            </h1>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/" className="outline-button">
              Overview
            </Link>
            <Link href="/company-dna" className="outline-button">
              Company DNA
            </Link>
            <button onClick={handleSignOut} className="outline-button cursor-pointer">
              Sign out
            </button>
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
            {lastInviteToken && (
              <div className="mt-2 font-mono text-[11px] break-all">
                Dev invite token: {lastInviteToken}
              </div>
            )}
          </div>
        )}

        <section className="grid md:grid-cols-2 gap-4">
          <div className="bg-white border border-[#e8ebf1] rounded-xl p-5">
            <h2 className="text-sm font-bold text-[#1b2943] mb-3">Your organizations</h2>
            {memberships.length === 0 ? (
              <p className="text-xs text-[#748097] mb-3">No organization memberships yet.</p>
            ) : (
              <div className="space-y-2 mb-4">
                {memberships.map((m) => (
                  <button
                    key={m.organization_id}
                    onClick={() => handleSelectOrg(m.organization_id)}
                    className={`w-full text-left px-3 py-2.5 rounded-lg border text-xs flex items-center justify-between cursor-pointer ${
                      m.organization_id === activeOrgId
                        ? "border-[#6558d3] bg-[#f0efff] text-[#5549bc] font-semibold"
                        : "border-[#e8ebf1] hover:bg-[#f7f8fb]"
                    }`}
                  >
                    <span>{m.organization_name}</span>
                    <span className="text-[10px] uppercase tracking-wider">{m.role}</span>
                  </button>
                ))}
              </div>
            )}

            <form onSubmit={handleCreateOrg} className="flex gap-2">
              <input
                type="text"
                required
                minLength={2}
                value={newOrgName}
                onChange={(e) => setNewOrgName(e.target.value)}
                placeholder="New organization name"
                className="flex-1 h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs focus:outline-none focus:border-[#6558d3]"
              />
              <button type="submit" className="primary-button h-9 cursor-pointer">
                Create
              </button>
            </form>
          </div>

          <div className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-5">
            <div>
              <h2 className="text-sm font-bold text-[#1b2943] mb-2">Accept an invitation</h2>
              <p className="text-xs text-[#748097] mb-2">
                Paste an invitation token issued to {user.email}.
              </p>
              <form onSubmit={handleAcceptInvite} className="flex gap-2">
                <input
                  type="text"
                  required
                  value={acceptToken}
                  onChange={(e) => setAcceptToken(e.target.value)}
                  placeholder="Invitation token"
                  className="flex-1 h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs focus:outline-none focus:border-[#6558d3]"
                />
                <button type="submit" className="outline-button h-9 cursor-pointer">
                  Join
                </button>
              </form>
            </div>

            {activeMembership && isOrgAdmin && (
              <form
                onSubmit={handleUpdateOrgSettings}
                className="pt-4 border-t border-[#e8ebf1] space-y-2"
              >
                <h2 className="text-sm font-bold text-[#1b2943]">Organization settings</h2>
                <div className="grid grid-cols-3 gap-2">
                  <input
                    type="text"
                    required
                    value={orgSettingsName}
                    onChange={(e) => setOrgSettingsName(e.target.value)}
                    placeholder="Organization name"
                    className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                  <input
                    type="text"
                    value={orgSettingsCity}
                    onChange={(e) => setOrgSettingsCity(e.target.value)}
                    placeholder="City"
                    className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                  <input
                    type="text"
                    value={orgSettingsState}
                    onChange={(e) => setOrgSettingsState(e.target.value)}
                    placeholder="State"
                    className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                </div>
                <button type="submit" className="outline-button h-8 cursor-pointer">
                  Save settings
                </button>
              </form>
            )}
          </div>
        </section>

        {activeMembership && (
          <section className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-bold text-[#1b2943]">
                  Team members — {activeMembership.organization_name}
                </h2>
                <p className="text-xs text-[#748097]">
                  Your role: <strong>{activeMembership.role}</strong>
                </p>
              </div>

              {isOrgAdmin && (
                <form onSubmit={handleInvite} className="flex flex-wrap items-center gap-2">
                  <input
                    type="email"
                    required
                    value={inviteEmail}
                    onChange={(e) => setInviteEmail(e.target.value)}
                    placeholder="teammate@company.in"
                    className="h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs focus:outline-none focus:border-[#6558d3]"
                  />
                  <select
                    value={inviteRole}
                    onChange={(e) => setInviteRole(e.target.value)}
                    className="h-9 px-2 rounded-lg border border-[#e8ebf1] text-xs bg-white"
                  >
                    {ROLES.map((r) => (
                      <option key={r.value} value={r.value}>
                        {r.label}
                      </option>
                    ))}
                  </select>
                  <button type="submit" className="primary-button h-9 cursor-pointer">
                    Invite member
                  </button>
                </form>
              )}
            </div>

            <div className="divide-y divide-[#e8ebf1] border border-[#e8ebf1] rounded-lg">
              {members.map((member) => (
                <div
                  key={member.id}
                  className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-xs"
                >
                  <div>
                    <div className="font-semibold text-[#1b2943]">{member.full_name}</div>
                    <div className="text-[#748097]">{member.email}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    {isOrgAdmin ? (
                      <>
                        <select
                          value={member.role}
                          onChange={(e) => handleRoleChange(member.id, e.target.value)}
                          className="h-8 px-2 rounded-md border border-[#e8ebf1] text-xs bg-white"
                        >
                          {ROLES.map((r) => (
                            <option key={r.value} value={r.value}>
                              {r.label}
                            </option>
                          ))}
                        </select>
                        {member.user_id !== user.id && (
                          <button
                            type="button"
                            onClick={() => handleRemoveMember(member.id, member.full_name)}
                            className="outline-button h-8 px-2.5 text-red-700 cursor-pointer"
                          >
                            Remove
                          </button>
                        )}
                      </>
                    ) : (
                      <span className="px-2.5 py-1 rounded-full bg-[#f0efff] text-[#5549bc] text-[10px] font-semibold uppercase">
                        {member.role}
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>

            {isOrgAdmin && invitations.length > 0 && (
              <div className="space-y-2 pt-2">
                <h3 className="text-xs font-bold text-[#1b2943]">Invitations history</h3>
                <div className="space-y-1.5 text-xs">
                  {invitations.map((inv) => (
                    <div
                      key={inv.id}
                      className="flex items-center justify-between px-3 py-2 border border-[#e8ebf1] rounded-lg"
                    >
                      <span>
                        <strong>{inv.email}</strong> ({inv.role})
                      </span>
                      <span className="text-[11px] text-[#748097]">
                        {inv.accepted_at ? "Accepted" : "Pending"}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {isOrgAdmin && auditLogs.length > 0 && (
              <div className="space-y-2 pt-2">
                <h3 className="text-xs font-bold text-[#1b2943]">Recent audit log</h3>
                <div className="max-h-56 overflow-y-auto space-y-1.5 text-[11px]">
                  {auditLogs.slice(0, 20).map((log) => (
                    <div
                      key={log.id}
                      className="flex items-center justify-between px-3 py-2 border border-[#e8ebf1] rounded-lg"
                    >
                      <span className="font-mono text-[#1b2943]">{log.action}</span>
                      <span className="text-[#748097]">
                        {new Date(log.created_at).toLocaleString("en-IN")}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </section>
        )}
      </div>
    </main>
  );
}
