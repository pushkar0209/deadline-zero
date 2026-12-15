"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { ArrowRight, Sparkles } from "lucide-react";
import { registerUser, setStoredOrgId, setStoredToken } from "@/lib/api";

export default function SignupPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [organizationName, setOrganizationName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const result = await registerUser({
        full_name: fullName,
        email,
        password,
        organization_name: organizationName.trim() || undefined,
      });
      setStoredToken(result.access_token);
      if (result.memberships[0]) {
        setStoredOrgId(result.memberships[0].organization_id);
      }
      router.push("/onboarding");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to register");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="min-h-screen flex items-center justify-center p-6 bg-[radial-gradient(ellipse_at_top,rgba(99,91,255,0.14),transparent_55%),var(--paper)]">
      <div className="w-full max-w-md bg-[var(--surface)] border border-[var(--line)] rounded-2xl p-8 shadow-[var(--shadow-md)]">
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center gap-3">
            <div className="brand-mark">
              D<span>Z</span>
            </div>
            <div>
              <strong className="block text-sm font-extrabold tracking-wider text-[var(--ink)]">
                DEADLINE ZERO
              </strong>
              <small className="text-[9.5px] font-bold tracking-widest text-[var(--muted)]">
                STUDENT OPPORTUNITY INTELLIGENCE
              </small>
            </div>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-[rgba(99,91,255,0.1)] px-2.5 py-1 text-[10px] font-bold text-[var(--purple)]">
            <Sparkles size={11} /> Free
          </span>
        </div>

        <h1 className="text-2xl font-extrabold tracking-tight text-[var(--ink)] mb-1">
          Create your student account
        </h1>
        <p className="text-xs leading-relaxed text-[var(--muted)] mb-6">
          Build your academic profile to get personalized internship, hackathon, scholarship, and
          job matches.
        </p>

        {error && (
          <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-[var(--ink)] mb-1.5" htmlFor="fullName">
              Full name
            </label>
            <input
              id="fullName"
              type="text"
              required
              minLength={2}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Aarav Sharma"
              className="w-full h-10 px-3.5 rounded-xl border border-[var(--line)] text-xs focus:outline-none focus:border-[var(--purple)]"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[var(--ink)] mb-1.5" htmlFor="email">
              Student email
            </label>
            <input
              id="email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="aarav@college.edu.in"
              className="w-full h-10 px-3.5 rounded-xl border border-[var(--line)] text-xs focus:outline-none focus:border-[var(--purple)]"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[var(--ink)] mb-1.5" htmlFor="orgName">
              College or workspace (optional)
            </label>
            <input
              id="orgName"
              type="text"
              value={organizationName}
              onChange={(e) => setOrganizationName(e.target.value)}
              placeholder="IIIT Hyderabad"
              className="w-full h-10 px-3.5 rounded-xl border border-[var(--line)] text-xs focus:outline-none focus:border-[var(--purple)]"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[var(--ink)] mb-1.5" htmlFor="password">
              Password (min 8 characters)
            </label>
            <input
              id="password"
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Create a strong password"
              className="w-full h-10 px-3.5 rounded-xl border border-[var(--line)] text-xs focus:outline-none focus:border-[var(--purple)]"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="primary-button w-full h-11 justify-center cursor-pointer disabled:opacity-60"
          >
            {submitting ? "Creating account..." : "Create account & start onboarding"}
            {!submitting && <ArrowRight size={14} />}
          </button>
        </form>

        <div className="mt-6 pt-4 border-t border-[var(--line)] flex items-center justify-between text-xs text-[var(--muted)]">
          <Link href="/" className="hover:text-[var(--ink)]">
            Back to home
          </Link>
          <Link href="/login" className="font-semibold text-[var(--purple)] hover:underline">
            Already have an account? Sign in
          </Link>
        </div>
      </div>
    </main>
  );
}
