// Shared types: each feature adds its types here.
// They describe the JSON shapes the backend sends, so TypeScript can catch typos.

export interface Health {
  status: string;
}

// ---------- Plans and quotes (Vaibhav): GET /api/plans, POST /api/quotes/preview ----------
export interface PlanCard {
  planId: string;
  insurer: string;
  planName: string;
  annualPremium: number; // from the premium engine; the browser never calculates prices
  roomRent: string;
  copayPct: number;
  pedWaitMonths: number;
  restoration: string;
  hasMaternity: boolean;
  maternityCover: string;
  cashlessHospitals: number;
  claimSettlementPct: number;
  popular: boolean; // "Popular" label (SS-B5)
}

export interface PlanListResponse {
  members: number[];
  cover: number;
  familyType: string; // "2A1C" = 2 adults, 1 child
  ageBand: string; // age band of the eldest, e.g. "31-35"
  plans: PlanCard[]; // cheapest first
  notOffered: { planId: string; planName: string }[]; // e.g. Premier Health at 5 lakh
}

// Search, filters and sort for GET /api/plans (all run in one SQL query on the server)
export type PlanSort = "premium" | "premium_desc" | "wait" | "hospitals" | "claims";

export interface PlanFilters {
  q?: string;
  noCopay?: boolean;
  maternity?: boolean;
  maxPremium?: number;
  sort?: PlanSort;
}

// GET /api/plans/compare: annualPremium is null without members + cover, or if not offered
export type ComparePlan = Omit<PlanCard, "annualPremium"> & { annualPremium: number | null };

export interface CompareResponse {
  members: number[] | null;
  cover: number | null;
  plans: ComparePlan[];
}

// GET /api/addons
export interface Addon {
  code: string;
  name: string;
  price: number;
}

export interface QuoteRequest {
  planId: string;
  members: number[];
  cover: number;
  addons: string[];
}

export interface AddonLine {
  code: string;
  name: string;
  price: number;
}

export interface QuoteBreakdown {
  planId: string;
  planName: string;
  insurer: string;
  sumInsured: number;
  memberAges: number[];
  familyType: string;
  ageBand: string;
  basePremium: number;
  familyFactor: number;
  ageFactor: number;
  planPremium: number;
  discountRate: number; // 0.05 = 5%
  discount: number;
  addons: AddonLine[];
  addonsTotal: number;
  taxRate: number;
  taxes: number;
  total: number;
  monthlyEquivalent: number;
}

// POST /api/quotes (login required): the breakdown plus the saved quote's ids
export interface SavedQuote extends QuoteBreakdown {
  quoteId: number; // the proposal page opens /proposal?quoteId=<this>
  quoteRef: string; // e.g. "FS-10L-2026-0001"
  validTill: string; // ISO date, DEMO_TODAY + 7 days
}

// ---------- AI-B knowledge assistant (Hemant): POST /api/ai/knowledge/ask ----------
export interface KnowledgeSource {
  document: string;
  section: string;
  version: string;
  excerpt: string; // the approved text the answer came from
}

export interface KnowledgeAnswer {
  answer: string;
  confidence: "HIGH" | "MEDIUM" | "LOW";
  sources: KnowledgeSource[];
  followUpRequired: boolean;
}

// ---------- AI-A plan advisor (Hemant): POST /api/ai/advisor (PS 3.9 contract) ----------
export interface Recommendation {
  planId: string;
  insurer: string;
  planName: string;
  annualPremium: number; // from the rating engine, never from the model
  reason: string;
  withinBudget: boolean;
  flags: string[]; // e.g. "Above budget by INR 2,951"
}

export interface ExcludedPlan {
  planName: string;
  why: string;
}

export interface AdvisorResponse {
  interpretedRequirement: string | null;
  members: number[];
  coverAmount: number | null;
  budget: number | null;
  recommendations: Recommendation[];
  excludedPlans: ExcludedPlan[];
  clarifyingQuestion: string | null;
  message: string | null; // no-promise answer, "no plan fits", underwriting warning
  fallback: boolean; // true = model unavailable, send the user to Compare
  disclaimer: string;
}

// ---------- Proposal, payment and policies (Abhishek) ----------
export type InsuredMember = {name: string; dob: string; relationship: "SELF" | "SPOUSE" | "CHILD"; condition: string | null; conditionSince: string | null};
export type ProposalInput = {quoteId: number; members: InsuredMember[]; nomineeName: string; nomineeRelationship: string; nomineeShare: number; address: string; declarationAccepted: boolean; wordingRead: boolean};
export type Decision = {proposalId: number; status: "ACCEPTED" | "REFERRED" | "DECLINED"; reason: string; total: string};
export type Receipt = {paymentId: number; amount: string; status: "SUCCESS" | "FAILED"; policyNo: string | null; policyYear: number}; // policyYear: 1 = bought, 2+ = a renewal
export type Policy = {id: number; policyNo: string; planId: string; plan: string; insurer: string; sumInsured: number; premiumPaid: string; startDate: string; endDate: string; freeLookEnd: string; wordingVersion: string; members: string[]; nominee: string | null; status: string; renewalDays: number; graceEnd: string; canCancel: boolean; canRenew: boolean; renewalOpens: string; renewalAmount: string | null};

