// ONE place for every call to the backend.
//
// Why a separate file? If every page wrote its own fetch(), we would repeat the
// URL, the Authorization header and the error handling everywhere and forget
// one of them. Pages call small functions like getHealth() and never see
// fetch() or headers.

import { getToken } from "./auth";
import { API_URL } from "./config";
import type {
  AgentProposal,
  AgentRun,
  AgentSwitch,
  Addon,
  AdvisorResponse,
  AiLogRow,
  KbDocument,
  ReferredProposal,
  StaffClaim,
  CompareResponse,
  ClaimDetail,
  ClaimInput,
  ClaimPolicy,
  ClaimSummary,
  Decision,
  Health,
  KnowledgeAnswer,
  PlanFilters,
  PlanListResponse,
  Policy,
  Profile,
  ProposalInput,
  QuoteBreakdown,
  QuoteRequest,
  Receipt,
  SavedQuote,
} from "./types";

// For 422 (validation) FastAPI sends detail as a LIST of problems:
// [{ loc: ["body", "email"], msg: "value is not a valid email address" }]
interface ValidationIssue {
  loc: (string | number)[];
  msg: string;
}

function isValidationIssue(value: unknown): value is ValidationIssue {
  if (typeof value !== "object" || value === null) return false;
  const v = value as { loc?: unknown; msg?: unknown };
  return Array.isArray(v.loc) && typeof v.msg === "string";
}

// Turn whatever the backend sent into one readable string.
function extractDetail(body: unknown, status: number): string {
  if (typeof body === "object" && body !== null && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((d) =>
          isValidationIssue(d) ? `${d.loc.slice(1).join(".")}: ${d.msg}` : "Invalid input",
        )
        .join("; ");
    }
  }
  return `Request failed (HTTP ${status})`;
}

