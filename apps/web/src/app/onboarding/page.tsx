"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  fetchStudentProfile,
  getStoredToken,
  setStoredToken,
  submitStudentOnboarding,
} from "@/lib/api";

const DEGREE_OPTIONS = ["B.Tech", "B.E.", "BCA", "MCA", "B.Sc", "M.Sc", "Diploma", "MBA", "Other"];
const BRANCH_OPTIONS = [
  "CSE",
  "CSE AI & ML",
  "CSE Data Science",
  "IT",
  "ECE",
  "EEE",
  "Mechanical",
  "Civil",
  "Other",
];
const INTEREST_OPTIONS = [
  "Software development",
  "AI and machine learning",
  "Data science",
  "Full-stack development",
  "Android development",
  "Cybersecurity",
  "Cloud computing",
  "Research",
  "Product management",
  "Business and entrepreneurship",
];
const OPPORTUNITY_TYPES = [
  "Internship",
  "Full-time job",
  "Hackathons",
  "Scholarships",
  "Research",
  "Higher education",
];
const WORK_MODES = ["remote", "onsite", "hybrid"];

export default function StudentOnboardingPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Student");
  const [userEmail, setUserEmail] = useState("");
  const [step, setStep] = useState(1);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [headline, setHeadline] = useState("");
  const [currentLocation, setCurrentLocation] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [linkedinUrl, setLinkedinUrl] = useState("");
  const [portfolioUrl, setPortfolioUrl] = useState("");

  const [collegeName, setCollegeName] = useState("");
  const [university, setUniversity] = useState("");
  const [degree, setDegree] = useState("B.Tech");
  const [branch, setBranch] = useState("CSE");
  const [currentYear, setCurrentYear] = useState("3");
  const [currentSemester, setCurrentSemester] = useState("6");
  const [graduationYear, setGraduationYear] = useState("2027");
  const [cgpa, setCgpa] = useState("");

  const [skillsInput, setSkillsInput] = useState("Python, React, SQL");
  const [interests, setInterests] = useState<string[]>(["Software development"]);
  const [oppTypes, setOppTypes] = useState<string[]>(["Internship", "Hackathons"]);
  const [workModes, setWorkModes] = useState<string[]>(["remote", "hybrid"]);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    fetchStudentProfile(token)
      .then((res) => {
        setUserName(res.full_name);
        setUserEmail(res.email);
        if (res.profile.headline) setHeadline(res.profile.headline);
        if (res.profile.current_location) setCurrentLocation(res.profile.current_location);
        if (res.profile.github_url) setGithubUrl(res.profile.github_url);
        if (res.profile.linkedin_url) setLinkedinUrl(res.profile.linkedin_url);
        if (res.profile.portfolio_url) setPortfolioUrl(res.profile.portfolio_url);
        if (res.academic.college_name) setCollegeName(res.academic.college_name);
        if (res.academic.university) setUniversity(res.academic.university);
        if (res.academic.degree) setDegree(res.academic.degree);
        if (res.academic.branch) setBranch(res.academic.branch);
      })
      .catch(() => {
        setStoredToken(null);
        router.replace("/login");
      });
  }, [router]);

  function toggleItem(list: string[], value: string, setter: (next: string[]) => void) {
    setter(list.includes(value) ? list.filter((item) => item !== value) : [...list, value]);
  }

  async function handleFinish(e: React.FormEvent) {
    e.preventDefault();
    const token = getStoredToken();
    if (!token) return;
    setSaving(true);
    setError(null);
    try {
      const parsedSkills = skillsInput
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
        .map((name) => ({ name, category: "language", proficiency: "intermediate" }));

      await submitStudentOnboarding(token, {
        profile: {
          headline,
          current_location: currentLocation,
          github_url: githubUrl || null,
          linkedin_url: linkedinUrl || null,
          portfolio_url: portfolioUrl || null,
        },
        academic: {
          college_name: collegeName,
          university,
          degree,
          branch,
          current_year: currentYear ? Number(currentYear) : null,
          current_semester: currentSemester ? Number(currentSemester) : null,
          graduation_year: graduationYear ? Number(graduationYear) : null,
          cgpa_or_percentage: cgpa ? Number(cgpa) : null,
        },
        preferences: {
          interests,
          preferred_opportunity_types: oppTypes,
          preferred_work_modes: workModes,
        },
        skills: parsedSkills,
      });
      router.push("/dashboard");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save onboarding");
    } finally {
      setSaving(false);
    }
  }

  return (
    <StudentShell
      title="Student Onboarding"
      breadcrumb="Onboarding"
      userName={userName}
      userEmail={userEmail}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      <div className="stat-card max-w-3xl">
        <div className="mb-5 flex items-center justify-between border-b border-[var(--line)] pb-4">
          <span className="text-xs font-bold uppercase tracking-wider text-[var(--muted)]">
            Step {step} of 3
          </span>
          <div className="flex gap-2">
            {[1, 2, 3].map((n) => (
              <button
                key={n}
                type="button"
                onClick={() => setStep(n)}
                className={`rounded-md px-3 py-1 text-xs font-semibold ${
                  step === n
                    ? "bg-[var(--purple)] text-white"
                    : "border border-[var(--line)] text-[var(--muted)]"
                }`}
              >
                {n === 1 ? "Personal" : n === 2 ? "Academic" : "Skills & Goals"}
              </button>
            ))}
          </div>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleFinish} className="space-y-4">
          {step === 1 && (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block text-xs font-semibold">
                  Profile Headline
                  <input
                    className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
                    placeholder="e.g. Pre-final Year CSE AI/ML Student"
                    value={headline}
                    onChange={(e) => setHeadline(e.target.value)}
                  />
                </label>
                <label className="block text-xs font-semibold">
                  Current City / Location
                  <input
                    className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
                    placeholder="e.g. Hyderabad, Telangana"
                    value={currentLocation}
                    onChange={(e) => setCurrentLocation(e.target.value)}
                  />
                </label>
              </div>
              <div className="grid gap-4 sm:grid-cols-3">
                <label className="block text-xs font-semibold">
                  GitHub URL
                  <input
                    className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
                    placeholder="https://github.com/..."
                    value={githubUrl}
                    onChange={(e) => setGithubUrl(e.target.value)}
                  />
                </label>
                <label className="block text-xs font-semibold">
                  LinkedIn URL
                  <input
                    className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
                    placeholder="https://linkedin.com/in/..."
                    value={linkedinUrl}
                    onChange={(e) => setLinkedinUrl(e.target.value)}
                  />
                </label>
                <label className="block text-xs font-semibold">
                  Portfolio URL
                  <input
                    className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
                    placeholder="https://..."
                    value={portfolioUrl}
                    onChange={(e) => setPortfolioUrl(e.target.value)}
                  />
                </label>
              </div>
              <div className="flex justify-end">
                <button type="button" className="primary-button" onClick={() => setStep(2)}>
                  Continue to Academic Details
                </button>
              </div>
            </>
          )}

          {step === 2 && (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block text-xs font-semibold">
                  College Name
                  <input
                    className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
                    placeholder="e.g. IIIT Hyderabad / JNTU"
                    value={collegeName}
                    onChange={(e) => setCollegeName(e.target.value)}
                  />
                </label>
                <label className="block text-xs font-semibold">
                  University
                  <input
                    className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
                    placeholder="e.g. Osmania University"
                    value={university}
                    onChange={(e) => setUniversity(e.target.value)}
                  />
                </label>
                <label className="block text-xs font-semibold">
                  Degree
                  <select
                    className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
                    value={degree}
                    onChange={(e) => setDegree(e.target.value)}
                  >
                    {DEGREE_OPTIONS.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block text-xs font-semibold">
                  Branch / Department
                  <select
                    className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
                    value={branch}
                    onChange={(e) => setBranch(e.target.value)}
                  >
                    {BRANCH_OPTIONS.map((b) => (
                      <option key={b} value={b}>
                        {b}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block text-xs font-semibold">
                  Current Year
                  <input
                    type="number"
                    min={1}
                    max={6}
                    className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
                    value={currentYear}
                    onChange={(e) => setCurrentYear(e.target.value)}
                  />
                </label>
                <label className="block text-xs font-semibold">
                  Current Semester
                  <input
                    type="number"
                    min={1}
                    max={12}
                    className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
                    value={currentSemester}
                    onChange={(e) => setCurrentSemester(e.target.value)}
                  />
                </label>
                <label className="block text-xs font-semibold">
                  Graduation Year
                  <input
                    type="number"
                    min={2020}
                    max={2035}
                    className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
                    value={graduationYear}
                    onChange={(e) => setGraduationYear(e.target.value)}
                  />
                </label>
                <label className="block text-xs font-semibold">
                  CGPA / Percentage
                  <input
                    type="number"
                    step="0.01"
                    className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
                    placeholder="e.g. 8.5"
                    value={cgpa}
                    onChange={(e) => setCgpa(e.target.value)}
                  />
                </label>
              </div>
              <div className="flex justify-between">
                <button type="button" className="outline-button" onClick={() => setStep(1)}>
                  Back
                </button>
                <button type="button" className="primary-button" onClick={() => setStep(3)}>
                  Continue to Skills &amp; Goals
                </button>
              </div>
            </>
          )}

          {step === 3 && (
            <>
              <label className="block text-xs font-semibold">
                Skills (comma-separated)
                <input
                  className="mt-1 w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm"
                  value={skillsInput}
                  onChange={(e) => setSkillsInput(e.target.value)}
                />
              </label>

              <div>
                <span className="block text-xs font-semibold">Career Interests</span>
                <div className="mt-2 flex flex-wrap gap-2">
                  {INTEREST_OPTIONS.map((item) => (
                    <button
                      key={item}
                      type="button"
                      onClick={() => toggleItem(interests, item, setInterests)}
                      className={`rounded-full px-3 py-1 text-xs ${
                        interests.includes(item)
                          ? "bg-[var(--purple)] text-white"
                          : "border border-[var(--line)] text-[var(--muted)]"
                      }`}
                    >
                      {item}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <span className="block text-xs font-semibold">Opportunity Preferences</span>
                <div className="mt-2 flex flex-wrap gap-2">
                  {OPPORTUNITY_TYPES.map((item) => (
                    <button
                      key={item}
                      type="button"
                      onClick={() => toggleItem(oppTypes, item, setOppTypes)}
                      className={`rounded-full px-3 py-1 text-xs ${
                        oppTypes.includes(item)
                          ? "bg-[var(--green)] text-white"
                          : "border border-[var(--line)] text-[var(--muted)]"
                      }`}
                    >
                      {item}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <span className="block text-xs font-semibold">Work Modes</span>
                <div className="mt-2 flex flex-wrap gap-2">
                  {WORK_MODES.map((mode) => (
                    <button
                      key={mode}
                      type="button"
                      onClick={() => toggleItem(workModes, mode, setWorkModes)}
                      className={`rounded-full px-3 py-1 text-xs capitalize ${
                        workModes.includes(mode)
                          ? "bg-[var(--blue)] text-white"
                          : "border border-[var(--line)] text-[var(--muted)]"
                      }`}
                    >
                      {mode}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex justify-between pt-2">
                <button type="button" className="outline-button" onClick={() => setStep(2)}>
                  Back
                </button>
                <button type="submit" disabled={saving} className="primary-button">
                  {saving ? "Saving..." : "Complete Onboarding"}
                </button>
              </div>
            </>
          )}
        </form>
      </div>
    </StudentShell>
  );
}
