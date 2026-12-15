"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  addStudentSkill,
  deleteStudentDocument,
  deleteStudentSkill,
  downloadAuthorizedFile,
  fetchStudentProfile,
  getStoredToken,
  setStoredToken,
  StudentFullProfileResponse,
  updateAcademicProfile,
  updateStudentProfile,
  uploadStudentDocument,
} from "@/lib/api";

export default function StudentProfilePage() {
  const router = useRouter();
  const [profile, setProfile] = useState<StudentFullProfileResponse | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [headline, setHeadline] = useState("");
  const [location, setLocation] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [linkedinUrl, setLinkedinUrl] = useState("");
  const [collegeName, setCollegeName] = useState("");
  const [degree, setDegree] = useState("");
  const [branch, setBranch] = useState("");
  const [cgpa, setCgpa] = useState("");

  const [skillName, setSkillName] = useState("");
  const [skillCategory, setSkillCategory] = useState("language");

  const [docTitle, setDocTitle] = useState("");
  const [docType, setDocType] = useState("resume");
  const [docFile, setDocFile] = useState<File | null>(null);

  function applyProfile(res: StudentFullProfileResponse) {
    setProfile(res);
    setHeadline(res.profile.headline ?? "");
    setLocation(res.profile.current_location ?? "");
    setGithubUrl(res.profile.github_url ?? "");
    setLinkedinUrl(res.profile.linkedin_url ?? "");
    setCollegeName(res.academic.college_name ?? "");
    setDegree(res.academic.degree ?? "");
    setBranch(res.academic.branch ?? "");
    setCgpa(res.academic.cgpa_or_percentage ? String(res.academic.cgpa_or_percentage) : "");
  }

  async function loadProfile(token: string) {
    const res = await fetchStudentProfile(token);
    applyProfile(res);
  }

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    fetchStudentProfile(token)
      .then((res) => {
        setProfile(res);
        setHeadline(res.profile.headline ?? "");
        setLocation(res.profile.current_location ?? "");
        setGithubUrl(res.profile.github_url ?? "");
        setLinkedinUrl(res.profile.linkedin_url ?? "");
        setCollegeName(res.academic.college_name ?? "");
        setDegree(res.academic.degree ?? "");
        setBranch(res.academic.branch ?? "");
        setCgpa(res.academic.cgpa_or_percentage ? String(res.academic.cgpa_or_percentage) : "");
      })
      .catch(() => {
        setStoredToken(null);
        router.replace("/login");
      });
  }, [router]);

  async function handleSavePersonal(e: React.FormEvent) {
    e.preventDefault();
    const token = getStoredToken();
    if (!token) return;
    setError(null);
    setMessage(null);
    try {
      const updated = await updateStudentProfile(token, {
        headline,
        current_location: location,
        github_url: githubUrl || null,
        linkedin_url: linkedinUrl || null,
      });
      setProfile(updated);
      setMessage("Personal profile updated.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save profile");
    }
  }

  async function handleSaveAcademic(e: React.FormEvent) {
    e.preventDefault();
    const token = getStoredToken();
    if (!token) return;
    setError(null);
    setMessage(null);
    try {
      const updated = await updateAcademicProfile(token, {
        college_name: collegeName,
        degree,
        branch,
        cgpa_or_percentage: cgpa ? Number(cgpa) : null,
      });
      setProfile(updated);
      setMessage("Academic details updated.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save academic profile");
    }
  }

  async function handleAddSkill(e: React.FormEvent) {
    e.preventDefault();
    const token = getStoredToken();
    if (!token || !skillName.trim()) return;
    setError(null);
    try {
      await addStudentSkill(token, { name: skillName.trim(), category: skillCategory });
      setSkillName("");
      await loadProfile(token);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to add skill");
    }
  }

  async function handleUploadDoc(e: React.FormEvent) {
    e.preventDefault();
    const token = getStoredToken();
    if (!token || !docFile) return;
    setError(null);
    const fd = new FormData();
    fd.append("file", docFile);
    fd.append("title", docTitle.trim() || docFile.name);
    fd.append("doc_type", docType);
    try {
      await uploadStudentDocument(token, fd);
      setDocTitle("");
      setDocFile(null);
      await loadProfile(token);
      setMessage("Document uploaded securely.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Upload failed");
    }
  }

  return (
    <StudentShell
      title="Student Profile & Documents"
      breadcrumb="Profile"
      userName={profile?.full_name}
      userEmail={profile?.email}
      userRole={profile?.role}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      {message && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-700">
          {message}
        </div>
      )}
      {error && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
          {error}
        </div>
      )}

      <div className="focus-banner mb-6">
        <div className="focus-copy">
          <strong>Profile Completeness: {profile?.completeness_score ?? 0}%</strong>
          <p>
            {profile?.missing_sections.length
              ? `Next to complete: ${profile.missing_sections.join(" · ")}`
              : "Your student profile is 100% ready for matching."}
          </p>
          <div className="progress-track">
            <span style={{ width: `${profile?.completeness_score ?? 0}%` }} />
          </div>
        </div>
        <Link href="/onboarding" className="outline-button">
          Open Guided Onboarding
        </Link>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <form onSubmit={handleSavePersonal} className="stat-card space-y-3">
          <h2 className="text-sm font-bold">Personal &amp; Links</h2>
          <input
            className="w-full rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
            placeholder="Headline"
            value={headline}
            onChange={(e) => setHeadline(e.target.value)}
          />
          <input
            className="w-full rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
            placeholder="Current Location"
            value={location}
            onChange={(e) => setLocation(e.target.value)}
          />
          <input
            className="w-full rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
            placeholder="GitHub URL"
            value={githubUrl}
            onChange={(e) => setGithubUrl(e.target.value)}
          />
          <input
            className="w-full rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
            placeholder="LinkedIn URL"
            value={linkedinUrl}
            onChange={(e) => setLinkedinUrl(e.target.value)}
          />
          <button type="submit" className="primary-button">
            Save Personal Details
          </button>
        </form>

        <form onSubmit={handleSaveAcademic} className="stat-card space-y-3">
          <h2 className="text-sm font-bold">Academic Profile</h2>
          <input
            className="w-full rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
            placeholder="College Name"
            value={collegeName}
            onChange={(e) => setCollegeName(e.target.value)}
          />
          <input
            className="w-full rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
            placeholder="Degree (e.g. B.Tech)"
            value={degree}
            onChange={(e) => setDegree(e.target.value)}
          />
          <input
            className="w-full rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
            placeholder="Branch (e.g. CSE AI & ML)"
            value={branch}
            onChange={(e) => setBranch(e.target.value)}
          />
          <input
            className="w-full rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
            placeholder="CGPA or Percentage"
            value={cgpa}
            onChange={(e) => setCgpa(e.target.value)}
          />
          <button type="submit" className="primary-button">
            Save Academic Details
          </button>
        </form>

        <div className="stat-card space-y-3">
          <h2 className="text-sm font-bold">Skills ({profile?.skills.length ?? 0})</h2>
          <form onSubmit={handleAddSkill} className="flex gap-2">
            <input
              className="flex-1 rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
              placeholder="Add skill (e.g. FastAPI, TensorFlow)"
              value={skillName}
              onChange={(e) => setSkillName(e.target.value)}
            />
            <select
              className="rounded-lg border border-[var(--line)] px-2 py-2 text-xs"
              value={skillCategory}
              onChange={(e) => setSkillCategory(e.target.value)}
            >
              <option value="language">Language</option>
              <option value="framework">Framework</option>
              <option value="database">Database</option>
              <option value="tool">Tool</option>
              <option value="aiml">AI/ML</option>
              <option value="soft_skill">Soft Skill</option>
              <option value="certification">Certification</option>
            </select>
            <button type="submit" className="primary-button">
              Add
            </button>
          </form>
          <div className="flex flex-wrap gap-2">
            {profile?.skills.map((skill) => (
              <span
                key={skill.id}
                className="inline-flex items-center gap-2 rounded-full border border-[var(--line)] px-3 py-1 text-xs"
              >
                {skill.name}
                <button
                  type="button"
                  aria-label={`Remove ${skill.name}`}
                  onClick={async () => {
                    const token = getStoredToken();
                    if (!token) return;
                    await deleteStudentSkill(token, skill.id);
                    await loadProfile(token);
                  }}
                  className="text-red-500"
                >
                  ×
                </button>
              </span>
            ))}
          </div>
        </div>

        <div className="stat-card space-y-3">
          <h2 className="text-sm font-bold">Student Documents ({profile?.documents.length ?? 0})</h2>
          <form onSubmit={handleUploadDoc} className="space-y-2">
            <div className="flex gap-2">
              <input
                className="flex-1 rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
                placeholder="Document title (e.g. Resume 2026)"
                value={docTitle}
                onChange={(e) => setDocTitle(e.target.value)}
              />
              <select
                className="rounded-lg border border-[var(--line)] px-2 py-2 text-xs"
                value={docType}
                onChange={(e) => setDocType(e.target.value)}
              >
                <option value="resume">Resume</option>
                <option value="certificate">Certificate</option>
                <option value="transcript">Transcript</option>
                <option value="portfolio">Portfolio</option>
                <option value="academic">Academic</option>
              </select>
            </div>
            <input
              type="file"
              accept=".pdf,.docx,.png,.jpg,.jpeg"
              onChange={(e) => setDocFile(e.target.files?.[0] ?? null)}
              className="block w-full text-xs"
            />
            <button type="submit" disabled={!docFile} className="primary-button">
              Upload Document
            </button>
          </form>

          <div className="space-y-2 pt-2">
            {profile?.documents.map((doc) => (
              <div
                key={doc.id}
                className="flex items-center justify-between rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
              >
                <div>
                  <strong>{doc.title}</strong>
                  <div className="text-[var(--muted)]">
                    {doc.doc_type} · {doc.original_filename}
                  </div>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    className="outline-button"
                    onClick={async () => {
                      const token = getStoredToken();
                      if (!token) return;
                      await downloadAuthorizedFile(
                        token,
                        `/student/documents/${doc.id}/download`,
                        doc.original_filename || "document.pdf",
                      );
                    }}
                  >
                    Download
                  </button>
                  <button
                    type="button"
                    className="outline-button text-red-600"
                    onClick={async () => {
                      const token = getStoredToken();
                      if (!token) return;
                      await deleteStudentDocument(token, doc.id);
                      await loadProfile(token);
                    }}
                  >
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </StudentShell>
  );
}
