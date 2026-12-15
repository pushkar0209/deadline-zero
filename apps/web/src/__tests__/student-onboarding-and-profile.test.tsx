import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import StudentOnboardingPage from "@/app/onboarding/page";
import StudentProfilePage from "@/app/profile/page";
import { setStoredToken } from "@/lib/api";

const mockPush = vi.fn();
const mockReplace = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush, replace: mockReplace }),
  usePathname: () => "/profile",
}));

const sampleFullProfile = {
  user_id: "u1",
  full_name: "Ananya Reddy",
  email: "ananya@college.edu.in",
  role: "student",
  completeness_score: 70,
  missing_sections: ["Upload a resume or academic certificate"],
  profile: {
    id: "p1",
    user_id: "u1",
    headline: "B.Tech CSE Student",
    bio: null,
    current_location: "Hyderabad",
    preferred_locations: [],
    github_url: "https://github.com/ananya",
    linkedin_url: null,
    portfolio_url: null,
    onboarding_completed: true,
    completeness_score: 70,
    updated_at: "2026-12-15T00:00:00Z",
  },
  academic: {
    id: "a1",
    user_id: "u1",
    college_name: "VNR VJIET",
    university: "JNTUH",
    degree: "B.Tech",
    branch: "CSE",
    current_year: 3,
    current_semester: 6,
    graduation_year: 2027,
    cgpa_or_percentage: 8.6,
    grading_scale: "cgpa_10",
    active_backlogs: 0,
    updated_at: "2026-12-15T00:00:00Z",
  },
  preferences: {
    id: "pref1",
    user_id: "u1",
    interests: ["AI and machine learning"],
    preferred_opportunity_types: ["Internship"],
    preferred_work_modes: ["remote"],
    min_stipend_inr: 15000,
    open_to_relocation: true,
    notification_daily_digest: true,
    notification_weekly_summary: true,
    deadline_alert_days: 3,
    updated_at: "2026-12-15T00:00:00Z",
  },
  skills: [
    {
      id: "s1",
      name: "Python",
      category: "language",
      proficiency: "advanced",
      years_experience: 2,
      created_at: "2026-12-15T00:00:00Z",
    },
  ],
  documents: [],
};

describe("Phase 3 Student Onboarding & Profile Pages", () => {
  beforeEach(() => {
    setStoredToken("test-jwt");
    globalThis.fetch = vi.fn(async (url: RequestInfo | URL) => {
      const target = String(url);
      if (target.endsWith("/health")) {
        return new Response(JSON.stringify({ status: "ok", service: "deadline-zero-api" }), {
          status: 200,
        });
      }
      return new Response(JSON.stringify(sampleFullProfile), { status: 200 });
    }) as typeof fetch;
  });

  it("renders StudentOnboardingPage with step controls", async () => {
    render(<StudentOnboardingPage />);
    expect(await screen.findByText("Student Onboarding")).toBeInTheDocument();
    expect(screen.getByText("Step 1 of 3")).toBeInTheDocument();
  });

  it("renders StudentProfilePage with completeness score and skills", async () => {
    render(<StudentProfilePage />);
    await waitFor(() => {
      expect(screen.getByText("Profile Completeness: 70%")).toBeInTheDocument();
    });
    expect(screen.getByText("Python")).toBeInTheDocument();
  });
});
