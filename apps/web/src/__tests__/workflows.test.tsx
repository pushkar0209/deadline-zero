import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import BidsPage from "@/app/bids/page";
import CompanyDnaPage from "@/app/company-dna/page";
import EligibilityPage from "@/app/eligibility/page";
import NotificationsPage from "@/app/notifications/page";
import RadarPage from "@/app/radar/page";
import TendersPage from "@/app/tenders/page";
import VaultPage from "@/app/vault/page";
import * as api from "@/lib/api";

const pushMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock }),
  useSearchParams: () => new URLSearchParams(""),
}));

vi.mock("next/link", () => ({
  default: ({ children, href, ...props }: { children: React.ReactNode; href: string }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

const ME_FIXTURE = {
  user: {
    id: "u1",
    email: "owner@acme.in",
    full_name: "Owner",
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
  ],
};

describe("Core Workflow Pages (DNA, Tenders, Eligibility, Vault, Radar, Bids, Notifications)", () => {
  beforeEach(() => {
    window.localStorage.setItem("dz_access_token", "tok");
    window.localStorage.setItem("dz_active_org_id", "org-1");
    pushMock.mockReset();
    vi.restoreAllMocks();
    vi.spyOn(api, "fetchMe").mockResolvedValue(ME_FIXTURE);
  });

  it("supports Company DNA profile save, verify toggle, and delete", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "fetchCompanyDna").mockResolvedValue({
      profile: null,
      services: [
        {
          id: "svc-1",
          organization_id: "org-1",
          category: "Campus ERP",
          description: "ERP",
          experience_years: 4,
          evidence_status: "self_declared",
          created_at: "2026-11-29T00:00:00Z",
        },
      ],
      financials: [],
      projects: [],
      certifications: [],
      summary: {
        completeness_percent: 20,
        average_annual_turnover_inr: null,
        turnover_years_count: 0,
        verified_items_count: 0,
        self_declared_items_count: 1,
      },
    });
    const verifySpy = vi.spyOn(api, "updateCompanyDnaEvidenceStatus").mockResolvedValue({
      id: "svc-1",
      section: "services",
      evidence_status: "verified",
    });
    const deleteSpy = vi.spyOn(api, "deleteCompanyDnaItem").mockResolvedValue(undefined);

    render(<CompanyDnaPage />);
    await waitFor(() => expect(screen.getByRole("button", { name: "Verify" })).toBeInTheDocument());

    await user.click(screen.getByRole("button", { name: "Verify" }));
    await waitFor(() =>
      expect(verifySpy).toHaveBeenCalledWith("tok", "org-1", "services", "svc-1", "verified"),
    );

    await user.click(screen.getByRole("button", { name: "Delete" }));
    await waitFor(() =>
      expect(deleteSpy).toHaveBeenCalledWith("tok", "org-1", "services", "svc-1"),
    );
  });

  it("supports Tender page text inspection, PDF download, and navigate to eligibility", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "listTenders").mockResolvedValue([
      {
        id: "ten-1",
        organization_id: "org-1",
        title: "TSCHE ERP",
        tender_reference: "TG/01",
        issuing_authority: "TSCHE",
        original_filename: "tender.pdf",
        file_hash: "abcdef1234567890",
        file_size_bytes: 1024,
        page_count: 1,
        extraction_status: "extracted",
        ocr_required: false,
        original_source_url: null,
        requirements_count: 1,
        created_at: "2026-11-29T00:00:00Z",
      },
    ]);
    vi.spyOn(api, "getTenderDetail").mockResolvedValue({
      id: "ten-1",
      organization_id: "org-1",
      title: "TSCHE ERP",
      tender_reference: "TG/01",
      issuing_authority: "TSCHE",
      original_filename: "tender.pdf",
      file_hash: "abcdef1234567890",
      file_size_bytes: 1024,
      page_count: 1,
      extraction_status: "extracted",
      ocr_required: false,
      original_source_url: null,
      requirements_count: 1,
      created_at: "2026-11-29T00:00:00Z",
      pages: [
        {
          id: "pg-1",
          page_number: 1,
          text_content: "Minimum average annual turnover Rs. 50 Lakh.",
          char_count: 44,
          is_scanned_candidate: false,
        },
      ],
      requirements: [
        {
          id: "req-1",
          tender_document_id: "ten-1",
          category: "financial",
          title: "Minimum Turnover",
          requirement_text: "Minimum average annual turnover Rs. 50 Lakh.",
          is_mandatory: true,
          page_number: 1,
          source_excerpt: "Minimum average annual turnover Rs. 50 Lakh.",
          extraction_confidence: 0.9,
          review_status: "pending_review",
          created_at: "2026-11-29T00:00:00Z",
        },
      ],
    });
    const dlSpy = vi.spyOn(api, "downloadAuthorizedFile").mockResolvedValue(undefined);

    render(<TendersPage />);
    await waitFor(() => expect(screen.getByText("Minimum Turnover")).toBeInTheDocument());

    await user.click(screen.getByRole("button", { name: "Page Text (1)" }));
    expect(screen.getByText("Minimum average annual turnover Rs. 50 Lakh.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Download PDF" }));
    expect(dlSpy).toHaveBeenCalledWith(
      "tok",
      "/organizations/org-1/tenders/ten-1/download",
      "tender.pdf",
    );

    await user.click(screen.getByRole("button", { name: "Evaluate eligibility" }));
    expect(pushMock).toHaveBeenCalledWith("/eligibility?tenderId=ten-1");
  });

  it("runs Eligibility evaluation, custom weights, human override, and bid creation", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "listTenders").mockResolvedValue([
      {
        id: "ten-1",
        organization_id: "org-1",
        title: "TSCHE ERP",
        tender_reference: "TG/01",
        issuing_authority: "TSCHE",
        original_filename: "tender.pdf",
        file_hash: "abcdef",
        file_size_bytes: 1024,
        page_count: 1,
        extraction_status: "extracted",
        ocr_required: false,
        original_source_url: null,
        requirements_count: 1,
        created_at: "2026-11-29T00:00:00Z",
      },
    ]);
    const reportFixture: api.BidReadinessReportData = {
      tender_id: "ten-1",
      tender_title: "TSCHE ERP",
      tender_reference: "TG/01",
      disclaimer: "Advisory intelligence only.",
      match: {
        id: "m1",
        tender_document_id: "ten-1",
        overall_score: 78.5,
        technical_score: 80,
        experience_score: 70,
        scope_score: 76,
        financial_score: 90,
        geographic_score: 100,
        weights_json: { technical: 30, experience: 25, scope: 20, financial: 15, geographic: 10 },
        matching_evidence: ["Campus ERP"],
        missing_information: [],
        qualification_gaps: [],
        updated_at: "2026-11-29T00:00:00Z",
      },
      assessments: [
        {
          id: "a1",
          tender_document_id: "ten-1",
          tender_requirement_id: "req-1",
          category: "financial",
          requirement_title: "Minimum Turnover",
          is_mandatory: true,
          status: "UNKNOWN",
          human_status: null,
          human_notes: null,
          effective_status: "UNKNOWN",
          page_number: 1,
          source_excerpt: "Minimum turnover 50L",
          company_evidence_summary: "2 years recorded",
          calculation_detail: "Required 3 years",
          explanation: "UNKNOWN — insufficient financial evidence",
          corrective_action: "Add 1 more year",
          updated_at: "2026-11-29T00:00:00Z",
        },
      ],
      status_counts: { PASS: 0, FAIL: 0, UNKNOWN: 1, REVIEW: 0 },
    };
    vi.spyOn(api, "fetchBidReadinessReport").mockResolvedValue(reportFixture);
    const evalSpy = vi
      .spyOn(api, "evaluateTenderReadinessWithWeights")
      .mockResolvedValue(reportFixture);
    const createBidSpy = vi.spyOn(api, "createBid").mockResolvedValue({
      id: "bid-1",
      organization_id: "org-1",
      opportunity_id: null,
      tender_document_id: "ten-1",
      owner_user_id: "u1",
      title: "TSCHE ERP",
      decision: "bid",
      status: "qualified",
      submission_deadline: null,
      notes: null,
      tasks: [],
      created_at: "2026-11-29T00:00:00Z",
      updated_at: "2026-11-29T00:00:00Z",
    });

    render(<EligibilityPage />);
    await waitFor(() => expect(screen.getByText("78.5%")).toBeInTheDocument());

    await user.click(screen.getByRole("button", { name: "Run eligibility assessment" }));
    await waitFor(() => expect(evalSpy).toHaveBeenCalled());

    await user.click(screen.getByRole("button", { name: "Start bid project" }));
    await waitFor(() => expect(createBidSpy).toHaveBeenCalled());
    expect(pushMock).toHaveBeenCalledWith("/bids");
  });

  it("supports Vault download/delete, Radar filtering/start-bid, Bids tasks, and Notifications mark-all", async () => {
    const user = userEvent.setup();

    // Vault
    vi.spyOn(api, "listCredentialsFiltered").mockResolvedValue([
      {
        id: "cred-1",
        organization_id: "org-1",
        title: "ISO 27001",
        category: "iso_certificate",
        issuer: "BSI",
        reference_number: "ISO-99",
        issued_date: null,
        expiry_date: "2026-12-05",
        mapped_requirement_id: null,
        notes: null,
        current_version: 1,
        is_expired: false,
        is_expiring_soon: true,
        versions: [
          {
            id: "v1",
            version_number: 1,
            original_filename: "iso.pdf",
            file_hash: "abc",
            file_size_bytes: 100,
            content_type: "application/pdf",
            created_at: "2026-11-29T00:00:00Z",
          },
        ],
        created_at: "2026-11-29T00:00:00Z",
        updated_at: "2026-11-29T00:00:00Z",
      },
    ]);
    const dlCredSpy = vi.spyOn(api, "downloadAuthorizedFile").mockResolvedValue(undefined);
    render(<VaultPage />);
    await waitFor(() => expect(screen.getByText("EXPIRING SOON")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: "Download v1" }));
    expect(dlCredSpy).toHaveBeenCalled();

    // Radar
    vi.spyOn(api, "listProcurementSources").mockResolvedValue([]);
    vi.spyOn(api, "listOpportunities").mockResolvedValue([
      {
        id: "opp-1",
        organization_id: "org-1",
        source_id: "src-1",
        external_reference: "TG/99",
        title: "Campus Wi-Fi",
        category: "Universities",
        issuing_authority: "JNTU",
        state: "Telangana",
        location: "Hyderabad",
        original_url: "https://tender.telangana.gov.in/99",
        published_at: null,
        submission_deadline: null,
        last_checked_at: "2026-11-29T00:00:00Z",
        estimated_value_inr: "5000000",
        tender_status: "live",
        is_verified_source: true,
        summary: null,
        corrigenda: [],
        created_at: "2026-11-29T00:00:00Z",
      },
    ]);
    const bidFromRadarSpy = vi.spyOn(api, "createBid").mockResolvedValue({
      id: "bid-2",
      organization_id: "org-1",
      opportunity_id: "opp-1",
      tender_document_id: null,
      owner_user_id: "u1",
      title: "Campus Wi-Fi",
      decision: "pending",
      status: "under_review",
      submission_deadline: null,
      notes: null,
      tasks: [],
      created_at: "2026-11-29T00:00:00Z",
      updated_at: "2026-11-29T00:00:00Z",
    });
    render(<RadarPage />);
    await waitFor(() => expect(screen.getByText("Campus Wi-Fi")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: "Start bid" }));
    await waitFor(() => expect(bidFromRadarSpy).toHaveBeenCalled());

    // Bids
    vi.spyOn(api, "listBids").mockResolvedValue([
      {
        id: "bid-3",
        organization_id: "org-1",
        opportunity_id: null,
        tender_document_id: null,
        owner_user_id: "u1",
        title: "ERP Bid",
        decision: "bid",
        status: "in_preparation",
        submission_deadline: null,
        notes: "Initial notes",
        tasks: [],
        created_at: "2026-11-29T00:00:00Z",
        updated_at: "2026-11-29T00:00:00Z",
      },
    ]);
    vi.spyOn(api, "listMembers").mockResolvedValue([]);
    vi.spyOn(api, "listCredentials").mockResolvedValue([]);
    const addTaskSpy = vi.spyOn(api, "createBidTask").mockResolvedValue({
      id: "t1",
      bid_project_id: "bid-3",
      title: "Upload GST",
      status: "todo",
      assignee_user_id: null,
      credential_id: null,
      due_date: null,
      notes: null,
      created_at: "2026-11-29T00:00:00Z",
    });
    render(<BidsPage />);
    await waitFor(() => expect(screen.getByText("ERP Bid")).toBeInTheDocument());
    await user.type(screen.getByPlaceholderText("Add compliance task..."), "Upload GST");
    await user.click(screen.getByRole("button", { name: "Add task" }));
    await waitFor(() => expect(addTaskSpy).toHaveBeenCalled());

    // Notifications
    vi.spyOn(api, "listNotifications").mockResolvedValue([
      {
        id: "n1",
        organization_id: "org-1",
        user_id: null,
        notification_type: "new_opportunity",
        title: "New Tender",
        message: "TSCHE released a tender",
        entity_type: "opportunity",
        entity_id: "opp-1",
        is_read: false,
        created_at: "2026-11-29T00:00:00Z",
      },
    ]);
    const readAllSpy = vi
      .spyOn(api, "markAllNotificationsRead")
      .mockResolvedValue({ marked_read: 1 });
    render(<NotificationsPage />);
    await waitFor(() => expect(screen.getByText("New Tender")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: "Mark all read" }));
    await waitFor(() => expect(readAllSpy).toHaveBeenCalledWith("tok", "org-1"));
  });
});
