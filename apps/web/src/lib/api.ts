export interface HealthResponse {
  status: string;
  service: string;
  environment?: string;
}

export interface UserSummary {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface MembershipSummary {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  role: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: UserSummary;
  memberships: MembershipSummary[];
}

export interface MeResponse {
  user: UserSummary;
  memberships: MembershipSummary[];
}

export interface OrganizationResponse {
  id: string;
  name: string;
  slug: string;
  city: string | null;
  state: string | null;
  is_active: boolean;
  created_at: string;
  role: string | null;
}

export interface MemberResponse {
  id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  created_at: string;
}

export interface InvitationResponse {
  id: string;
  organization_id: string;
  email: string;
  role: string;
  expires_at: string;
  accepted_at: string | null;
  created_at: string;
  invite_token: string | null;
}

const DEFAULT_API_BASE_URL = "http://localhost:8000/api/v1";
const TOKEN_STORAGE_KEY = "dz_access_token";
const ACTIVE_ORG_STORAGE_KEY = "dz_active_org_id";

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (!configured) return DEFAULT_API_BASE_URL;
  return configured.replace(/\/+$/, "");
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export function getStoredOrgId(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(ACTIVE_ORG_STORAGE_KEY);
}

export function setStoredOrgId(orgId: string | null): void {
  if (typeof window === "undefined") return;
  if (orgId) {
    window.localStorage.setItem(ACTIVE_ORG_STORAGE_KEY, orgId);
  } else {
    window.localStorage.removeItem(ACTIVE_ORG_STORAGE_KEY);
  }
}

async function apiRequest<T>(
  path: string,
  options: RequestInit & { token?: string | null } = {},
): Promise<T> {
  const { token, headers, ...rest } = options;
  const mergedHeaders = new Headers(headers);
  mergedHeaders.set("Accept", "application/json");
  if (rest.body && !mergedHeaders.has("Content-Type")) {
    mergedHeaders.set("Content-Type", "application/json");
  }
  if (token) {
    mergedHeaders.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${getApiBaseUrl()}${path}`, {
    ...rest,
    headers: mergedHeaders,
    cache: "no-store",
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody.detail) detail = errBody.detail;
    } catch {
      // keep default error detail
    }
    throw new Error(detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export async function fetchApiHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health", { method: "GET", signal });
}

export async function registerUser(payload: {
  email: string;
  full_name: string;
  password: string;
  organization_name?: string;
}): Promise<AuthTokenResponse> {
  return apiRequest<AuthTokenResponse>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function loginUser(payload: {
  email: string;
  password: string;
}): Promise<AuthTokenResponse> {
  return apiRequest<AuthTokenResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function logoutUser(token: string): Promise<void> {
  await apiRequest<{ message: string }>("/auth/logout", {
    method: "POST",
    token,
  });
}

export async function fetchMe(token: string): Promise<MeResponse> {
  return apiRequest<MeResponse>("/auth/me", { method: "GET", token });
}

export async function createOrganization(
  token: string,
  payload: { name: string; city?: string; state?: string },
): Promise<OrganizationResponse> {
  return apiRequest<OrganizationResponse>("/organizations", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function listMembers(token: string, orgId: string): Promise<MemberResponse[]> {
  return apiRequest<MemberResponse[]>(`/organizations/${orgId}/members`, {
    method: "GET",
    token,
  });
}

export async function createInvitation(
  token: string,
  orgId: string,
  payload: { email: string; role: string },
): Promise<InvitationResponse> {
  return apiRequest<InvitationResponse>(`/organizations/${orgId}/invitations`, {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function acceptInvitation(
  token: string,
  inviteToken: string,
): Promise<OrganizationResponse> {
  return apiRequest<OrganizationResponse>("/organizations/invitations/accept", {
    method: "POST",
    token,
    body: JSON.stringify({ token: inviteToken }),
  });
}

export async function updateMemberRole(
  token: string,
  orgId: string,
  memberId: string,
  role: string,
): Promise<MemberResponse> {
  return apiRequest<MemberResponse>(`/organizations/${orgId}/members/${memberId}`, {
    method: "PATCH",
    token,
    body: JSON.stringify({ role }),
  });
}

export interface CompanyProfileData {
  id: string;
  organization_id: string;
  registered_name: string;
  website: string | null;
  registration_number: string | null;
  gstin: string | null;
  pan: string | null;
  registered_office: string | null;
  incorporation_year: number | null;
  employee_strength: number | null;
  company_size: string | null;
  updated_at: string;
}

export interface CompanyServiceData {
  id: string;
  organization_id: string;
  category: string;
  description: string | null;
  experience_years: number | null;
  evidence_status: string;
  created_at: string;
}

export interface CompanyFinancialData {
  id: string;
  organization_id: string;
  financial_year: string;
  annual_turnover_inr: string;
  net_worth_inr: string | null;
  audited_statement_available: boolean;
  evidence_status: string;
  created_at: string;
}

export interface CompanyProjectData {
  id: string;
  organization_id: string;
  title: string;
  client_name: string;
  client_category: string;
  contract_value_inr: string | null;
  duration_months: number | null;
  technologies_used: string | null;
  scope_of_work: string | null;
  completion_status: string;
  has_work_order: boolean;
  has_completion_certificate: boolean;
  evidence_status: string;
  created_at: string;
}

export interface CompanyCertificationData {
  id: string;
  organization_id: string;
  certification_type: string;
  issuer: string | null;
  certificate_number: string | null;
  issued_date: string | null;
  expiry_date: string | null;
  evidence_status: string;
  created_at: string;
}

export interface CompanyDnaResponse {
  profile: CompanyProfileData | null;
  services: CompanyServiceData[];
  financials: CompanyFinancialData[];
  projects: CompanyProjectData[];
  certifications: CompanyCertificationData[];
  summary: {
    completeness_percent: number;
    average_annual_turnover_inr: string | null;
    turnover_years_count: number;
    verified_items_count: number;
    self_declared_items_count: number;
  };
}

export async function fetchCompanyDna(token: string, orgId: string): Promise<CompanyDnaResponse> {
  return apiRequest<CompanyDnaResponse>(`/organizations/${orgId}/company-dna`, {
    method: "GET",
    token,
  });
}

export async function upsertCompanyProfile(
  token: string,
  orgId: string,
  payload: {
    registered_name: string;
    website?: string;
    registration_number?: string;
    gstin?: string;
    pan?: string;
    registered_office?: string;
    incorporation_year?: number;
    employee_strength?: number;
    company_size?: string;
  },
): Promise<CompanyProfileData> {
  return apiRequest<CompanyProfileData>(`/organizations/${orgId}/company-dna/profile`, {
    method: "PUT",
    token,
    body: JSON.stringify(payload),
  });
}

export async function addCompanyService(
  token: string,
  orgId: string,
  payload: { category: string; description?: string; experience_years?: number },
): Promise<CompanyServiceData> {
  return apiRequest<CompanyServiceData>(`/organizations/${orgId}/company-dna/services`, {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function addCompanyFinancial(
  token: string,
  orgId: string,
  payload: {
    financial_year: string;
    annual_turnover_inr: string;
    net_worth_inr?: string;
    audited_statement_available: boolean;
  },
): Promise<CompanyFinancialData> {
  return apiRequest<CompanyFinancialData>(`/organizations/${orgId}/company-dna/financials`, {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function addCompanyProject(
  token: string,
  orgId: string,
  payload: {
    title: string;
    client_name: string;
    client_category: string;
    contract_value_inr?: string;
    duration_months?: number;
    technologies_used?: string;
    scope_of_work?: string;
    completion_status?: string;
    has_work_order: boolean;
    has_completion_certificate: boolean;
  },
): Promise<CompanyProjectData> {
  return apiRequest<CompanyProjectData>(`/organizations/${orgId}/company-dna/projects`, {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function addCompanyCertification(
  token: string,
  orgId: string,
  payload: {
    certification_type: string;
    issuer?: string;
    certificate_number?: string;
    issued_date?: string;
    expiry_date?: string;
  },
): Promise<CompanyCertificationData> {
  return apiRequest<CompanyCertificationData>(
    `/organizations/${orgId}/company-dna/certifications`,
    {
      method: "POST",
      token,
      body: JSON.stringify(payload),
    },
  );
}

export async function deleteCompanyDnaItem(
  token: string,
  orgId: string,
  section: "services" | "financials" | "projects" | "certifications",
  itemId: string,
): Promise<void> {
  await apiRequest<void>(`/organizations/${orgId}/company-dna/${section}/${itemId}`, {
    method: "DELETE",
    token,
  });
}

export async function updateCompanyDnaEvidenceStatus(
  token: string,
  orgId: string,
  section: "services" | "financials" | "projects" | "certifications",
  itemId: string,
  evidenceStatus: "self_declared" | "verified",
): Promise<{ id: string; section: string; evidence_status: string }> {
  return apiRequest(`/organizations/${orgId}/company-dna/${section}/${itemId}/evidence`, {
    method: "PATCH",
    token,
    body: JSON.stringify({ evidence_status: evidenceStatus }),
  });
}

export interface TenderDocumentPageData {
  id: string;
  page_number: number;
  text_content: string;
  char_count: number;
  is_scanned_candidate: boolean;
}

export interface TenderRequirementData {
  id: string;
  tender_document_id: string;
  category: string;
  title: string;
  requirement_text: string;
  is_mandatory: boolean;
  page_number: number;
  source_excerpt: string;
  extraction_confidence: number;
  review_status: string;
  created_at: string;
}

export interface TenderDocumentSummary {
  id: string;
  organization_id: string;
  title: string | null;
  tender_reference: string | null;
  issuing_authority: string | null;
  original_filename: string;
  file_hash: string;
  file_size_bytes: number;
  page_count: number;
  extraction_status: string;
  ocr_required: boolean;
  original_source_url: string | null;
  requirements_count: number;
  created_at: string;
}

export interface TenderDocumentDetail extends TenderDocumentSummary {
  pages: TenderDocumentPageData[];
  requirements: TenderRequirementData[];
}

export async function listTenders(token: string, orgId: string): Promise<TenderDocumentSummary[]> {
  return apiRequest<TenderDocumentSummary[]>(`/organizations/${orgId}/tenders`, {
    method: "GET",
    token,
  });
}

export async function getTenderDetail(
  token: string,
  orgId: string,
  tenderId: string,
): Promise<TenderDocumentDetail> {
  return apiRequest<TenderDocumentDetail>(`/organizations/${orgId}/tenders/${tenderId}`, {
    method: "GET",
    token,
  });
}

export async function uploadTenderPdf(
  token: string,
  orgId: string,
  formData: FormData,
): Promise<TenderDocumentDetail> {
  const response = await fetch(`${getApiBaseUrl()}/organizations/${orgId}/tenders`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "application/json",
    },
    body: formData,
  });
  if (!response.ok) {
    let detail = `Upload failed (${response.status})`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody.detail) detail = errBody.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return (await response.json()) as TenderDocumentDetail;
}

export async function updateRequirementReview(
  token: string,
  orgId: string,
  tenderId: string,
  requirementId: string,
  reviewStatus: "pending_review" | "confirmed" | "rejected",
): Promise<TenderRequirementData> {
  return apiRequest<TenderRequirementData>(
    `/organizations/${orgId}/tenders/${tenderId}/requirements/${requirementId}`,
    {
      method: "PATCH",
      token,
      body: JSON.stringify({ review_status: reviewStatus }),
    },
  );
}

export interface MatchScoreData {
  id: string;
  tender_document_id: string;
  overall_score: number;
  technical_score: number;
  experience_score: number;
  scope_score: number;
  financial_score: number;
  geographic_score: number;
  weights_json: Record<string, number>;
  matching_evidence: string[];
  missing_information: string[];
  qualification_gaps: string[];
  updated_at: string;
}

export interface EligibilityAssessmentData {
  id: string;
  tender_document_id: string;
  tender_requirement_id: string;
  category: string | null;
  requirement_title: string | null;
  is_mandatory: boolean;
  status: "PASS" | "FAIL" | "UNKNOWN" | "REVIEW";
  human_status: string | null;
  human_notes: string | null;
  effective_status: "PASS" | "FAIL" | "UNKNOWN" | "REVIEW";
  page_number: number;
  source_excerpt: string;
  company_evidence_summary: string;
  calculation_detail: string | null;
  explanation: string;
  corrective_action: string;
  updated_at: string;
}

export interface BidReadinessReportData {
  tender_id: string;
  tender_title: string | null;
  tender_reference: string | null;
  disclaimer: string;
  match: MatchScoreData;
  assessments: EligibilityAssessmentData[];
  status_counts: Record<string, number>;
}

export async function evaluateTenderReadiness(
  token: string,
  orgId: string,
  tenderId: string,
): Promise<BidReadinessReportData> {
  return apiRequest<BidReadinessReportData>(
    `/organizations/${orgId}/tenders/${tenderId}/evaluate`,
    {
      method: "POST",
      token,
    },
  );
}

export async function fetchBidReadinessReport(
  token: string,
  orgId: string,
  tenderId: string,
): Promise<BidReadinessReportData> {
  return apiRequest<BidReadinessReportData>(
    `/organizations/${orgId}/tenders/${tenderId}/report`,
    {
      method: "GET",
      token,
    },
  );
}

export async function reviewEligibilityAssessment(
  token: string,
  orgId: string,
  tenderId: string,
  assessmentId: string,
  payload: { human_status?: "PASS" | "FAIL" | "UNKNOWN" | "REVIEW"; human_notes?: string },
): Promise<EligibilityAssessmentData> {
  return apiRequest<EligibilityAssessmentData>(
    `/organizations/${orgId}/tenders/${tenderId}/assessments/${assessmentId}`,
    {
      method: "PATCH",
      token,
      body: JSON.stringify(payload),
    },
  );
}

export interface CredentialVersionData {
  id: string;
  version_number: number;
  original_filename: string;
  file_hash: string;
  file_size_bytes: number;
  content_type: string;
  created_at: string;
}

export interface CredentialData {
  id: string;
  organization_id: string;
  title: string;
  category: string;
  issuer: string | null;
  reference_number: string | null;
  issued_date: string | null;
  expiry_date: string | null;
  mapped_requirement_id: string | null;
  notes: string | null;
  current_version: number;
  is_expired: boolean;
  is_expiring_soon: boolean;
  versions: CredentialVersionData[];
  created_at: string;
  updated_at: string;
}

export interface ProcurementSourceData {
  id: string;
  organization_id: string;
  name: string;
  portal_url: string;
  jurisdiction: string | null;
  is_official: boolean;
  is_active: boolean;
  last_checked_at: string | null;
  created_at: string;
}

export interface CorrigendumData {
  id: string;
  opportunity_id: string;
  title: string;
  summary: string;
  source_url: string | null;
  new_submission_deadline: string | null;
  issued_at: string;
}

export interface OpportunityData {
  id: string;
  organization_id: string;
  source_id: string;
  external_reference: string;
  title: string;
  category: string;
  issuing_authority: string;
  state: string | null;
  location: string | null;
  original_url: string;
  published_at: string | null;
  submission_deadline: string | null;
  last_checked_at: string;
  estimated_value_inr: string | null;
  tender_status: string;
  is_verified_source: boolean;
  summary: string | null;
  corrigenda: CorrigendumData[];
  created_at: string;
}

export interface BidTaskData {
  id: string;
  bid_project_id: string;
  title: string;
  status: string;
  assignee_user_id: string | null;
  credential_id: string | null;
  due_date: string | null;
  notes: string | null;
  created_at: string;
}

export interface BidProjectData {
  id: string;
  organization_id: string;
  opportunity_id: string | null;
  tender_document_id: string | null;
  owner_user_id: string | null;
  title: string;
  decision: string;
  status: string;
  submission_deadline: string | null;
  notes: string | null;
  tasks: BidTaskData[];
  created_at: string;
  updated_at: string;
}

export interface NotificationData {
  id: string;
  organization_id: string;
  user_id: string | null;
  notification_type: string;
  title: string;
  message: string;
  entity_type: string | null;
  entity_id: string | null;
  is_read: boolean;
  created_at: string;
}

export interface DashboardMetricsData {
  total_opportunities: number;
  new_opportunities: number;
  relevant_opportunities: number;
  opportunities_requiring_review: number;
  upcoming_deadlines: number;
  active_bids: number;
  pending_documentation: number;
  expiring_credentials: number;
  unread_notifications: number;
  company_dna_completeness: number;
  recent_opportunities: Array<{
    id: string;
    external_reference: string;
    title: string;
    issuing_authority: string;
    category: string;
    submission_deadline: string | null;
    tender_status: string;
  }>;
  recent_tenders: Array<{
    id: string;
    title: string;
    extraction_status: string;
    page_count: number;
    created_at: string;
  }>;
  active_bid_pipeline: Array<{
    id: string;
    title: string;
    decision: string;
    status: string;
    submission_deadline: string | null;
  }>;
}

export async function fetchDashboardMetrics(
  token: string,
  orgId: string,
): Promise<DashboardMetricsData> {
  return apiRequest<DashboardMetricsData>(`/organizations/${orgId}/dashboard`, {
    method: "GET",
    token,
  });
}

export async function listCredentials(token: string, orgId: string): Promise<CredentialData[]> {
  return apiRequest<CredentialData[]>(`/organizations/${orgId}/credentials`, {
    method: "GET",
    token,
  });
}

export async function uploadCredentialFile(
  token: string,
  orgId: string,
  formData: FormData,
): Promise<CredentialData> {
  const response = await fetch(`${getApiBaseUrl()}/organizations/${orgId}/credentials`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}`, Accept: "application/json" },
    body: formData,
  });
  if (!response.ok) {
    let detail = `Upload failed (${response.status})`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody.detail) detail = errBody.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return (await response.json()) as CredentialData;
}

