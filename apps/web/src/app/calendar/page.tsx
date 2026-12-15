"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  DeadlineCalendarEvent,
  fetchDeadlineCalendar,
  fetchStudentProfile,
  generateDeadlineReminders,
  getStoredToken,
  setStoredToken,
} from "@/lib/api";

export default function DeadlineCalendarPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Student");
  const [events, setEvents] = useState<DeadlineCalendarEvent[]>([]);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    fetchStudentProfile(token)
      .then((p) => setUserName(p.full_name))
      .catch(() => {});
    fetchDeadlineCalendar(token).then(setEvents).catch(() => {});
  }, [router]);

  return (
    <StudentShell
      title="Deadline Calendar & Alerts"
      breadcrumb="Calendar"
      userName={userName}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      <div className="mb-4 flex items-center justify-between">
        <p className="text-xs text-[var(--muted)]">
          All upcoming deadlines from your tracked applications and saved opportunities.
        </p>
        <button
          type="button"
          className="primary-button"
          onClick={async () => {
            const token = getStoredToken();
            if (!token) return;
            const res = await generateDeadlineReminders(token);
            setNotice(`Generated ${res.reminders_created} new deadline alert(s).`);
          }}
        >
          Sync Deadline Alerts
        </button>
      </div>

      {notice && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-700">
          {notice}
        </div>
      )}

      {events.length === 0 ? (
        <div className="stat-card text-xs text-[var(--muted)]">
          No upcoming deadlines in the next 60 days. Save opportunities or add applications to track
          deadlines here.
        </div>
      ) : (
        <div className="space-y-3">
          {events.map((ev) => (
            <div key={ev.id} className="stat-card flex items-center justify-between gap-4">
              <div>
                <div className="text-[10px] font-bold uppercase text-[var(--muted)]">
                  {ev.source_type.replaceAll("_", " ")} · {ev.status}
                </div>
                <div className="text-sm font-bold">{ev.title}</div>
                <div className="text-xs text-[var(--muted)]">{ev.organization}</div>
              </div>
              <div className="text-right text-xs">
                <div className="font-bold">
                  {ev.deadline_at ? new Date(ev.deadline_at).toLocaleString() : "TBD"}
                </div>
                {ev.url && (
                  <a
                    href={ev.url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-[var(--purple)] hover:underline"
                  >
                    Open Portal
                  </a>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </StudentShell>
  );
}
