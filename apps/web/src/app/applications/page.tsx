"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  createStudentApplication,
  deleteStudentApplication,
  fetchStudentApplications,
  fetchStudentProfile,
  getStoredToken,
  setStoredToken,
  StudentApplicationItem,
  updateStudentApplication,
} from "@/lib/api";

const STATUSES = [
  "interested",
  "saved",
  "preparing",
  "applied",
  "assessment_pending",
  "interview_scheduled",
  "selected",
  "rejected",
  "withdrawn",
];

export default function ApplicationsTrackerPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Student");
  const [userEmail, setUserEmail] = useState("");
  const [apps, setApps] = useState<StudentApplicationItem[]>([]);
  const [view, setView] = useState<"kanban" | "table">("kanban");

  const [title, setTitle] = useState("");
  const [orgName, setOrgName] = useState("");
  const [appUrl, setAppUrl] = useState("");
  const [deadline, setDeadline] = useState("");
  const [status, setStatus] = useState("preparing");

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    fetchStudentProfile(token)
      .then((p) => {
        setUserName(p.full_name);
        setUserEmail(p.email);
      })
      .catch(() => {});

    fetchStudentApplications(token).then(setApps).catch(() => {});
  }, [router]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    const token = getStoredToken();
    if (!token || !title.trim() || !orgName.trim()) return;
    const created = await createStudentApplication(token, {
      title: title.trim(),
      organization_name: orgName.trim(),
      application_url: appUrl.trim() || null,
      deadline_at: deadline ? new Date(deadline).toISOString() : null,
      status,
    });
    setApps((prev) => [created, ...prev]);
    setTitle("");
    setOrgName("");
    setAppUrl("");
    setDeadline("");
  }

  async function handleStatusChange(appId: string, nextStatus: string) {
    const token = getStoredToken();
    if (!token) return;
    const updated = await updateStudentApplication(token, appId, { status: nextStatus });
    setApps((prev) => prev.map((a) => (a.id === appId ? updated : a)));
  }

  return (
    <StudentShell
      title="Application Tracker"
      breadcrumb="Applications"
      userName={userName}
      userEmail={userEmail}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setView("kanban")}
            className={view === "kanban" ? "primary-button" : "outline-button"}
          >
            Kanban View
          </button>
          <button
            type="button"
            onClick={() => setView("table")}
            className={view === "table" ? "primary-button" : "outline-button"}
          >
            Table View
          </button>
        </div>
      </div>

      <form onSubmit={handleCreate} className="stat-card mb-6 grid gap-3 sm:grid-cols-5">
        <input
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          placeholder="Role / Opportunity title"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          required
        />
        <input
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          placeholder="Organization / Company"
          value={orgName}
          onChange={(e) => setOrgName(e.target.value)}
          required
        />
        <input
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          placeholder="Application URL (optional)"
          value={appUrl}
          onChange={(e) => setAppUrl(e.target.value)}
        />
        <input
          type="date"
          className="rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          value={deadline}
          onChange={(e) => setDeadline(e.target.value)}
        />
        <div className="flex gap-2">
          <select
            className="flex-1 rounded-lg border border-[var(--line)] px-2 py-2 text-xs"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {s.replaceAll("_", " ")}
              </option>
            ))}
          </select>
          <button type="submit" className="primary-button">
            Add
          </button>
        </div>
      </form>

      {view === "kanban" ? (
        <div className="grid gap-4 md:grid-cols-3 lg:grid-cols-4">
          {["saved", "preparing", "applied", "interview_scheduled"].map((col) => (
            <div key={col} className="stat-card space-y-2">
              <div className="text-xs font-bold uppercase tracking-wider text-[var(--muted)]">
                {col.replaceAll("_", " ")} (
                {apps.filter((a) => a.status === col).length})
              </div>
              {apps
                .filter((a) => a.status === col)
                .map((a) => (
                  <div
                    key={a.id}
                    className="rounded-lg border border-[var(--line)] p-3 text-xs space-y-2"
                  >
                    <div className="font-bold">{a.title}</div>
                    <div className="text-[var(--muted)]">{a.organization_name}</div>
                    <select
                      className="w-full rounded border border-[var(--line)] px-2 py-1 text-[11px]"
                      value={a.status}
                      onChange={(e) => handleStatusChange(a.id, e.target.value)}
                    >
                      {STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {s.replaceAll("_", " ")}
                        </option>
                      ))}
                    </select>
                  </div>
                ))}
            </div>
          ))}
        </div>
      ) : (
        <div className="stat-card overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--line)] text-[var(--muted)]">
                <th className="py-2">Title</th>
                <th className="py-2">Organization</th>
                <th className="py-2">Deadline</th>
                <th className="py-2">Status</th>
                <th className="py-2">Actions</th>
              </tr>
            </thead>
            <tbody>
              {apps.map((a) => (
                <tr key={a.id} className="border-b border-[var(--line)]">
                  <td className="py-2 font-semibold">{a.title}</td>
                  <td className="py-2">{a.organization_name}</td>
                  <td className="py-2">
                    {a.deadline_at ? new Date(a.deadline_at).toLocaleDateString() : "—"}
                  </td>
                  <td className="py-2">
                    <select
                      className="rounded border border-[var(--line)] px-2 py-1 text-xs"
                      value={a.status}
                      onChange={(e) => handleStatusChange(a.id, e.target.value)}
                    >
                      {STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {s.replaceAll("_", " ")}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="py-2">
                    <button
                      type="button"
                      className="text-red-600 hover:underline"
                      onClick={async () => {
                        const token = getStoredToken();
                        if (!token) return;
                        await deleteStudentApplication(token, a.id);
                        setApps((prev) => prev.filter((row) => row.id !== a.id));
                      }}
                    >
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </StudentShell>
  );
}
