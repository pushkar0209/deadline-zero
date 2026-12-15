"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  disconnectGitHub,
  disconnectGoogle,
  fetchGitHubStatus,
  fetchGoogleStatus,
  fetchStudentProfile,
  getGitHubConnectUrl,
  getGoogleConnectUrl,
  getStoredToken,
  setStoredToken,
  syncGitHubNow,
  updateGitHubPortfolio,
} from "@/lib/api";

export default function ConnectedAccountsPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Student");
  const [userRole, setUserRole] = useState("student");
  const [google, setGoogle] = useState<Awaited<ReturnType<typeof fetchGoogleStatus>> | null>(null);
  const [github, setGithub] = useState<Awaited<ReturnType<typeof fetchGitHubStatus>> | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function loadAll(token: string) {
    const [g, gh] = await Promise.all([fetchGoogleStatus(token), fetchGitHubStatus(token)]);
    setGoogle(g);
    setGithub(gh);
  }

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    fetchStudentProfile(token)
      .then((p) => {
        setUserName(p.full_name);
        setUserRole(p.role);
      })
      .catch(() => {});
    Promise.all([fetchGoogleStatus(token), fetchGitHubStatus(token)])
      .then(([g, gh]) => {
        setGoogle(g);
        setGithub(gh);
      })
      .catch(() => {});
  }, [router]);

  return (
    <StudentShell
      title="Connected Accounts & Portfolio"
      breadcrumb="Connected Accounts"
      userName={userName}
      userRole={userRole}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      {error && <div className="mb-4 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">{error}</div>}
      {notice && <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">{notice}</div>}

      <div className="grid gap-6 lg:grid-cols-2 mb-6">
        {/* Google Calendar Card */}
        <div className="stat-card space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-sm font-bold">Google Calendar</h2>
              <p className="text-xs text-[var(--muted)]">
                Consent-based deadline, interview, and hackathon event synchronization.
              </p>
            </div>
            <span className={`status-pill ${google?.connected ? "green" : "amber"}`}>
              {google?.connected ? "Connected" : "Not Connected"}
            </span>
          </div>

          {google?.connected ? (
            <div className="space-y-3 text-xs">
              <div>Account: <strong>{google.google_email || "Primary Google Calendar"}</strong></div>
              <div>Synced Events: <strong>{google.events.length}</strong></div>
              <button
                type="button"
                className="outline-button"
                onClick={async () => {
                  const token = getStoredToken();
                  if (!token) return;
                  await disconnectGoogle(token);
                  setNotice("Google Calendar disconnected.");
                  await loadAll(token);
                }}
              >
                Disconnect Google Calendar
              </button>
            </div>
          ) : (
            <div className="space-y-3">
              <button
                type="button"
                className="primary-button"
                onClick={async () => {
                  const token = getStoredToken();
                  if (!token) return;
                  setError(null);
                  try {
                    const res = await getGoogleConnectUrl(token);
                    window.location.href = res.authorize_url;
                  } catch (err: unknown) {
                    setError(err instanceof Error ? err.message : "Google OAuth unavailable");
                  }
                }}
              >
                Connect Google Calendar
              </button>
              {google && !google.oauth_configured && (
                <p className="text-[11px] text-[var(--muted)]">
                  Server note: Set <code>GOOGLE_CLIENT_ID</code>, <code>GOOGLE_CLIENT_SECRET</code>, and <code>GOOGLE_REDIRECT_URI</code> on Render to enable OAuth.
                </p>
              )}
            </div>
          )}
        </div>

        {/* GitHub Card */}
        <div className="stat-card space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-sm font-bold">GitHub Profile &amp; Repositories</h2>
              <p className="text-xs text-[var(--muted)]">
                Read-only public profile &amp; repository sync for skill evidence and portfolio cards.
              </p>
            </div>
            <span className={`status-pill ${github?.connected ? "green" : "amber"}`}>
              {github?.connected ? `@${github.github_username}` : "Not Connected"}
            </span>
          </div>

          {github?.connected ? (
            <div className="space-y-3 text-xs">
              <div>Public Repositories: <strong>{github.public_repos_count}</strong> · Followers: <strong>{github.followers_count}</strong></div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  className="primary-button"
                  onClick={async () => {
                    const token = getStoredToken();
                    if (!token) return;
                    const res = await syncGitHubNow(token);
                    setNotice(`Synced ${res.repositories_synced} repositories and inferred ${res.skills_inferred} skills.`);
                    await loadAll(token);
                  }}
                >
                  Sync GitHub Now
                </button>
                <button
                  type="button"
                  className="outline-button"
                  onClick={async () => {
                    const token = getStoredToken();
                    if (!token) return;
                    await disconnectGitHub(token);
                    setNotice("GitHub disconnected.");
                    await loadAll(token);
                  }}
                >
                  Disconnect GitHub
                </button>
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              <button
                type="button"
                className="primary-button"
                onClick={async () => {
                  const token = getStoredToken();
                  if (!token) return;
                  setError(null);
                  try {
                    const res = await getGitHubConnectUrl(token);
                    window.location.href = res.authorize_url;
                  } catch (err: unknown) {
                    setError(err instanceof Error ? err.message : "GitHub OAuth unavailable");
                  }
                }}
              >
                Connect GitHub
              </button>
              {github && !github.oauth_configured && (
                <p className="text-[11px] text-[var(--muted)]">
                  Server note: Set <code>GITHUB_CLIENT_ID</code>, <code>GITHUB_CLIENT_SECRET</code>, and <code>GITHUB_REDIRECT_URI</code> on Render to enable OAuth.
                </p>
              )}
            </div>
          )}
        </div>
      </div>

      {github && github.inferred_skills.length > 0 && (
        <div className="stat-card mb-6 space-y-3">
          <h2 className="text-sm font-bold">GitHub-Inferred Skill Evidence (Distinguished from Self-Declared)</h2>
          <div className="flex flex-wrap gap-2">
            {github.inferred_skills.map((sk) => (
              <span key={sk.skill_name} className="status-pill blue">
                {sk.skill_name} · {sk.repo_count} repo(s)
              </span>
            ))}
          </div>
        </div>
      )}

      {github && github.repositories.length > 0 && (
        <div className="stat-card space-y-3">
          <h2 className="text-sm font-bold">Project Portfolio Generator</h2>
          {github.repositories.map((repo) => (
            <div key={repo.id} className="rounded-xl border border-[var(--line)] p-3 text-xs space-y-2">
              <div className="flex items-center justify-between">
                <strong>{repo.name} ({repo.primary_language || "Code"})</strong>
                <span>★ {repo.stars_count}</span>
              </div>
              <p className="text-[var(--muted)]">{repo.portfolio_summary}</p>
              <button
                type="button"
                className="outline-button"
                onClick={async () => {
                  const token = getStoredToken();
                  if (!token) return;
                  await updateGitHubPortfolio(token, repo.id, {
                    portfolio_summary: repo.portfolio_summary || repo.description || repo.name,
                    is_published_to_portfolio: !repo.is_published_to_portfolio,
                  });
                  await loadAll(token);
                }}
              >
                {repo.is_published_to_portfolio ? "Unpublish from Portfolio" : "Approve & Publish to Portfolio"}
              </button>
            </div>
          ))}
        </div>
      )}
    </StudentShell>
  );
}
