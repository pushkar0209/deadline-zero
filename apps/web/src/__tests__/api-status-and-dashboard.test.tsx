import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiStatusPill } from "@/components/api-status-pill";
import { DashboardOverview } from "@/components/dashboard-overview";
import * as api from "@/lib/api";

vi.mock("next/link", () => ({
  default: ({ children, href, ...props }: { children: React.ReactNode; href: string }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

describe("ApiStatusPill & DashboardOverview", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders API connected when health succeeds and API offline when it fails", async () => {
    vi.spyOn(api, "fetchApiHealth").mockResolvedValueOnce({
      status: "ok",
      service: "deadline-zero-api",
      environment: "test",
    });

    render(<ApiStatusPill />);
    await waitFor(() => expect(screen.getByText("API connected")).toBeInTheDocument());

    vi.spyOn(api, "fetchApiHealth").mockRejectedValueOnce(new Error("Network error"));
    render(<ApiStatusPill />);
    await waitFor(() => expect(screen.getByText("API offline")).toBeInTheDocument());
  });

  it("renders unauthenticated onboarding state when no token exists", async () => {
    vi.spyOn(api, "fetchApiHealth").mockResolvedValue({
      status: "ok",
      service: "deadline-zero-api",
    });

    render(<DashboardOverview />);
    await waitFor(() => expect(screen.getByText("Welcome to DEADLINE ZERO")).toBeInTheDocument());
    expect(screen.getByRole("link", { name: "Create workspace" })).toHaveAttribute(
      "href",
      "/signup",
    );
  });

  it("renders live dashboard metrics, org switcher, recent tenders, and bid pipeline", async () => {
    window.localStorage.setItem("dz_access_token", "test-token");
    vi.spyOn(api, "fetchApiHealth").mockResolvedValue({
      status: "ok",
      service: "deadline-zero-api",
    });
    vi.spyOn(api, "fetchMe").mockResolvedValue({
      user: {
        id: "u1",
        email: "priya@acme.in",
        full_name: "Priya Sharma",
        is_active: true,
        created_at: "2026-11-29T00:00:00Z",
      },
      memberships: [
        {
          organization_id: "org-1",
          organization_name: "Acme Tech",
          organization_slug: "acme-tech",
          role: "owner",
        },
        {
          organization_id: "org-2",
          organization_name: "Beta EduTech",
          organization_slug: "beta-edutech",
          role: "admin",
        },
      ],
    });
    const dashSpy = vi
      .spyOn(api, "fetchDashboardMetrics")
      .mockResolvedValueOnce({
        total_opportunities: 4,
        new_opportunities: 2,
        relevant_opportunities: 3,
        opportunities_requiring_review: 1,
        upcoming_deadlines: 2,
        active_bids: 1,
        pending_documentation: 3,
        expiring_credentials: 1,
        unread_notifications: 2,
        company_dna_completeness: 85,
        recent_opportunities: [
          {
            id: "opp-1",
            external_reference: "TG/EDU/2026/001",
            title: "University ERP Modernization",
            issuing_authority: "TSCHE",
            category: "Universities",
            submission_deadline: "2026-12-20T00:00:00Z",
            tender_status: "live",
          },
        ],
        recent_tenders: [
          {
            id: "ten-1",
            title: "Campus LMS Tender.pdf",
            extraction_status: "extracted",
            page_count: 14,
            created_at: "2026-11-29T00:00:00Z",
          },
        ],
        active_bid_pipeline: [
          {
            id: "bid-1",
            title: "TSCHE ERP Bid",
            decision: "bid",
            status: "in_preparation",
            submission_deadline: null,
          },
        ],
      })
      .mockResolvedValueOnce({
        total_opportunities: 1,
        new_opportunities: 1,
        relevant_opportunities: 1,
        opportunities_requiring_review: 0,
        upcoming_deadlines: 0,
        active_bids: 0,
        pending_documentation: 0,
        expiring_credentials: 0,
        unread_notifications: 0,
        company_dna_completeness: 40,
        recent_opportunities: [],
        recent_tenders: [],
        active_bid_pipeline: [],
      });

    render(<DashboardOverview />);

    await waitFor(() =>
      expect(screen.getByText("Your Company DNA is 85% complete")).toBeInTheDocument(),
    );
    expect(screen.getByText("University ERP Modernization")).toBeInTheDocument();
    expect(screen.getByText("Campus LMS Tender.pdf")).toBeInTheDocument();
    expect(screen.getByText("TSCHE ERP Bid")).toBeInTheDocument();

    const user = userEvent.setup();
    await user.selectOptions(screen.getByLabelText("Switch organization"), "org-2");

    await waitFor(() => expect(dashSpy).toHaveBeenCalledWith("test-token", "org-2"));
    await waitFor(() =>
      expect(screen.getByText("Your Company DNA is 40% complete")).toBeInTheDocument(),
    );
  });
});
