"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import {
  confirmPasswordReset,
  loginUser,
  requestPasswordReset,
  setStoredOrgId,
  setStoredToken,
} from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "reset_request" | "reset_confirm">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    setSubmitting(true);
    try {
      const result = await loginUser({ email, password });
      setStoredToken(result.access_token);
      if (result.memberships[0]) {
        setStoredOrgId(result.memberships[0].organization_id);
      }
      router.push("/");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to sign in");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleResetRequest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    setSubmitting(true);
    try {
      const res = await requestPasswordReset(email);
      if (res.reset_token) {
        setResetToken(res.reset_token);
        setNotice(`${res.message} Dev token pre-filled below.`);
      } else {
        setNotice(res.message);
      }
      setMode("reset_confirm");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to request password reset");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleResetConfirm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    setSubmitting(true);
    try {
      const res = await confirmPasswordReset(resetToken, newPassword);
      setNotice(`${res.message}. You can now sign in with your new password.`);
      setPassword("");
      setNewPassword("");
      setResetToken("");
      setMode("login");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to reset password");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="min-h-screen flex items-center justify-center p-6 bg-[#f7f8fb]">
      <div className="w-full max-w-md bg-white border border-[#e8ebf1] rounded-xl p-7 shadow-xs">
        <div className="flex items-center gap-3 mb-6">
          <div className="brand-mark">
            DZ<span>.</span>
          </div>
          <div>
            <strong className="block text-sm tracking-wider text-[#18233b]">DEADLINE ZERO</strong>
            <small className="text-[10px] tracking-widest text-[#98a1b2]">
              PROCUREMENT INTELLIGENCE
            </small>
          </div>
        </div>

        <h1 className="text-xl font-bold text-[#1b2943] mb-1">
          {mode === "login"
            ? "Sign in to your workspace"
            : mode === "reset_request"
              ? "Reset your password"
              : "Set a new password"}
        </h1>
        <p className="text-xs text-[#748097] mb-6">
          {mode === "login"
            ? "Access your organization's Company DNA, tender assessments, and team."
            : "Recover access securely using a single-use password reset token."}
        </p>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </div>
        )}
        {notice && (
          <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
            {notice}
          </div>
        )}

        {mode === "login" && (
          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-[#39445a] mb-1" htmlFor="email">
                Work email
              </label>
              <input
                id="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="founder@company.in"
                className="w-full h-10 px-3 rounded-lg border border-[#e8ebf1] text-xs focus:outline-none focus:border-[#6558d3]"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="text-xs font-semibold text-[#39445a]" htmlFor="password">
                  Password
                </label>
                <button
                  type="button"
                  onClick={() => {
                    setError(null);
                    setNotice(null);
                    setMode("reset_request");
                  }}
                  className="text-[11px] text-[#6558d3] hover:underline cursor-pointer"
                >
                  Forgot password?
                </button>
              </div>
              <input
                id="password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                className="w-full h-10 px-3 rounded-lg border border-[#e8ebf1] text-xs focus:outline-none focus:border-[#6558d3]"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="primary-button w-full justify-center cursor-pointer disabled:opacity-60"
            >
              {submitting ? "Signing in..." : "Sign in"}
            </button>
          </form>
        )}

        {mode === "reset_request" && (
          <form onSubmit={handleResetRequest} className="space-y-4">
            <div>
              <label
                className="block text-xs font-semibold text-[#39445a] mb-1"
                htmlFor="resetEmail"
              >
                Account email
              </label>
              <input
                id="resetEmail"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="founder@company.in"
                className="w-full h-10 px-3 rounded-lg border border-[#e8ebf1] text-xs"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="primary-button w-full justify-center cursor-pointer disabled:opacity-60"
            >
              {submitting ? "Issuing token..." : "Request reset token"}
            </button>
            <button
              type="button"
              onClick={() => setMode("login")}
              className="outline-button w-full justify-center cursor-pointer"
            >
              Back to sign in
            </button>
          </form>
        )}

        {mode === "reset_confirm" && (
          <form onSubmit={handleResetConfirm} className="space-y-4">
            <div>
              <label
                className="block text-xs font-semibold text-[#39445a] mb-1"
                htmlFor="resetTokenInput"
              >
                Reset token
              </label>
              <input
                id="resetTokenInput"
                type="text"
                required
                value={resetToken}
                onChange={(e) => setResetToken(e.target.value)}
                placeholder="Paste password reset token"
                className="w-full h-10 px-3 rounded-lg border border-[#e8ebf1] text-xs font-mono"
              />
            </div>
            <div>
              <label
                className="block text-xs font-semibold text-[#39445a] mb-1"
                htmlFor="newPasswordInput"
              >
                New password (min 8 characters)
              </label>
              <input
                id="newPasswordInput"
                type="password"
                required
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Enter new strong password"
                className="w-full h-10 px-3 rounded-lg border border-[#e8ebf1] text-xs"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="primary-button w-full justify-center cursor-pointer disabled:opacity-60"
            >
              {submitting ? "Updating..." : "Confirm password reset"}
            </button>
            <button
              type="button"
              onClick={() => setMode("login")}
              className="outline-button w-full justify-center cursor-pointer"
            >
              Back to sign in
            </button>
          </form>
        )}

        <div className="mt-5 pt-4 border-t border-[#e8ebf1] flex items-center justify-between text-xs text-[#748097]">
          <Link href="/" className="hover:text-[#18233b]">
            Back to overview
          </Link>
          <Link href="/signup" className="font-semibold text-[#6558d3] hover:underline">
            Create an account
          </Link>
        </div>
      </div>
    </main>
  );
}
