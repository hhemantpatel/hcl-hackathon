// Shared types: each feature adds its types here.
// They describe the JSON shapes the backend sends, so TypeScript can catch typos.

export interface Health {
  status: string;
}

export type InsuredMember = {name: string; dob: string; relationship: "SELF" | "SPOUSE" | "CHILD"; condition: string | null; conditionSince: string | null};
export type ProposalInput = {quoteId: number; members: InsuredMember[]; nomineeName: string; nomineeRelationship: string; nomineeShare: number; address: string; declarationAccepted: boolean; wordingRead: boolean};
export type Decision = {proposalId: number; status: "ACCEPTED" | "REFERRED" | "DECLINED"; reason: string; total: string};
export type Receipt = {paymentId: number; amount: string; status: "SUCCESS" | "FAILED"; policyNo: string | null};
export type Policy = {id: number; policyNo: string; planId: string; plan: string; insurer: string; sumInsured: number; premiumPaid: string; startDate: string; endDate: string; freeLookEnd: string; wordingVersion: string; members: string[]; nominee: string | null; status: string; renewalDays: number; graceEnd: string; canCancel: boolean};
