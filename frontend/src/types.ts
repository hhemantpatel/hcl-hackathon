// Shared types: each feature adds its types here.
// They describe the JSON shapes the backend sends, so TypeScript can catch typos.

export interface Health {
  status: string;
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
export type Receipt = {paymentId: number; amount: string; status: "SUCCESS" | "FAILED"; policyNo: string | null};
export type Policy = {id: number; policyNo: string; planId: string; plan: string; insurer: string; sumInsured: number; premiumPaid: string; startDate: string; endDate: string; freeLookEnd: string; wordingVersion: string; members: string[]; nominee: string | null; status: string; renewalDays: number; graceEnd: string; canCancel: boolean};