export async function listProcurementSources(
  token: string,
  orgId: string,
): Promise<ProcurementSourceData[]> {
  return apiRequest<ProcurementSourceData[]>(`/organizations/${orgId}/sources`, {
    method: "GET",
    token,
  });
}

export async function createProcurementSource(
  token: string,
  orgId: string,
  payload: { name: string; portal_url: string; jurisdiction?: string; is_official: boolean },
): Promise<ProcurementSourceData> {
  return apiRequest<ProcurementSourceData>(`/organizations/${orgId}/sources`, {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function listOpportunities(
  token: string,
  orgId: string,
  filters?: {
    keyword?: string;
    category?: string;
    state?: string;
    tender_status?: string;
  },
): Promise<OpportunityData[]> {
  const params = new URLSearchParams();
  if (filters?.keyword?.trim()) params.set("keyword", filters.keyword.trim());
  if (filters?.category?.trim()) params.set("category", filters.category.trim());
  if (filters?.state?.trim()) params.set("state", filters.state.trim());
  if (filters?.tender_status?.trim()) params.set("tender_status", filters.tender_status.trim());
  const q = params.toString() ? `?${params.toString()}` : "";
  return apiRequest<OpportunityData[]>(`/organizations/${orgId}/opportunities${q}`, {
    method: "GET",
    token,
  });
}

export async function createOpportunity(
  token: string,
  orgId: string,
  payload: {
    source_id: string;
    external_reference: string;
    title: string;
    category: string;
    issuing_authority: string;
    state?: string;
    location?: string;
    original_url: string;
    submission_deadline?: string;
    estimated_value_inr?: string;
  },
): Promise<OpportunityData> {
  return apiRequest<OpportunityData>(`/organizations/${orgId}/opportunities`, {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function listBids(token: string, orgId: string): Promise<BidProjectData[]> {
  return apiRequest<BidProjectData[]>(`/organizations/${orgId}/bids`, {
    method: "GET",
    token,
  });
}

export async function createBid(
  token: string,
  orgId: string,
  payload: {
    title: string;
    opportunity_id?: string;
    tender_document_id?: string;
    decision?: string;
    status?: string;
    submission_deadline?: string;
    notes?: string;
  },
): Promise<BidProjectData> {
  return apiRequest<BidProjectData>(`/organizations/${orgId}/bids`, {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function updateBid(
  token: string,
  orgId: string,
  bidId: string,
  payload: { decision?: string; status?: string; submission_deadline?: string; notes?: string },
): Promise<BidProjectData> {
  return apiRequest<BidProjectData>(`/organizations/${orgId}/bids/${bidId}`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export async function deleteBid(token: string, orgId: string, bidId: string): Promise<void> {
  await apiRequest<void>(`/organizations/${orgId}/bids/${bidId}`, {
    method: "DELETE",
    token,
  });
}

export async function createBidTask(
  token: string,
  orgId: string,
  bidId: string,
  payload: { title: string; assignee_user_id?: string; credential_id?: string; due_date?: string },
): Promise<BidTaskData> {
  return apiRequest<BidTaskData>(`/organizations/${orgId}/bids/${bidId}/tasks`, {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function updateBidTask(
  token: string,
  orgId: string,
  bidId: string,
  taskId: string,
  payload: {
    status?: "todo" | "in_progress" | "done";
    assignee_user_id?: string;
    credential_id?: string;
  },
): Promise<BidTaskData> {
  return apiRequest<BidTaskData>(`/organizations/${orgId}/bids/${bidId}/tasks/${taskId}`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export async function deleteBidTask(
  token: string,
  orgId: string,
  bidId: string,
  taskId: string,
): Promise<void> {
  await apiRequest<void>(`/organizations/${orgId}/bids/${bidId}/tasks/${taskId}`, {
    method: "DELETE",
    token,
  });
}

export async function listNotifications(
  token: string,
  orgId: string,
  unreadOnly = false,
): Promise<NotificationData[]> {
  const q = unreadOnly ? "?unread_only=true" : "";
  return apiRequest<NotificationData[]>(`/organizations/${orgId}/notifications${q}`, {
    method: "GET",
    token,
  });
}

export async function markNotificationRead(
  token: string,
  orgId: string,
  notificationId: string,
): Promise<NotificationData> {
  return apiRequest<NotificationData>(
    `/organizations/${orgId}/notifications/${notificationId}/read`,
    {
      method: "PATCH",
      token,
    },
  );
}

export async function markAllNotificationsRead(
  token: string,
  orgId: string,
): Promise<{ marked_read: number }> {
  return apiRequest<{ marked_read: number }>(`/organizations/${orgId}/notifications/read-all`, {
    method: "POST",
    token,
  });
}

export async function requestPasswordReset(
  email: string,
): Promise<{ message: string; reset_token: string | null }> {
  return apiRequest("/auth/password-reset/request", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export async function confirmPasswordReset(
  token: string,
  newPassword: string,
): Promise<{ message: string }> {
  return apiRequest("/auth/password-reset/confirm", {
    method: "POST",
    body: JSON.stringify({ token, new_password: newPassword }),
  });
}

export async function fetchOrganization(
  token: string,
  orgId: string,
): Promise<OrganizationResponse> {
  return apiRequest<OrganizationResponse>(`/organizations/${orgId}`, {
    method: "GET",
    token,
  });
}

export async function updateOrganization(
  token: string,
  orgId: string,
  payload: { name?: string; city?: string; state?: string },
): Promise<OrganizationResponse> {
  return apiRequest<OrganizationResponse>(`/organizations/${orgId}`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export async function listInvitations(
  token: string,
  orgId: string,
): Promise<InvitationResponse[]> {
  return apiRequest<InvitationResponse[]>(`/organizations/${orgId}/invitations`, {
    method: "GET",
    token,
  });
}

export async function removeMember(
  token: string,
  orgId: string,
  memberId: string,
): Promise<void> {
  await apiRequest<void>(`/organizations/${orgId}/members/${memberId}`, {
    method: "DELETE",
    token,
  });
}

export interface AuditLogData {
  id: string;
  organization_id: string | null;
  actor_user_id: string | null;
  action: string;
  target_type: string | null;
  target_id: string | null;
  details: Record<string, unknown> | null;
  created_at: string;
}

export async function listAuditLogs(token: string, orgId: string): Promise<AuditLogData[]> {
  return apiRequest<AuditLogData[]>(`/organizations/${orgId}/audit-logs`, {
    method: "GET",
    token,
  });
}

export async function deleteTender(token: string, orgId: string, tenderId: string): Promise<void> {
  await apiRequest<void>(`/organizations/${orgId}/tenders/${tenderId}`, {
    method: "DELETE",
    token,
  });
}

export interface ScoringWeightsInput {
  technical: number;
  experience: number;
  scope: number;
  financial: number;
  geographic: number;
}

export async function evaluateTenderReadinessWithWeights(
  token: string,
  orgId: string,
  tenderId: string,
  weights?: ScoringWeightsInput,
): Promise<BidReadinessReportData> {
  return apiRequest<BidReadinessReportData>(
    `/organizations/${orgId}/tenders/${tenderId}/evaluate`,
    {
      method: "POST",
      token,
      body: weights ? JSON.stringify({ weights }) : undefined,
    },
  );
}

export async function listCredentialsFiltered(
  token: string,
  orgId: string,
  filters?: { category?: string; expiring_within_days?: number },
): Promise<CredentialData[]> {
  const params = new URLSearchParams();
  if (filters?.category) params.set("category", filters.category);
  if (filters?.expiring_within_days) {
    params.set("expiring_within_days", String(filters.expiring_within_days));
  }
  const q = params.toString() ? `?${params.toString()}` : "";
  return apiRequest<CredentialData[]>(`/organizations/${orgId}/credentials${q}`, {
    method: "GET",
    token,
  });
}

export async function uploadCredentialVersion(
  token: string,
  orgId: string,
  credentialId: string,
  formData: FormData,
): Promise<CredentialData> {
  const response = await fetch(
    `${getApiBaseUrl()}/organizations/${orgId}/credentials/${credentialId}/versions`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, Accept: "application/json" },
      body: formData,
    },
  );
  if (!response.ok) {
    let detail = `Version upload failed (${response.status})`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody.detail) detail = errBody.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return (await response.json()) as CredentialData;
}

export async function deleteCredential(
  token: string,
  orgId: string,
  credentialId: string,
): Promise<void> {
  await apiRequest<void>(`/organizations/${orgId}/credentials/${credentialId}`, {
    method: "DELETE",
    token,
  });
}

export async function addCorrigendum(
  token: string,
  orgId: string,
  opportunityId: string,
  payload: {
    title: string;
    summary: string;
    source_url?: string;
    new_submission_deadline?: string;
  },
): Promise<CorrigendumData> {
  return apiRequest<CorrigendumData>(
    `/organizations/${orgId}/opportunities/${opportunityId}/corrigenda`,
    {
      method: "POST",
      token,
      body: JSON.stringify(payload),
    },
  );
}

export async function downloadAuthorizedFile(
  token: string,
  path: string,
  fallbackFilename: string,
): Promise<void> {
  const response = await fetch(`${getApiBaseUrl()}${path}`, {
    method: "GET",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) {
    throw new Error(`Download failed (${response.status})`);
  }
  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = fallbackFilename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(url);
}

export interface StudentProfileData {
  id: string;
  user_id: string;
  headline: string | null;
  bio: string | null;
  current_location: string | null;
  preferred_locations: string[];
  github_url: string | null;
  linkedin_url: string | null;
  portfolio_url: string | null;
  onboarding_completed: boolean;
  completeness_score: number;
  updated_at: string;
}

export interface AcademicProfileData {
  id: string;
  user_id: string;
  college_name: string | null;
  university: string | null;
  degree: string | null;
  branch: string | null;
  current_year: number | null;
  current_semester: number | null;
  graduation_year: number | null;
  cgpa_or_percentage: number | null;
  grading_scale: string;
  active_backlogs: number;
  updated_at: string;
}

export interface StudentSkillData {
  id: string;
  name: string;
  category: string;
  proficiency: string;
  years_experience: number | null;
  created_at: string;
}

export interface CareerPreferenceData {
  id: string;
  user_id: string;
  interests: string[];
  preferred_opportunity_types: string[];
  preferred_work_modes: string[];
  min_stipend_inr: number | null;
  open_to_relocation: boolean;
  notification_daily_digest: boolean;
  notification_weekly_summary: boolean;
  deadline_alert_days: number;
  updated_at: string;
}

export interface StudentDocumentData {
  id: string;
  doc_type: string;
  title: string;
  original_filename: string | null;
  file_hash: string | null;
  file_size_bytes: number | null;
  content_type: string | null;
  external_url: string | null;
  is_primary: boolean;
  created_at: string;
}

export interface StudentFullProfileResponse {
  user_id: string;
  full_name: string;
  email: string;
  role: string;
  completeness_score: number;
  missing_sections: string[];
  profile: StudentProfileData;
  academic: AcademicProfileData;
  preferences: CareerPreferenceData;
  skills: StudentSkillData[];
  documents: StudentDocumentData[];
}

export async function fetchStudentProfile(token: string): Promise<StudentFullProfileResponse> {
  return apiRequest<StudentFullProfileResponse>("/student/profile", { method: "GET", token });
}

export async function updateStudentProfile(
  token: string,
  payload: Partial<StudentProfileData>,
): Promise<StudentFullProfileResponse> {
  return apiRequest<StudentFullProfileResponse>("/student/profile", {
    method: "PUT",
    token,
    body: JSON.stringify(payload),
  });
}

export async function updateAcademicProfile(
  token: string,
  payload: Partial<AcademicProfileData>,
): Promise<StudentFullProfileResponse> {
  return apiRequest<StudentFullProfileResponse>("/student/academic", {
    method: "PUT",
    token,
    body: JSON.stringify(payload),
  });
}

export async function updateCareerPreferences(
  token: string,
  payload: Partial<CareerPreferenceData>,
): Promise<StudentFullProfileResponse> {
  return apiRequest<StudentFullProfileResponse>("/student/preferences", {
    method: "PUT",
    token,
    body: JSON.stringify(payload),
  });
}

export async function submitStudentOnboarding(
  token: string,
  payload: {
    profile: Partial<StudentProfileData>;
    academic: Partial<AcademicProfileData>;
    preferences: Partial<CareerPreferenceData>;
    skills: Array<{ name: string; category: string; proficiency: string }>;
  },
): Promise<StudentFullProfileResponse> {
  return apiRequest<StudentFullProfileResponse>("/student/onboarding", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function addStudentSkill(
  token: string,
  payload: { name: string; category: string; proficiency?: string },
): Promise<StudentSkillData> {
  return apiRequest<StudentSkillData>("/student/skills", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function deleteStudentSkill(token: string, skillId: string): Promise<void> {
  await apiRequest<void>(`/student/skills/${skillId}`, { method: "DELETE", token });
}

export async function uploadStudentDocument(
  token: string,
  formData: FormData,
): Promise<StudentDocumentData> {
  const response = await fetch(`${getApiBaseUrl()}/student/documents`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: formData,
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({ detail: `Upload failed (${response.status})` }));
    throw new Error(err.detail || `Upload failed (${response.status})`);
  }
  return (await response.json()) as StudentDocumentData;
}

export async function deleteStudentDocument(token: string, docId: string): Promise<void> {
  await apiRequest<void>(`/student/documents/${docId}`, { method: "DELETE", token });
}

export interface OpportunityCategoryItem {
  id: string;
  slug: string;
  name: string;
  description: string | null;
}

export interface StudentOpportunityItem {
  id: string;
  external_reference: string;
  title: string;
  category: string;
  issuing_authority: string;
  location: string | null;
  state: string | null;
  work_mode: string;
  original_url: string;
  official_apply_url: string | null;
  application_open_at: string | null;
  published_at: string | null;
  submission_deadline: string | null;
  last_checked_at: string;
  stipend_min_inr: string | null;
  stipend_max_inr: string | null;
  prize_amount_inr: string | null;
  registration_fee_inr: string | null;
  tender_status: string;
  verification_status: string;
  is_open_to_all: boolean;
  popularity_count: number;
  summary: string | null;
  skills: Array<{ skill_name: string; is_mandatory: boolean }>;
  eligibility: {
    eligible_degrees: string[];
    eligible_branches: string[];
    eligible_years: number[];
    eligible_graduation_years: number[];
    eligible_universities: string[];
    eligible_colleges: string[];
    min_cgpa: number | null;
    max_active_backlogs: number | null;
    experience_required: string | null;
    eligibility_notes: string | null;
  } | null;
  is_saved: boolean;
  created_at: string;
}

export async function fetchOpportunityCategories(): Promise<OpportunityCategoryItem[]> {
  return apiRequest<OpportunityCategoryItem[]>("/opportunities/categories", { method: "GET" });
}

export async function discoverStudentOpportunities(
  token: string,
  params: Record<string, string | number | boolean | undefined>,
): Promise<StudentOpportunityItem[]> {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== "" && v !== false) {
      query.set(k, String(v));
    }
  });
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return apiRequest<StudentOpportunityItem[]>(`/opportunities${suffix}`, { method: "GET", token });
}

export async function fetchOpportunityDetail(
  token: string,
  id: string,
): Promise<StudentOpportunityItem> {
  return apiRequest<StudentOpportunityItem>(`/opportunities/${id}`, { method: "GET", token });
}

export async function toggleSaveOpportunity(
  token: string,
  id: string,
  currentlySaved: boolean,
): Promise<void> {
  await apiRequest<unknown>(`/opportunities/${id}/save`, {
    method: currentlySaved ? "DELETE" : "POST",
    token,
  });
}

export interface OpportunityMatchEvaluation {
  opportunity_id: string;
  match_score: number;
  eligibility_status: "eligible" | "likely_eligible" | "not_eligible" | "needs_verification";
  satisfied_requirements: string[];
  missing_skills: string[];
  missing_documents: string[];
  eligibility_concerns: string[];
  recommended_steps: string[];
  advisory_note: string;
}

export interface RecommendedOpportunityItem extends Omit<OpportunityMatchEvaluation, "opportunity_id" | "advisory_note"> {
  opportunity: StudentOpportunityItem;
}

export async function evaluateOpportunityMatch(
  token: string,
  opportunityId: string,
): Promise<OpportunityMatchEvaluation> {
  return apiRequest<OpportunityMatchEvaluation>(`/opportunities/${opportunityId}/match`, {
    method: "POST",
    token,
  });
}

export async function fetchRecommendedOpportunities(
  token: string,
): Promise<RecommendedOpportunityItem[]> {
  return apiRequest<RecommendedOpportunityItem[]>("/opportunities/recommended", {
    method: "GET",
    token,
  });
}

export interface StudentApplicationItem {
  id: string;
  opportunity_id: string | null;
  resume_document_id: string | null;
  title: string;
  organization_name: string;
  application_url: string | null;
  status: string;
  deadline_at: string | null;
  applied_at: string | null;
  follow_up_at: string | null;
  interview_details: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface DeadlineCalendarEvent {
  id: string;
  source_type: string;
  title: string;
  organization: string;
  status: string;
  deadline_at: string | null;
  url: string | null;
}

export interface StudentTeamItem {
  id: string;
  name: string;
  leader_user_id: string;
  opportunity_id: string | null;
  project_idea: string | null;
  max_members: number;
  status: string;
  members: Array<{ user_id: string; full_name: string; email: string; role: string }>;
}

export async function fetchStudentApplications(token: string): Promise<StudentApplicationItem[]> {
  return apiRequest<StudentApplicationItem[]>("/student/applications", { method: "GET", token });
}

export async function createStudentApplication(
  token: string,
  payload: {
    title: string;
    organization_name: string;
    application_url?: string | null;
    status?: string;
    deadline_at?: string | null;
    notes?: string | null;
    opportunity_id?: string | null;
  },
): Promise<StudentApplicationItem> {
  return apiRequest<StudentApplicationItem>("/student/applications", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function updateStudentApplication(
  token: string,
  id: string,
  payload: { status?: string; notes?: string | null; interview_details?: string | null },
): Promise<StudentApplicationItem> {
  return apiRequest<StudentApplicationItem>(`/student/applications/${id}`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export async function deleteStudentApplication(token: string, id: string): Promise<void> {
  await apiRequest<void>(`/student/applications/${id}`, { method: "DELETE", token });
}

export async function fetchDeadlineCalendar(token: string): Promise<DeadlineCalendarEvent[]> {
  return apiRequest<DeadlineCalendarEvent[]>("/student/calendar", { method: "GET", token });
}

export async function generateDeadlineReminders(
  token: string,
): Promise<{ reminders_created: number }> {
  return apiRequest<{ reminders_created: number }>("/student/notifications/generate-reminders", {
    method: "POST",
    token,
  });
}

export async function fetchStudentTeams(token: string): Promise<StudentTeamItem[]> {
  return apiRequest<StudentTeamItem[]>("/student/teams", { method: "GET", token });
}

export async function createStudentTeam(
  token: string,
  payload: { name: string; project_idea?: string; max_members?: number },
): Promise<StudentTeamItem> {
  return apiRequest<StudentTeamItem>("/student/teams", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function addStudentTeamMember(
  token: string,
  teamId: string,
  payload: { email: string; role?: string },
): Promise<void> {
  await apiRequest<unknown>(`/student/teams/${teamId}/members`, {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export interface ResumeAnalysisResult {
  id: string;
  target_opportunity_id?: string | null;
  completeness_score: number;
  extracted_skills: string[];
  extracted_education?: string[];
  extracted_projects?: string[];
  extracted_experience?: string[];
  extracted_certifications?: string[];
  ats_feedback: string[];
  missing_keywords: string[];
  improvement_checklist: string[];
  created_at: string;
}

export interface AssistantReply {
  conversation_id: string;
  answer: string;
  source_links: Array<{ title: string; url: string }>;
  messages: Array<{ role: string; content: string; source_links?: Array<{ title: string; url: string }> }>;
}

export async function analyzeStudentResume(
  token: string,
  formData: FormData,
): Promise<ResumeAnalysisResult> {
  const response = await fetch(`${getApiBaseUrl()}/student/resume/analyze`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: formData,
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({ detail: `Analysis failed (${response.status})` }));
    throw new Error(err.detail || `Analysis failed (${response.status})`);
  }
  return (await response.json()) as ResumeAnalysisResult;
}

export async function askCareerAssistant(
  token: string,
  payload: { question: string; conversation_id?: string | null },
): Promise<AssistantReply> {
  return apiRequest<AssistantReply>("/student/assistant/ask", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export interface AdminAnalyticsData {
  total_students: number;
  total_opportunities: number;
  verified_opportunities: number;
  total_applications: number;
  total_resume_analyses: number;
}

export async function fetchAdminAnalytics(token: string): Promise<AdminAnalyticsData> {
  return apiRequest<AdminAnalyticsData>("/admin/analytics", { method: "GET", token });
}

export async function adminCreateOpportunity(
  token: string,
  payload: Record<string, unknown>,
): Promise<unknown> {
  return apiRequest<unknown>("/admin/opportunities", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function adminUpdateOpportunityStatus(
  token: string,
  id: string,
  verificationStatus: string,
): Promise<unknown> {
  return apiRequest<unknown>(`/admin/opportunities/${id}`, {
    method: "PATCH",
    token,
    body: JSON.stringify({ verification_status: verificationStatus }),
  });
}

export interface OpportunitySourceItem {
  id: string;
  name: string;
  source_type: string;
  base_url: string;
  feed_url: string | null;
  is_official: boolean;
  is_active: boolean;
  robots_checked: boolean;
  last_synced_at: string | null;
  last_sync_status: string | null;
  last_error: string | null;
}

export interface IngestionRunItem {
  id: string;
  source_id: string;
  status: string;
  fetched_count: number;
  created_count: number;
  updated_count: number;
  expired_count: number;
  error_message: string | null;
  started_at: string;
  finished_at: string | null;
}

export async function adminListSources(token: string): Promise<OpportunitySourceItem[]> {
  return apiRequest<OpportunitySourceItem[]>("/admin/sources", { method: "GET", token });
}

export async function adminCreateSource(
  token: string,
  payload: {
    name: string;
    source_type: string;
    base_url: string;
    feed_url?: string | null;
    is_official?: boolean;
  },
): Promise<{ id: string; name: string }> {
  return apiRequest<{ id: string; name: string }>("/admin/sources", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function adminSyncSource(token: string, sourceId: string): Promise<IngestionRunItem> {
  return apiRequest<IngestionRunItem>(`/admin/sources/${sourceId}/sync`, {
    method: "POST",
    token,
  });
}

export async function adminListIngestionRuns(token: string): Promise<IngestionRunItem[]> {
  return apiRequest<IngestionRunItem[]>("/admin/ingestion-runs", { method: "GET", token });
}

export async function adminExpireOpportunities(token: string): Promise<{ expired_count: number }> {
  return apiRequest<{ expired_count: number }>("/admin/expire-opportunities", {
    method: "POST",
    token,
  });
}

export async function fetchLiveOpportunityStats(): Promise<{
  total_live: number;
  by_category: Record<string, number>;
  last_checked_at: string | null;
}> {
  return apiRequest("/opportunities/live-stats", { method: "GET" });
}

export async function adminBootstrapDefaultSources(token: string): Promise<{
  sources_count: number;
  runs: Array<{ source: string; status: string; fetched: number; created: number }>;
}> {
  return apiRequest("/admin/sources/bootstrap-defaults?sync_now=true", { method: "POST", token });
}

export async function adminToggleSource(token: string, sourceId: string): Promise<{ id: string; is_active: boolean }> {
  return apiRequest(`/admin/sources/${sourceId}/toggle`, { method: "PATCH", token });
}

export async function adminVerifyOpportunity(
  token: string,
  opportunityId: string,
  newStatus = "verified",
): Promise<{ id: string; verification_status: string }> {
  return apiRequest(`/admin/opportunities/${opportunityId}/verify?new_status=${encodeURIComponent(newStatus)}`, {
    method: "POST",
    token,
  });
}

// --- Smart Notifications v2 ---
export interface NotificationPreferenceData {
  in_app_enabled: boolean;
  email_enabled: boolean;
  telegram_chat_id: string | null;
  whatsapp_number: string | null;
  immediate_alerts: boolean;
  daily_digest: boolean;
  weekly_digest: boolean;
  reminder_days: number[];
  quiet_hours_start: number | null;
  quiet_hours_end: number | null;
  preferred_categories: string[];
  min_match_score: number;
  unsubscribed_email: boolean;
}

export async function fetchNotificationPreferences(token: string): Promise<NotificationPreferenceData> {
  return apiRequest("/student/notifications/preferences", { method: "GET", token });
}

export async function updateNotificationPreferences(
  token: string,
  payload: NotificationPreferenceData,
): Promise<NotificationPreferenceData> {
  return apiRequest("/student/notifications/preferences", {
    method: "PUT",
    token,
    body: JSON.stringify(payload),
  });
}

// --- Google Calendar & GitHub Integrations ---
export async function fetchGoogleStatus(token: string): Promise<{
  oauth_configured: boolean;
  connected: boolean;
  google_email: string | null;
  sync_mode: string;
  synced_categories: string[];
  last_synced_at: string | null;
  events: Array<{
    id: string;
    title: string;
    event_type: string;
    event_start_at: string;
    sync_status: string;
  }>;
}> {
  return apiRequest("/integrations/google/status", { method: "GET", token });
}

export async function getGoogleConnectUrl(token: string): Promise<{ authorize_url: string }> {
  return apiRequest("/integrations/google/connect-url", { method: "GET", token });
}

export async function disconnectGoogle(token: string): Promise<void> {
  return apiRequest("/integrations/google/disconnect", { method: "DELETE", token });
}

export async function syncOpportunityToGoogle(
  token: string,
  opportunityId: string,
  reminderMinutes = 1440,
): Promise<{ id: string; external_event_id: string; sync_status: string }> {
  return apiRequest(`/integrations/google/sync-opportunity/${opportunityId}`, {
    method: "POST",
    token,
    body: JSON.stringify({ reminder_minutes: reminderMinutes }),
  });
}

export async function fetchGitHubStatus(token: string): Promise<{
  oauth_configured: boolean;
  connected: boolean;
  github_username: string | null;
  profile_url: string | null;
  public_repos_count: number;
  followers_count: number;
  repositories: Array<{
    id: string;
    name: string;
    html_url: string;
    description: string | null;
    primary_language: string | null;
    stars_count: number;
    portfolio_summary: string | null;
    is_published_to_portfolio: boolean;
  }>;
  inferred_skills: Array<{
    skill_name: string;
    evidence_type: string;
    repo_count: number;
    confidence_note: string;
  }>;
}> {
  return apiRequest("/integrations/github/status", { method: "GET", token });
}

export async function getGitHubConnectUrl(token: string): Promise<{ authorize_url: string }> {
  return apiRequest("/integrations/github/connect-url", { method: "GET", token });
}

export async function syncGitHubNow(token: string): Promise<{ repositories_synced: number; skills_inferred: number }> {
  return apiRequest("/integrations/github/sync", { method: "POST", token });
}

export async function updateGitHubPortfolio(
  token: string,
  repoId: string,
  payload: { portfolio_summary: string; is_published_to_portfolio: boolean },
): Promise<unknown> {
  return apiRequest(`/integrations/github/repositories/${repoId}/portfolio`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export async function disconnectGitHub(token: string): Promise<void> {
  return apiRequest("/integrations/github/disconnect", { method: "DELETE", token });
}

// --- Advanced Career Intelligence ---
export interface SkillGapProjectItem {
  title: string;
  stack: string[];
  problem_statement: string;
  deliverables: string[];
}

export interface SkillGapReportItem {
  id: string;
  target_role: string;
  current_skills: string[];
  required_skills: string[];
  missing_skills: string[];
  learning_order: string[];
  suggested_projects: SkillGapProjectItem[];
  readiness_score: number;
  created_at: string;
}

export interface RoadmapWeekItem {
  week: number;
  goal: string;
  skills: string[];
  third_party_resources: string[];
  project_milestone: string;
}

export interface CareerRoadmapItem {
  id: string;
  target_role: string;
  weekly_hours: number;
  duration_weeks: number;
  weeks: RoadmapWeekItem[];
  completed_weeks: number[];
  created_at: string;
}

export interface InterviewQuestionItem {
  id: number;
  question: string;
  focus_area: string;
}

export interface InterviewSessionItem {
  id: string;
  target_role: string;
  session_type: string;
  questions: InterviewQuestionItem[];
  feedback: { clarity_note?: string; next_steps?: string[]; answered_count?: number };
  created_at?: string;
}

export interface TeammateItem {
  user_id: string;
  full_name: string;
  college_name: string | null;
  degree: string | null;
  branch: string | null;
  skills: string[];
  preferred_roles: string[];
  availability_note: string | null;
}

export interface TeamInvitationItem {
  id: string;
  team_id: string;
  role: string;
  message: string | null;
  status: string;
  created_at: string;
}

export interface CollegeDashboardData {
  institution: { id: string; name: string; code: string } | null;
  aggregated_metrics: {
    registered_students: number;
    avg_profile_completeness: number;
    applications_submitted: number;
    opportunities_available: number;
  };
  department_breakdown: Array<{ department: string; students: number }>;
  top_skills: Array<{ skill: string; count: number }>;
}

export interface AutopilotRuleConfig {
  is_enabled: boolean;
  categories: string[];
  preferred_work_modes: string[];
  target_roles: string[];
  min_match_score: number;
  auto_sync_calendar: boolean;
  notify_on_match: boolean;
}

export interface AutopilotStatusData {
  rule: AutopilotRuleConfig;
  google_calendar_connected: boolean;
  human_approval_policy: string;
  runs: Array<{
    id: string;
    status: string;
    matched_count: number;
    high_match_count: number;
    notifications_sent: number;
    calendar_synced: number;
    summary: string;
    ran_at: string;
  }>;
}

export async function createSkillGap(token: string, targetRole: string): Promise<SkillGapReportItem> {
  return apiRequest("/student/career/skill-gap", {
    method: "POST",
    token,
    body: JSON.stringify({ target_role: targetRole }),
  });
}

export async function listSkillGaps(token: string): Promise<SkillGapReportItem[]> {
  return apiRequest("/student/career/skill-gaps", { method: "GET", token });
}

export async function createCareerRoadmap(
  token: string,
  payload: { target_role: string; weekly_hours: number; duration_weeks: number },
): Promise<CareerRoadmapItem> {
  return apiRequest("/student/career/roadmap", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function listCareerRoadmaps(token: string): Promise<CareerRoadmapItem[]> {
  return apiRequest("/student/career/roadmaps", { method: "GET", token });
}

export async function toggleRoadmapWeek(
  token: string,
  roadmapId: string,
  weekNumber: number,
): Promise<{ id: string; completed_weeks: number[] }> {
  return apiRequest(`/student/career/roadmaps/${roadmapId}/toggle-week?week_number=${weekNumber}`, {
    method: "PATCH",
    token,
  });
}

export async function startInterviewSession(
  token: string,
  payload: { target_role: string; session_type: string },
): Promise<InterviewSessionItem> {
  return apiRequest("/student/career/interview/start", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function submitInterviewAnswers(
  token: string,
  sessionId: string,
  answers: Array<{ id: number; answer: string }>,
): Promise<{ id: string; feedback: InterviewSessionItem["feedback"] }> {
  return apiRequest(`/student/career/interview/${sessionId}/submit`, {
    method: "POST",
    token,
    body: JSON.stringify({ answers }),
  });
}

// --- Collaboration ---
export async function updateCollaborationVisibility(
  token: string,
  payload: { is_discoverable: boolean; looking_for_team: boolean; preferred_roles: string[]; availability_note?: string },
): Promise<{ is_discoverable: boolean; looking_for_team: boolean; preferred_roles: string[] }> {
  return apiRequest("/student/collaboration/visibility", {
    method: "PUT",
    token,
    body: JSON.stringify(payload),
  });
}

export async function discoverTeammates(token: string, skill?: string, branch?: string): Promise<TeammateItem[]> {
  const params = new URLSearchParams();
  if (skill) params.set("skill", skill);
  if (branch) params.set("branch", branch);
  const qs = params.toString();
  return apiRequest(`/student/collaboration/teammates${qs ? `?${qs}` : ""}`, { method: "GET", token });
}

export async function listTeamInvitations(token: string): Promise<TeamInvitationItem[]> {
  return apiRequest("/student/collaboration/invitations", { method: "GET", token });
}

export async function respondTeamInvitation(
  token: string,
  id: string,
  decision: "accepted" | "rejected",
): Promise<{ id: string; status: string }> {
  return apiRequest(`/student/collaboration/invitations/${id}?decision=${decision}`, { method: "PATCH", token });
}

// --- College Intelligence ---
export async function createInstitution(
  token: string,
  payload: { name: string; code: string; city?: string; state?: string },
): Promise<{ id: string; name: string; code: string }> {
  return apiRequest("/college/institutions", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function fetchCollegeDashboard(token: string, department?: string): Promise<CollegeDashboardData> {
  const qs = department ? `?department=${encodeURIComponent(department)}` : "";
  return apiRequest(`/college/dashboard${qs}`, { method: "GET", token });
}

// --- Opportunity Autopilot ---
export async function fetchAutopilotStatus(token: string): Promise<AutopilotStatusData> {
  return apiRequest("/student/autopilot/status", { method: "GET", token });
}

export async function updateAutopilotRules(token: string, payload: AutopilotRuleConfig): Promise<AutopilotRuleConfig> {
  return apiRequest("/student/autopilot/rules", {
    method: "PUT",
    token,
    body: JSON.stringify(payload),
  });
}

export async function runAutopilotNow(token: string): Promise<{ status: string; summary: string }> {
  return apiRequest("/student/autopilot/run", { method: "POST", token });
}

export interface AdminControlCenterData {
  total_sources: number;
  active_sources: number;
  healthy_sources: number;
  failed_sources: number;
  pending_verification: number;
  expired_opportunities: number;
  duplicates_detected: number;
  changes_recorded: number;
  unresolved_errors: number;
}

export async function fetchAdminControlCenter(token: string): Promise<AdminControlCenterData> {
  return apiRequest("/admin/control-center", { method: "GET", token });
}

export async function adminVerificationQueue(token: string): Promise<Array<{
  id: string;
  title: string;
  issuing_authority: string;
  category: string;
  verification_status: string;
  official_apply_url: string;
}>> {
  return apiRequest("/admin/verification-queue", { method: "GET", token });
}
