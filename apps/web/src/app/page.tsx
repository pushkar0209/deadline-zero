"use client";

import Link from "next/link";
import {
  ArrowRight,
  Bot,
  Briefcase,
  Calendar,
  CheckCircle2,
  Compass,
  FileSearch,
  GraduationCap,
  Kanban,
  Sparkles,
  Trophy,
  Users,
} from "lucide-react";
import { useSyncExternalStore } from "react";
import { ApiStatusPill } from "@/components/api-status-pill";
import { getStoredToken } from "@/lib/api";

const emptySubscribe = () => () => {};

const FEATURES = [
  {
    icon: Compass,
    title: "17 Opportunity Categories",
    description:
      "Internships, full-time roles, hackathons, scholarships, fellowships, research labs, workshops, and startup programs in one place.",
    accent: "text-indigo-600 bg-indigo-50",
  },
  {
    icon: Sparkles,
    title: "AI Eligibility & Match Scoring",
    description:
      "See your exact match percentage, satisfied requirements, missing skills, and eligibility status before applying.",
    accent: "text-emerald-600 bg-emerald-50",
  },
  {
    icon: FileSearch,
    title: "Resume Intelligence",
    description:
      "Upload PDF/DOCX or paste text to extract skills, spot missing JD keywords, and get ATS-oriented improvement checklists.",
    accent: "text-amber-600 bg-amber-50",
  },
  {
    icon: Kanban,
    title: "Kanban Application Tracker",
    description:
      "Move opportunities from Saved and Preparing through Applied, Assessment, Interview Scheduled, and Selected.",
    accent: "text-blue-600 bg-blue-50",
  },
  {
    icon: Calendar,
    title: "Smart Deadline Calendar",
    description:
      "Automated deadline alerts, assessment reminders, and priority countdowns so you never miss a closing window.",
    accent: "text-rose-600 bg-rose-50",
  },
  {
    icon: Bot,
    title: "AI Career Assistant & Teams",
    description:
      "Ask personalized questions backed by your real academic profile and form hackathon teams with project ideas.",
    accent: "text-violet-600 bg-violet-50",
  },
];

const DEGREES = [
  "B.Tech / B.E.",
  "BCA / MCA",
  "B.Sc / M.Sc",
  "MBA",
  "Diploma",
  "CSE · AI & ML · Data Science · IT · ECE · EEE · Mechanical · Civil",
];

