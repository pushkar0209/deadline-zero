import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import OpportunitiesPage from "@/app/opportunities/page";
import { setStoredToken } from "@/lib/api";

const mockPush = vi.fn();
const mockReplace = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush, replace: mockReplace }),
  usePathname: () => "/opportunities",
}));

describe("Phase 4 Opportunity Discovery", () => {
  beforeEach(() => {
    setStoredToken("test-jwt");
    globalThis.fetch = vi.fn(async (url: RequestInfo | URL) => {
      const target = String(url);
      if (target.endsWith("/health")) {
        return new Response(JSON.stringify({ status: "ok", service: "deadline-zero-api" }), {
          status: 200,
        });
      }
      if (target.includes("/student/profile")) {
        return new Response(
          JSON.stringify({
            full_name: "Aarav Verma",
            email: "aarav@college.in",
            role: "student",
          }),
          { status: 200 },
        );
      }
      if (target.includes("/opportunities/categories")) {
        return new Response(
          JSON.stringify([{ id: "c1", slug: "internships", name: "Internships", description: null }]),
          { status: 200 },
        );
      }
      if (target.includes("/opportunities")) {
        return new Response(
          JSON.stringify([
            {
              id: "opp-1",
              external_reference: "INT-1",
              title: "AI Engineering Internship",
              category: "internships",
              issuing_authority: "IIT Hyderabad",
              location: "Hyderabad",
              state: "Telangana",
              work_mode: "hybrid",
              original_url: "https://example.in/1",
              official_apply_url: "https://example.in/1/apply",
              application_open_at: null,
              published_at: null,
              submission_deadline: "2026-12-30T00:00:00Z",
              last_checked_at: "2026-12-15T00:00:00Z",
              stipend_min_inr: "25000",
              stipend_max_inr: "30000",
              prize_amount_inr: null,
              registration_fee_inr: null,
              tender_status: "live",
              verification_status: "verified",
              is_open_to_all: false,
              popularity_count: 1,
              summary: "ML internship",
              skills: [{ skill_name: "Python", is_mandatory: true }],
              eligibility: null,
              is_saved: false,
              created_at: "2026-12-15T00:00:00Z",
            },
          ]),
          { status: 200 },
        );
      }
      return new Response("{}", { status: 200 });
    }) as typeof fetch;
  });

  it("renders discovered opportunities with verification badge", async () => {
    render(<OpportunitiesPage />);
    await waitFor(() => {
      expect(screen.getByText("AI Engineering Internship")).toBeInTheDocument();
    });
    expect(screen.getByText("verified")).toBeInTheDocument();
  });
});