// ---------- Register, login and claims (Harshita) ----------
export type Profile = {id: number; email: string; mobile: string; role: string; fullName: string | null; dob: string | null; pinCode: string | null; panMasked: string | null; kycStatus: "PENDING" | "VERIFIED" | null; mobileVerified: boolean | null};
export type ClaimPolicy = {id: number; policyNo: string; plan: string; startDate: string; endDate: string; members: {id: number; name: string}[]};
export type ClaimInput = {policyId: number; memberId: number; hospital: string; admissionDate: string; mode: "CASHLESS" | "REIMBURSEMENT"; estimate: number};
export type ClaimSummary = {claimNo: string; policyNo: string; member: string; hospital: string; admissionDate: string; mode: string; estimate: string; status: string};
export type TrackerStep = {step: string; status: "DONE" | "IN_PROGRESS" | "PENDING"; date: string | null; note: string | null};
export type ClaimDocument = {type: string; label: string; status: "RECEIVED" | "DUE"; date: string | null};
export type ClaimDetail = {claimNo: string; policyNo: string; plan: string; member: string; hospital: string; admissionDate: string; mode: string; estimate: string; status: string; steps: TrackerStep[]; documents: ClaimDocument[]};

// ---------- Staff desk (backend/routers/staff.py) ----------
export interface ReferredMember {
  name: string;
  relationship: string;
  age: number;
  condition: string | null;
  conditionSince: string | null;
}
export interface ReferredProposal {
  proposalId: number;
  customer: string | null;
  plan: string;
  cover: number;
  total: string;
  reason: string;
  submittedOn: string;
  members: ReferredMember[];
}
export interface StaffClaim {
  claimNo: string;
  policyNo: string;
  plan: string;
  member: string;
  hospital: string;
  admissionDate: string;
  mode: string;
  estimate: string;
  sumInsured: number;
  status: string;
  documentsDue: number;
  decidedBy: string;          // who may decide it under the authority limit
  canDecide: boolean;         // the logged-in staff member may decide it now
  decision: "APPROVED" | "REJECTED" | null;
  decisionNote: string | null;
  decidedOn: string | null;
  approvedAmount: string | null;
}
export interface KbDocument {
  title: string;
  type: string;
  planId: string | null;
  version: string;
  effectiveDate: string;
  supersededOn: string | null;
  audience: string;
  sourceFile: string;
  extractedWith: "markdown" | "docling";  // a PDF is read by Docling
  chunks: number;
  indexed: boolean;
}
export interface AiLogRow {
  id: number;
  module: string;
  input: string;
  sources: string;
  confidence: string | null;
  status: string;
  latencyMs: number;
  at: string;
  user: string;
}

// AI-C agents (pages/Agents.tsx). The shapes match backend/routers/agents.py.
export interface AgentSwitch {
  agent: string; // ALL, INTAKE, ELIGIBILITY or RENEWAL
  enabled: boolean;
}

export interface AgentStep {
  stepNo: number;
  agent: string;
  tool: string;
  input: string; // JSON text, shown as it was stored
  output: string;
  status: "OK" | "BLOCKED";
  guardrail: string | null; // G1 to G8
  reason: string;
  sources: string;
  confidence: number | null;
  at: string;
  approver: string | null; // the person, on the step where a person decided
}

export interface AgentRun {
  runId: number;
  agent: string;
  goal: string;
  status: "RUNNING" | "DONE" | "BLOCKED" | "FAILED";
  summary: string;
  claimNo: string | null;
  startedAt: string;
  steps: AgentStep[];
}

export interface AgentProposal {
  id: number;
  claimNo: string;
  policyNo: string;
  member: string;
  hospital: string;
  estimate: string;
  claimStatus: string;
  decision: "APPROVE" | "REJECT";
  amount: string | null;
  reasons: string[];
  sources: string;
  confidence: number;
  requiredRole: "CLAIMS_OFFICER" | "CLAIMS_MANAGER";
  status: "PENDING" | "ACCEPTED" | "DISMISSED";
  decidedNote: string | null;
  decidedBy: string | null;
  canAccept: boolean;
  canDismiss: boolean;
}