// <T> is the type of the JSON we expect back. The caller promises it
// (request<Health>(...)); TypeScript cannot verify what the server really sends.
// Pass method, body, etc. in `options` (same as fetch). To send JSON use:
//   request<X>("/path", { method: "POST", body: JSON.stringify(data) })
export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  // JSON bodies are strings. A form (login) or a file (FormData) sets its own type,
  // so we only add the JSON header when the body really is JSON.
  if (typeof options.body === "string") {
    headers.set("Content-Type", "application/json");
  }
  const token = getToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_URL}${path}`, { ...options, headers });

  // The body might be empty or not JSON on some errors, so parse carefully.
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  if (!response.ok) {
    throw new Error(extractDetail(body, response.status));
  }
  return body as T;
}

// ---------------------------------------------------------------------------
// Each feature adds its functions below (one small function per endpoint).
// ---------------------------------------------------------------------------

export function getHealth(): Promise<Health> {
  return request<Health>("/health");
}

// Plans (public): every plan with its exact premium for these members and cover.
// Search, filters and sort run on the server in one SQL query.
export function getPlans(
  members: number[],
  cover: number,
  filters: PlanFilters = {},
): Promise<PlanListResponse> {
  const query = new URLSearchParams({ members: members.join(","), cover: String(cover) });
  if (filters.q) query.set("q", filters.q);
  if (filters.noCopay) query.set("noCopay", "true");
  if (filters.maternity) query.set("maternity", "true");
  if (filters.maxPremium) query.set("maxPremium", String(filters.maxPremium));
  if (filters.sort) query.set("sort", filters.sort);
  return request<PlanListResponse>(`/api/plans?${query}`);
}

// Compare (public): up to 3 plans side by side. members + cover add the premiums.
export function comparePlans(
  ids: string[],
  members: number[] | null,
  cover: number | null,
): Promise<CompareResponse> {
  const query = new URLSearchParams({ ids: ids.join(",") });
  if (members && members.length > 0 && cover) {
    query.set("members", members.join(","));
    query.set("cover", String(cover));
  }
  return request<CompareResponse>(`/api/plans/compare?${query}`);
}

// Add-ons (public): optional covers with their yearly price.
export function getAddons(): Promise<Addon[]> {
  return request<Addon[]>("/api/addons");
}

// Quote preview (public): the full premium breakdown. Called again on every change.
export function previewQuote(quote: QuoteRequest): Promise<QuoteBreakdown> {
  return request<QuoteBreakdown>("/api/quotes/preview", {
    method: "POST",
    body: JSON.stringify(quote),
  });
}

// Save quote (login required): the server prices it again and keeps it for 7 days.
export function saveQuote(quote: QuoteRequest): Promise<SavedQuote> {
  return request<SavedQuote>("/api/quotes", {
    method: "POST",
    body: JSON.stringify(quote),
  });
}

// AI-B: question about policies. planId = the plan being viewed (optional).
// Login required (the backend answers 401 without a token). request() adds the token, so
// a customer with a policy gets the wording version of THEIR policy.
export function askKnowledge(question: string, planId: string | null): Promise<KnowledgeAnswer> {
  return request<KnowledgeAnswer>("/api/ai/knowledge/ask", {
    method: "POST",
    body: JSON.stringify({ question, planId }),
  });
}

// AI-A: describe the family in plain words, get ranked plans back.
export function askAdvisor(message: string): Promise<AdvisorResponse> {
  return request<AdvisorResponse>("/api/ai/advisor", {
    method: "POST",
    body: JSON.stringify({ message }),
  });
}

// Proposal, payment and policies (Abhishek)
export const submitProposal = (body: ProposalInput) =>
  request<Decision>("/api/proposals", {method: "POST", body: JSON.stringify(body)});
export const payProposal = (body: {proposalId: number; method: string; sandboxToken: string; idempotencyKey: string}) =>
  request<Receipt>("/api/payments", {method: "POST", body: JSON.stringify(body)});
export const listPolicies = (page: number) =>
  request<{items: Policy[]; hasNext: boolean}>(`/api/policies?page=${page}`);
export const cancelPolicy = (id: number) =>
  request<{refund: string}>(`/api/policies/${id}/cancel`, {method: "POST"});
// Renew now: pays the next policy year. Same sandbox token and idempotency key rules as buying.
export const renewPolicy = (id: number, body: {method: string; sandboxToken: string; idempotencyKey: string}) =>
  request<Receipt>(`/api/policies/${id}/renew`, {method: "POST", body: JSON.stringify(body)});

// Register, login and claims (Harshita)
export type RegisterInput = {fullName: string; dob: string; mobile: string; email: string; pan: string; pinCode: string; password: string; consent: boolean};
type TokenReply = {access_token: string; role: string};

export const register = (body: RegisterInput) =>
  request<TokenReply & {profile: Profile}>("/api/auth/register", {method: "POST", body: JSON.stringify(body)});
// Login is the standard OAuth2 form ("username" + "password"), not JSON: the /docs page uses it too.
export const login = (username: string, password: string) =>
  request<TokenReply>("/api/auth/login", {method: "POST", body: new URLSearchParams({username, password})});
export const getMe = () => request<Profile>("/api/auth/me");
// KYC portal (pages/Kyc.tsx): 1. mobile OTP (sandbox 123456), 2. PAN, name and date of birth.
export const sendKycOtp = () =>
  request<{sentTo: string; sandboxNote: string}>("/api/auth/kyc/otp/send", {method: "POST"});
export const verifyKycOtp = (otp: string) =>
  request<Profile>("/api/auth/kyc/otp/verify", {method: "POST", body: JSON.stringify({otp})});
export const verifyKyc = (body: {fullName: string; dob: string; pan: string}) =>
  request<Profile>("/api/auth/kyc/verify", {method: "POST", body: JSON.stringify(body)});

// Staff desk (pages/StaffDesk.tsx). The server checks the role on every call (403 otherwise).
export const listReferredProposals = () => request<ReferredProposal[]>("/api/staff/proposals");
export const reviewProposal = (id: number, decision: "ACCEPT" | "DECLINE", note: string) =>
  request<{proposalId: number; status: string}>(`/api/staff/proposals/${id}/review`,
    {method: "POST", body: JSON.stringify({decision, note})});
export const listStaffClaims = () => request<StaffClaim[]>("/api/staff/claims");
export const decideClaim = (claimNo: string, decision: "APPROVE" | "REJECT", note: string,
                            approvedAmount: string | null) =>
  request<{claimNo: string; decision: string}>(`/api/staff/claims/${claimNo}/decision`,
    {method: "POST", body: JSON.stringify({decision, note, approvedAmount})});
export const listKbDocuments = () => request<KbDocument[]>("/api/staff/documents");
export const listAiLogs = () => request<AiLogRow[]>("/api/staff/ai-logs");

export const listClaimPolicies = () => request<ClaimPolicy[]>("/api/claims/policies");
export const raiseClaim = (body: ClaimInput) =>
  request<ClaimDetail>("/api/claims", {method: "POST", body: JSON.stringify(body)});
export const listClaims = () => request<ClaimSummary[]>("/api/claims");
export const getClaim = (claimNo: string) => request<ClaimDetail>(`/api/claims/${claimNo}`);
export function uploadClaimDocument(claimNo: string, docType: string, file: File): Promise<ClaimDetail> {
  const form = new FormData(); // the browser sets the multipart Content-Type itself
  form.append("file", file);
  return request<ClaimDetail>(`/api/claims/${claimNo}/documents/${docType}`, {method: "POST", body: form});
}

// AI-C agents (pages/Agents.tsx). Staff only: the server checks the role (403 otherwise).
export const getAgentSwitches = () => request<{switches: AgentSwitch[]}>("/api/agents/status");
export const setAgentSwitch = (agent: string, enabled: boolean) =>
  request<AgentSwitch>("/api/agents/switch", {method: "POST", body: JSON.stringify({agent, enabled})});
export const runAgent = (goal: string, claimNo: string | null) =>
  request<AgentRun>("/api/agents/run", {method: "POST", body: JSON.stringify({goal, claimNo})});
export const listAgentRuns = () => request<AgentRun[]>("/api/agents/runs");
export const listAgentProposals = () => request<AgentProposal[]>("/api/agents/proposals");
export const decideAgentProposal = (id: number, action: "ACCEPT" | "DISMISS", note: string) =>
  request<{proposalId: number; status: string}>(`/api/agents/proposals/${id}/decide`,
    {method: "POST", body: JSON.stringify({action, note})});
