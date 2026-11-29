"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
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
      router.push("/team");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to register");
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
              HYDERABAD PILOT · B2B SAAS
            </small>
          </div>
        </div>

        <h1 className="text-xl font-bold text-[#1b2943] mb-1">Create your account</h1>
        <p className="text-xs text-[#748097] mb-6">
          Start with your company workspace to manage Company DNA and tender eligibility.
        </p>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-[#39445a] mb-1" htmlFor="fullName">
              Full name
            </label>
            <input
              id="fullName"
              type="text"
              required
              minLength={2}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Priya Sharma"
              className="w-full h-10 px-3 rounded-lg border border-[#e8ebf1] text-xs focus:outline-none focus:border-[#6558d3]"
            />
          </div>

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
              placeholder="priya@acme-it.in"
              className="w-full h-10 px-3 rounded-lg border border-[#e8ebf1] text-xs focus:outline-none focus:border-[#6558d3]"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#39445a] mb-1" htmlFor="orgName">
              Organization name
            </label>
            <input
              id="orgName"
              type="text"
              value={organizationName}
              onChange={(e) => setOrganizationName(e.target.value)}
              placeholder="Acme Technologies Pvt Ltd"
              className="w-full h-10 px-3 rounded-lg border border-[#e8ebf1] text-xs focus:outline-none focus:border-[#6558d3]"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#39445a] mb-1" htmlFor="password">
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
              className="w-full h-10 px-3 rounded-lg border border-[#e8ebf1] text-xs focus:outline-none focus:border-[#6558d3]"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="primary-button w-full justify-center cursor-pointer disabled:opacity-60"
          >
            {submitting ? "Creating workspace..." : "Create account"}
          </button>
        </form>

        <div className="mt-5 pt-4 border-t border-[#e8ebf1] flex items-center justify-between text-xs text-[#748097]">
          <Link href="/" className="hover:text-[#18233b]">
            Back to overview
          </Link>
          <Link href="/login" className="font-semibold text-[#6558d3] hover:underline">
            Already have an account? Sign in
          </Link>
        </div>
      </div>
    </main>
  );
}
