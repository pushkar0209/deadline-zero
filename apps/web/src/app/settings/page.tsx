"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  fetchStudentProfile,
  getStoredToken,
  setStoredToken,
  StudentFullProfileResponse,
  updateCareerPreferences,
} from "@/lib/api";

export default function StudentSettingsPage() {
  const router = useRouter();
  const [profile, setProfile] = useState<StudentFullProfileResponse | null>(null);
  const [dailyDigest, setDailyDigest] = useState(true);
  const [weeklySummary, setWeeklySummary] = useState(true);
  const [alertDays, setAlertDays] = useState("3");
  const [minStipend, setMinStipend] = useState("");
  const [relocation, setRelocation] = useState(true);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    fetchStudentProfile(token)
      .then((res) => {
        setProfile(res);
        setDailyDigest(res.preferences.notification_daily_digest);
        setWeeklySummary(res.preferences.notification_weekly_summary);
        setAlertDays(String(res.preferences.deadline_alert_days));
        setMinStipend(
          res.preferences.min_stipend_inr !== null ? String(res.preferences.min_stipend_inr) : "",
        );
        setRelocation(res.preferences.open_to_relocation);
      })
      .catch(() => {
        setStoredToken(null);
        router.replace("/login");
      });
  }, [router]);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    const token = getStoredToken();
    if (!token || !profile) return;
    const updated = await updateCareerPreferences(token, {
      interests: profile.preferences.interests,
      preferred_opportunity_types: profile.preferences.preferred_opportunity_types,
      preferred_work_modes: profile.preferences.preferred_work_modes,
      notification_daily_digest: dailyDigest,
      notification_weekly_summary: weeklySummary,
      deadline_alert_days: Number(alertDays) || 3,
      min_stipend_inr: minStipend ? Number(minStipend) : null,
      open_to_relocation: relocation,
    });
    setProfile(updated);
    setSavedMsg("Settings & notification preferences saved.");
  }

  return (
    <StudentShell
      title="Preferences & Notification Settings"
      breadcrumb="Settings"
      userName={profile?.full_name}
      userEmail={profile?.email}
      userRole={profile?.role}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      {savedMsg && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-700">
          {savedMsg}
        </div>
      )}
      <form onSubmit={handleSave} className="stat-card max-w-2xl space-y-4">
        <label className="flex items-center gap-2 text-xs font-semibold">
          <input
            type="checkbox"
            checked={dailyDigest}
            onChange={(e) => setDailyDigest(e.target.checked)}
          />
          Receive daily opportunity digest
        </label>
        <label className="flex items-center gap-2 text-xs font-semibold">
          <input
            type="checkbox"
            checked={weeklySummary}
            onChange={(e) => setWeeklySummary(e.target.checked)}
          />
          Receive weekly opportunity &amp; deadline summary
        </label>
        <label className="flex items-center gap-2 text-xs font-semibold">
          <input
            type="checkbox"
            checked={relocation}
            onChange={(e) => setRelocation(e.target.checked)}
          />
          Open to relocation for internships &amp; jobs
        </label>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block text-xs font-semibold">
            Deadline alert lead time (days)
            <input
              type="number"
              min={1}
              max={30}
              className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
              value={alertDays}
              onChange={(e) => setAlertDays(e.target.value)}
            />
          </label>
          <label className="block text-xs font-semibold">
            Minimum monthly stipend (INR)
            <input
              type="number"
              min={0}
              className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
              value={minStipend}
              onChange={(e) => setMinStipend(e.target.value)}
            />
          </label>
        </div>
        <button type="submit" className="primary-button">
          Save Preferences
        </button>
      </form>
    </StudentShell>
  );
}
