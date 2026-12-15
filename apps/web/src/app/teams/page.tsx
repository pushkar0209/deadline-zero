"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  addStudentTeamMember,
  createStudentTeam,
  fetchStudentProfile,
  fetchStudentTeams,
  getStoredToken,
  setStoredToken,
  StudentTeamItem,
} from "@/lib/api";

export default function StudentTeamsPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Student");
  const [teams, setTeams] = useState<StudentTeamItem[]>([]);
  const [teamName, setTeamName] = useState("");
  const [projectIdea, setProjectIdea] = useState("");
  const [inviteEmails, setInviteEmails] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    fetchStudentProfile(token).then((p) => setUserName(p.full_name)).catch(() => {});
    fetchStudentTeams(token).then(setTeams).catch(() => {});
  }, [router]);

  async function handleCreateTeam(e: React.FormEvent) {
    e.preventDefault();
    const token = getStoredToken();
    if (!token || !teamName.trim()) return;
    setError(null);
    const created = await createStudentTeam(token, {
      name: teamName.trim(),
      project_idea: projectIdea.trim() || undefined,
    });
    setTeams((prev) => [created, ...prev]);
    setTeamName("");
    setProjectIdea("");
  }

  return (
    <StudentShell
      title="Hackathon & Competition Teams"
      breadcrumb="Teams"
      userName={userName}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      {error && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
          {error}
        </div>
      )}

      <form onSubmit={handleCreateTeam} className="stat-card mb-6 grid gap-3 sm:grid-cols-3">
        <input
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          placeholder="Team Name (e.g. ZeroLag Builders)"
          value={teamName}
          onChange={(e) => setTeamName(e.target.value)}
          required
        />
        <input
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          placeholder="Project Idea / Theme"
          value={projectIdea}
          onChange={(e) => setProjectIdea(e.target.value)}
        />
        <button type="submit" className="primary-button">
          Create Hackathon Team
        </button>
      </form>

      <div className="space-y-4">
        {teams.map((team) => (
          <div key={team.id} className="stat-card space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-sm font-bold">{team.name}</h2>
                {team.project_idea && (
                  <p className="text-xs text-[var(--muted)]">{team.project_idea}</p>
                )}
              </div>
              <span className="status-pill green">{team.members.length} / {team.max_members} members</span>
            </div>

            <div className="flex flex-wrap gap-2 text-xs">
              {team.members.map((m) => (
                <span
                  key={m.user_id}
                  className="rounded-full border border-[var(--line)] px-3 py-1"
                >
                  {m.full_name} ({m.role})
                </span>
              ))}
            </div>

            <div className="flex gap-2">
              <input
                className="flex-1 rounded-lg border border-[var(--line)] px-3 py-1.5 text-xs"
                placeholder="Add teammate by registered student email"
                value={inviteEmails[team.id] ?? ""}
                onChange={(e) =>
                  setInviteEmails((prev) => ({ ...prev, [team.id]: e.target.value }))
                }
              />
              <button
                type="button"
                className="outline-button"
                onClick={async () => {
                  const token = getStoredToken();
                  const email = (inviteEmails[team.id] ?? "").trim();
                  if (!token || !email) return;
                  setError(null);
                  try {
                    await addStudentTeamMember(token, team.id, { email });
                    setTeams(await fetchStudentTeams(token));
                    setInviteEmails((prev) => ({ ...prev, [team.id]: "" }));
                  } catch (err: unknown) {
                    setError(err instanceof Error ? err.message : "Failed to add member");
                  }
                }}
              >
                Add Member
              </button>
            </div>
          </div>
        ))}
      </div>
    </StudentShell>
  );
}
