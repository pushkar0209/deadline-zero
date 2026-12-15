"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  AutopilotStatusData,
  fetchAutopilotStatus,
  fetchStudentProfile,
  getStoredToken,
  runAutopilotNow,
  setStoredToken,
  updateAutopilotRules,
} from "@/lib/api";

export default function AutopilotPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Student");
  const [userRole, setUserRole] = useState("student");
  const [statusData, setStatusData] = useState<AutopilotStatusData | null>(null);
  const [minMatch, setMinMatch] = useState(65);
  const [isEnabled, setIsEnabled] = useState(true);
  const [notifyOnMatch, setNotifyOnMatch] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [running, setRunning] = useState(false);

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
    fetchAutopilotStatus(token)
      .then((res) => {
        setStatusData(res);
        setMinMatch(res.rule.min_match_score);
        setIsEnabled(res.rule.is_enabled);
        setNotifyOnMatch(res.rule.notify_on_match);
      })
      .catch(() => {});
  }, [router]);

  return (
    <StudentShell
      title="Opportunity Autopilot"
      breadcrumb="Autopilot"
      userName={userName}
      userRole={userRole}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      {notice && <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">{notice}</div>}

      <div className="focus-banner mb-6">
        <div className="focus-copy">
          <strong>Human Approval Policy Active</strong>
          <p>
            {statusData?.human_approval_policy ||
              "Autopilot discovers, scores, prepares checklists, and notifies — never submits applications or paid registrations without your explicit action."}
          </p>
        </div>
        <button
          type="button"
          disabled={running}
          className="primary-button"
          onClick={async () => {
            const token = getStoredToken();
            if (!token) return;
            setRunning(true);
            try {
              const res = await runAutopilotNow(token);
              setNotice(res.summary);
              setStatusData(await fetchAutopilotStatus(token));
            } finally {
              setRunning(false);
            }
          }}
        >
          {running ? "Running..." : "Run Autopilot Now"}
        </button>
      </div>

      <div className="stat-card mb-6 space-y-3 text-xs">
        <h2 className="text-sm font-bold">Automation Rules</h2>
        <div className="flex flex-wrap items-center gap-4">
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={isEnabled} onChange={(e) => setIsEnabled(e.target.checked)} />
            Autopilot Enabled
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={notifyOnMatch} onChange={(e) => setNotifyOnMatch(e.target.checked)} />
            Notify on High Match
          </label>
          <label className="flex items-center gap-2">
            Min Match %
            <input
              type="number"
              min={0}
              max={100}
              className="w-20 rounded-lg border border-[var(--line)] px-2 py-1"
              value={minMatch}
              onChange={(e) => setMinMatch(Number(e.target.value))}
            />
          </label>
          <button
            type="button"
            className="outline-button"
            onClick={async () => {
              const token = getStoredToken();
              if (!token) return;
              await updateAutopilotRules(token, {
                is_enabled: isEnabled,
                categories: statusData?.rule?.categories || ["internships", "hackathons", "scholarships"],
                preferred_work_modes: statusData?.rule?.preferred_work_modes || [],
                target_roles: statusData?.rule?.target_roles || [],
                min_match_score: minMatch,
                auto_sync_calendar: false,
                notify_on_match: notifyOnMatch,
              });
              setNotice("Autopilot rules saved.");
            }}
          >
            Save Rules
          </button>
        </div>
      </div>

      <div className="stat-card space-y-2 text-xs">
        <h2 className="text-sm font-bold">Recent Autopilot Runs</h2>
        {(statusData?.runs || []).length === 0 ? (
          <p className="text-[var(--muted)]">No Autopilot runs yet. Click &quot;Run Autopilot Now&quot; above.</p>
        ) : (
          statusData?.runs.map((r) => (
            <div key={r.id} className="flex flex-wrap justify-between border-t border-[var(--line)] pt-2">
              <span>{r.summary}</span>
              <span className="text-[var(--muted)]">{new Date(r.ran_at).toLocaleString()}</span>
            </div>
          ))
        )}
      </div>
    </StudentShell>
  );
}
