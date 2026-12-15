"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  discoverTeammates,
  fetchStudentProfile,
  getStoredToken,
  listTeamInvitations,
  respondTeamInvitation,
  setStoredToken,
  TeamInvitationItem,
  TeammateItem,
  updateCollaborationVisibility,
} from "@/lib/api";

export default function TeammatesPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Student");
  const [userRole, setUserRole] = useState("student");
  const [skillFilter, setSkillFilter] = useState("");
  const [teammates, setTeammates] = useState<TeammateItem[]>([]);
  const [invitations, setInvitations] = useState<TeamInvitationItem[]>([]);
  const [isDiscoverable, setIsDiscoverable] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);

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
    discoverTeammates(token).then(setTeammates).catch(() => {});
    listTeamInvitations(token).then(setInvitations).catch(() => {});
  }, [router]);

  return (
    <StudentShell
      title="Find Hackathon Teammates"
      breadcrumb="Find Teammates"
      userName={userName}
      userRole={userRole}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      {notice && <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">{notice}</div>}

      <div className="stat-card mb-6 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div>
          <strong>Profile Discovery Consent</strong>
          <p className="text-[var(--muted)]">
            Only opt-in students appear here. Personal email/contact details stay private.
          </p>
        </div>
        <button
          type="button"
          className="primary-button"
          onClick={async () => {
            const token = getStoredToken();
            if (!token) return;
            const next = !isDiscoverable;
            setIsDiscoverable(next);
            await updateCollaborationVisibility(token, {
              is_discoverable: next,
              looking_for_team: true,
              preferred_roles: ["Full-Stack", "AI/ML"],
            });
            setNotice(next ? "You are now discoverable for hackathon teams." : "Discovery paused.");
          }}
        >
          {isDiscoverable ? "Opt-in Active (Click to Hide)" : "Opt-in to Teammate Discovery"}
        </button>
      </div>

      <div className="stat-card mb-6 flex gap-3">
        <input
          className="flex-1 rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          placeholder="Filter by skill (e.g. Python, React, ML)..."
          value={skillFilter}
          onChange={(e) => setSkillFilter(e.target.value)}
        />
        <button
          type="button"
          className="outline-button"
          onClick={async () => {
            const token = getStoredToken();
            if (!token) return;
            setTeammates(await discoverTeammates(token, skillFilter || undefined));
          }}
        >
          Search Teammates
        </button>
      </div>

      {invitations.length > 0 && (
        <div className="stat-card mb-6 space-y-2 text-xs">
          <h2 className="text-sm font-bold">Team Invitations</h2>
          {invitations.map((inv) => (
            <div key={inv.id} className="flex items-center justify-between border-t border-[var(--line)] pt-2">
              <span>Role: <strong>{inv.role}</strong> · Status: {inv.status}</span>
              {inv.status === "pending" && (
                <div className="flex gap-2">
                  <button
                    type="button"
                    className="primary-button h-7 text-[11px]"
                    onClick={async () => {
                      const token = getStoredToken();
                      if (!token) return;
                      await respondTeamInvitation(token, inv.id, "accepted");
                      setInvitations(await listTeamInvitations(token));
                    }}
                  >
                    Accept
                  </button>
                  <button
                    type="button"
                    className="outline-button h-7 text-[11px]"
                    onClick={async () => {
                      const token = getStoredToken();
                      if (!token) return;
                      await respondTeamInvitation(token, inv.id, "rejected");
                      setInvitations(await listTeamInvitations(token));
                    }}
                  >
                    Decline
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {teammates.length === 0 ? (
          <div className="stat-card text-xs text-[var(--muted)]">No discoverable teammates matched yet.</div>
        ) : (
          teammates.map((m) => (
            <div key={m.user_id} className="stat-card space-y-2 text-xs">
              <strong className="text-sm">{m.full_name}</strong>
              <div className="text-[var(--muted)]">{m.college_name || "College Student"} · {m.branch || "Engineering"}</div>
              <div className="flex flex-wrap gap-1.5">
                {(m.skills || []).map((sk: string) => (
                  <span key={sk} className="status-pill blue">{sk}</span>
                ))}
              </div>
            </div>
          ))
        )}
      </div>
    </StudentShell>
  );
}
