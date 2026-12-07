// ONE place for every call to the backend.
//
// Why a separate file? If every page wrote its own fetch(), we would repeat the
// URL, the Authorization header and the error handling everywhere and forget
// one of them. Pages call small functions like getHealth() and never see
// fetch() or headers.

import { getToken } from "./auth";
import { API_URL } from "./config";
import type {
  Addon,
  AdvisorResponse,
  CompareResponse,
  Decision,
  Health,
  KnowledgeAnswer,
  PlanFilters,
  PlanListResponse,
  Policy,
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
  headers.set("Content-Type", "application/json");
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
// Login is optional: request() adds the token if there is one, so a customer
// with a policy gets the wording version of THEIR policy.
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
