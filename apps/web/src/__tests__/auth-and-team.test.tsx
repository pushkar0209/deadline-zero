import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import LoginPage from "@/app/login/page";
import SignupPage from "@/app/signup/page";
import TeamPage from "@/app/team/page";
import * as api from "@/lib/api";

const pushMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock }),
}));

vi.mock("next/link", () => ({
  default: ({ children, href, ...props }: { children: React.ReactNode; href: string }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

describe("Auth & Team Pages", () => {
  beforeEach(() => {
    window.localStorage.clear();
    pushMock.mockReset();
    vi.restoreAllMocks();
  });

  it("handles login and forgot-password reset flow on LoginPage", async () => {
    const user = userEvent.setup();
    const loginSpy = vi.spyOn(api, "loginUser").mockResolvedValue({
      access_token: "jwt-123",
      token_type: "bearer",
      user: {
        id: "u1",
        email: "founder@acme.in",
        full_name: "Founder",
        is_active: true,
        created_at: "2026-11-29T00:00:00Z",
      },
      memberships: [
        {
          organization_id: "org-1",
          organization_name: "Acme",
          organization_slug: "acme",
          role: "owner",
        },
      ],
    });
    const resetReqSpy = vi.spyOn(api, "requestPasswordReset").mockResolvedValue({
      message: "Token issued",
      reset_token: "reset-tok-123456",
    });
    const resetConfSpy = vi
      .spyOn(api, "confirmPasswordReset")
      .mockResolvedValue({ message: "Password updated successfully" });

    render(<LoginPage />);
    await user.type(screen.getByLabelText("Email address"), "founder@acme.in");
    await user.type(screen.getByLabelText("Password"), "Secret123!");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(() =>
      expect(loginSpy).toHaveBeenCalledWith({ email: "founder@acme.in", password: "Secret123!" }),
    );
    expect(pushMock).toHaveBeenCalledWith("/dashboard");

    // Switch to forgot password (email is pre-filled from login state)
    await user.click(screen.getByRole("button", { name: "Forgot password?" }));
    const resetEmailInput = screen.getByLabelText("Account email");
    await user.clear(resetEmailInput);
    await user.type(resetEmailInput, "founder@acme.in");
    await user.click(screen.getByRole("button", { name: "Request reset token" }));
    await waitFor(() => expect(resetReqSpy).toHaveBeenCalledWith("founder@acme.in"));

    await user.type(screen.getByLabelText("New password (min 8 characters)"), "NewSecret123!");
    await user.click(screen.getByRole("button", { name: "Confirm password reset" }));
    await waitFor(() =>
      expect(resetConfSpy).toHaveBeenCalledWith("reset-tok-123456", "NewSecret123!"),
    );
  });

  it("handles signup with organization creation on SignupPage", async () => {
    const user = userEvent.setup();
    const regSpy = vi.spyOn(api, "registerUser").mockResolvedValue({
      access_token: "jwt-reg",
      token_type: "bearer",
      user: {
        id: "u1",
        email: "new@acme.in",
        full_name: "New Founder",
        is_active: true,
        created_at: "2026-11-29T00:00:00Z",
      },
      memberships: [
        {
          organization_id: "org-1",
          organization_name: "Acme Pvt Ltd",
          organization_slug: "acme",
          role: "owner",
        },
      ],
    });

    render(<SignupPage />);
    await user.type(screen.getByLabelText("Full name"), "New Founder");
    await user.type(screen.getByLabelText("Student email"), "new@acme.in");
    await user.type(screen.getByLabelText("College or workspace (optional)"), "Acme Pvt Ltd");
    await user.type(screen.getByLabelText("Password (min 8 characters)"), "StrongPass!2026");
    await user.click(screen.getByRole("button", { name: /Create account/i }));

    await waitFor(() =>
      expect(regSpy).toHaveBeenCalledWith({
        full_name: "New Founder",
        email: "new@acme.in",
        organization_name: "Acme Pvt Ltd",
        password: "StrongPass!2026",
      }),
    );
    expect(pushMock).toHaveBeenCalledWith("/onboarding");
  });

  it("coordinates organization settings, invitations, member removal, and audit logs on TeamPage", async () => {
    window.localStorage.setItem("dz_access_token", "tok");
    const user = userEvent.setup();

    vi.spyOn(api, "fetchMe").mockResolvedValue({
      user: {
        id: "u1",
        email: "owner@acme.in",
        full_name: "Owner User",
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
    });
    vi.spyOn(api, "fetchOrganization").mockResolvedValue({
      id: "org-1",
      name: "Acme Tech",
      slug: "acme-tech",
      city: "Hyderabad",
      state: "Telangana",
      is_active: true,
      created_at: "2026-11-29T00:00:00Z",
      role: "owner",
    });
    vi.spyOn(api, "listMembers").mockResolvedValue([
      {
        id: "m1",
        user_id: "u1",
        email: "owner@acme.in",
        full_name: "Owner User",
        role: "owner",
        created_at: "2026-11-29T00:00:00Z",
      },
      {
        id: "m2",
        user_id: "u2",
        email: "teammate@acme.in",
        full_name: "Teammate",
        role: "viewer",
        created_at: "2026-11-29T00:00:00Z",
      },
    ]);
    vi.spyOn(api, "listInvitations").mockResolvedValue([]);
    vi.spyOn(api, "listAuditLogs").mockResolvedValue([
      {
        id: "log-1",
        organization_id: "org-1",
        actor_user_id: "u1",
        action: "organization.created",
        target_type: "organization",
        target_id: "org-1",
        details: {},
        created_at: "2026-11-29T00:00:00Z",
      },
    ]);
    const updateOrgSpy = vi.spyOn(api, "updateOrganization").mockResolvedValue({
      id: "org-1",
      name: "Acme Tech Updated",
      slug: "acme-tech",
      city: "Hyderabad",
      state: "Telangana",
      is_active: true,
      created_at: "2026-11-29T00:00:00Z",
      role: "owner",
    });
    const removeSpy = vi.spyOn(api, "removeMember").mockResolvedValue(undefined);

    render(<TeamPage />);
    await waitFor(() => expect(screen.getByText("Teammate")).toBeInTheDocument());
    expect(screen.getByText("organization.created")).toBeInTheDocument();

    const nameInput = screen.getByPlaceholderText("Organization name");
    await user.clear(nameInput);
    await user.type(nameInput, "Acme Tech Updated");
    await user.click(screen.getByRole("button", { name: "Save settings" }));
    await waitFor(() => expect(updateOrgSpy).toHaveBeenCalled());

    await user.click(screen.getByRole("button", { name: "Remove" }));
    await waitFor(() => expect(removeSpy).toHaveBeenCalledWith("tok", "org-1", "m2"));
  });
});