export default function Home() {
  const signedIn = useSyncExternalStore(
    emptySubscribe,
    () => Boolean(getStoredToken()),
    () => false,
  );

  return (
    <div className="min-h-screen bg-[var(--paper)] text-[var(--ink)]">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-[var(--line)] bg-[var(--surface)]/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 md:px-8">
          <Link href="/" className="flex items-center gap-3 no-underline">
            <div className="brand-mark">
              D<span>Z</span>
            </div>
            <div>
              <strong className="block text-xs font-extrabold tracking-widest text-[var(--ink)]">
                DEADLINE ZERO
              </strong>
              <small className="block text-[9px] tracking-widest text-[var(--muted)]">
                STUDENT CAREER INTELLIGENCE
              </small>
            </div>
          </Link>

          <nav className="hidden items-center gap-6 text-xs font-semibold text-[var(--muted)] md:flex">
            <Link href="/opportunities" className="hover:text-[var(--purple)]">
              Opportunities
            </Link>
            <Link href="/internships" className="hover:text-[var(--purple)]">
              Internships
            </Link>
            <Link href="/hackathons" className="hover:text-[var(--purple)]">
              Hackathons
            </Link>
            <Link href="/scholarships" className="hover:text-[var(--purple)]">
              Scholarships
            </Link>
          </nav>

          <div className="flex items-center gap-3">
            <div className="hidden sm:block">
              <ApiStatusPill />
            </div>
            {signedIn ? (
              <Link href="/dashboard" className="primary-button">
                Open Dashboard <ArrowRight size={14} />
              </Link>
            ) : (
              <>
                <Link href="/login" className="outline-button">
                  Sign in
                </Link>
                <Link href="/signup" className="primary-button">
                  Get Started <ArrowRight size={14} />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-[var(--line)]">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 -top-24 h-96 bg-[radial-gradient(ellipse_at_top,rgba(99,91,255,0.16),transparent_65%)]"
        />
        <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 py-16 md:grid-cols-12 md:px-8 md:py-24">
          <div className="space-y-6 md:col-span-7">
            <div className="inline-flex items-center gap-2 rounded-full border border-[var(--line)] bg-[var(--surface)] px-3.5 py-1.5 text-[11px] font-bold text-[var(--purple)] shadow-xs">
              <Sparkles size={13} />
              <span>AI × Student Opportunity &amp; Career Intelligence</span>
            </div>

            <h1 className="text-4xl font-extrabold leading-[1.12] tracking-tight text-[var(--ink)] md:text-5xl">
              Every opportunity that matters.{" "}
              <span className="bg-gradient-to-r from-[#635bff] to-[#3b82f6] bg-clip-text text-transparent">
                Zero missed deadlines.
              </span>
            </h1>

            <p className="max-w-xl text-sm leading-relaxed text-[var(--muted)] md:text-base">
              DEADLINE ZERO brings together internships, jobs, hackathons, scholarships, research
              fellowships, and placement drives into one personalized workspace — with AI match
              scoring, resume intelligence, and automated deadline alerts.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link
                href={signedIn ? "/dashboard" : "/signup"}
                className="primary-button h-11 px-6 text-sm"
              >
                {signedIn ? "Go to My Dashboard" : "Create Free Student Profile"}
                <ArrowRight size={15} />
              </Link>
              <Link href="/opportunities" className="outline-button h-11 px-5 text-sm">
                Explore Opportunities
              </Link>
            </div>

            <div className="flex flex-wrap items-center gap-5 pt-2 text-xs text-[var(--muted)]">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 size={14} className="text-[var(--green)]" /> Verified source links
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 size={14} className="text-[var(--green)]" /> Branch &amp; CGPA matching
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 size={14} className="text-[var(--green)]" /> Light &amp; Dark mode
              </span>
            </div>
          </div>

          {/* Live Preview Card */}
          <div className="md:col-span-5">
            <div className="rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-5 shadow-[var(--shadow-md)] space-y-4">
              <div className="flex items-center justify-between border-b border-[var(--line)] pb-3">
                <div className="flex items-center gap-2.5">
                  <div className="workspace-avatar">AS</div>
                  <div>
                    <strong className="block text-xs font-bold">Student Intelligence Preview</strong>
                    <small className="block text-[10px] text-[var(--muted)]">
                      B.Tech CSE · Sem 6 · Python, React, ML
                    </small>
                  </div>
                </div>
                <span className="status-pill green">92% Match</span>
              </div>

              <div className="space-y-2.5">
                <div className="rounded-xl border border-[var(--line)] bg-[var(--surface-alt)] p-3.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="inline-flex items-center gap-1.5 font-bold">
                      <Briefcase size={13} className="text-[var(--purple)]" /> AI/ML Engineering Intern
                    </span>
                    <span className="status-pill amber">3 days left</span>
                  </div>
                  <p className="mt-1.5 text-[11px] text-[var(--muted)]">
                    Eligible · Python &amp; ML satisfied · Missing: Updated portfolio link
                  </p>
                </div>

                <div className="rounded-xl border border-[var(--line)] bg-[var(--surface-alt)] p-3.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="inline-flex items-center gap-1.5 font-bold">
                      <Trophy size={13} className="text-[var(--amber)]" /> National AI Hackathon
                    </span>
                    <span className="status-pill blue">Team Ready</span>
                  </div>
                  <p className="mt-1.5 text-[11px] text-[var(--muted)]">
                    Team size 2–4 · Remote &amp; On-site · ₹2,50,000 prize pool
                  </p>
                </div>

                <div className="rounded-xl border border-[var(--line)] bg-[var(--surface-alt)] p-3.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="inline-flex items-center gap-1.5 font-bold">
                      <GraduationCap size={13} className="text-[var(--green)]" /> STEM Merit Scholarship
                    </span>
                    <span className="status-pill green">Verified Source</span>
                  </div>
                  <p className="mt-1.5 text-[11px] text-[var(--muted)]">
                    CGPA 8.0+ satisfied · Deadline reminder scheduled
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Academic Coverage Strip */}
      <section className="border-b border-[var(--line)] bg-[var(--surface)]">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-4 md:px-8">
          <span className="text-[11px] font-bold uppercase tracking-wider text-[var(--muted)]">
            Built for students across India
          </span>
          <div className="flex flex-wrap gap-2">
            {DEGREES.map((item) => (
              <span
                key={item}
                className="rounded-full border border-[var(--line)] bg-[var(--surface-alt)] px-3 py-1 text-[11px] font-semibold text-[var(--ink)]"
              >
                {item}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* Feature Bento Grid */}
      <section className="mx-auto max-w-6xl px-5 py-16 md:px-8">
        <div className="mb-10 max-w-2xl space-y-2">
          <span className="eyebrow">PLATFORM CAPABILITIES</span>
          <h2 className="text-2xl font-extrabold tracking-tight md:text-3xl">
            Everything you need from discovery to offer letter
          </h2>
          <p className="text-sm text-[var(--muted)]">
            Stop juggling 15 tabs and spreadsheets. Track eligibility, resumes, teams, and
            deadlines in one unified student career OS.
          </p>
        </div>

        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((feat) => {
            const Icon = feat.icon;
            return (
              <div key={feat.title} className="stat-card flex flex-col justify-between gap-3">
                <div className="space-y-3">
                  <div className={`inline-flex h-10 w-10 items-center justify-center rounded-xl ${feat.accent}`}>
                    <Icon size={18} />
                  </div>
                  <h3 className="text-sm font-bold text-[var(--ink)]">{feat.title}</h3>
                  <p className="text-xs leading-relaxed text-[var(--muted)]">{feat.description}</p>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[var(--line)] bg-[var(--surface)]">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-6 text-xs text-[var(--muted)] md:px-8">
          <div className="flex items-center gap-2 font-semibold text-[var(--ink)]">
            <Users size={14} className="text-[var(--purple)]" />
            <span>DEADLINE ZERO — Never Miss an Opportunity. Never Miss a Deadline.</span>
          </div>
          <div className="flex items-center gap-5">
            <Link href="/opportunities" className="hover:text-[var(--purple)]">
              Discover
            </Link>
            <Link href="/assistant" className="hover:text-[var(--purple)]">
              AI Assistant
            </Link>
            <Link href="/resume" className="hover:text-[var(--purple)]">
              Resume Analyzer
            </Link>
            <Link href="/login" className="hover:text-[var(--purple)]">
              Sign in
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
