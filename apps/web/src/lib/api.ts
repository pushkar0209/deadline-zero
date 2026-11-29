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
