// Owner: Hemant. Staff desk (PS 3.3): one page, the section depends on the staff role.
//   UNDERWRITER      -> referred proposals: accept or decline with a note
//   CLAIMS_OFFICER   -> claims queue, may decide claims up to INR 1,00,000
//   CLAIMS_MANAGER   -> claims queue, may decide any claim
//   ADMIN            -> knowledge documents (versions, indexing) and the AI audit log
// The role comes from /api/auth/me (the database), and the server checks it again on every
// call, so changing localStorage in the browser gives a 403, not staff powers.
import { useEffect, useState } from "react";
import {
  decideClaim,
  getMe,
  listAiLogs,
  listKbDocuments,
  listReferredProposals,
  listStaffClaims,
  reviewProposal,
} from "../api";
import type { AiLogRow, KbDocument, ReferredProposal, StaffClaim } from "../types";

const ROLE_NAMES: Record<string, string> = {
  UNDERWRITER: "Underwriter",
  CLAIMS_OFFICER: "Claims officer",
  CLAIMS_MANAGER: "Senior claims manager",
  ADMIN: "Admin",
};

function inr(amount: string | number): string {
  return "INR " + Number(amount).toLocaleString("en-IN");
}

export default function StaffDesk() {
  const [role, setRole] = useState<string | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getMe()
      .then((me) => setRole(me.role))
      .catch((err: Error) => setError(err.message));
  }, []);

  if (error) return <p className="error">{error}</p>;
  if (role === null) return <p className="muted">Loading…</p>;
  if (role === "CUSTOMER") return <p className="card">The staff desk is for SecureShield staff only.</p>;

  return (
    <div className="staff-desk">
      <span className="eyebrow">Staff desk</span>
      <h1>{ROLE_NAMES[role] ?? role}</h1>
      {role === "UNDERWRITER" && <UnderwriterQueue />}
      {(role === "CLAIMS_OFFICER" || role === "CLAIMS_MANAGER") && <ClaimsQueue role={role} />}
      {role === "ADMIN" && <AdminPanel />}
    </div>
  );
}

// ---------- Underwriter ----------

function UnderwriterQueue() {
  const [proposals, setProposals] = useState<ReferredProposal[] | null>(null);
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  function load() {
    listReferredProposals().then(setProposals).catch((err: Error) => setError(err.message));
  }
  useEffect(load, []);

  async function review(id: number, decision: "ACCEPT" | "DECLINE") {
    setError("");
    try {
      const result = await reviewProposal(id, decision, notes[id] ?? "");
      setMessage(`Proposal #${id} is now ${result.status}.`);
      load();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  if (proposals === null) return <p className="muted">Loading referred proposals…</p>;
  return (
    <section>
      <p className="muted">
        Proposals the rules referred to a person (serious condition, cover above 20 lakh). Accepting
        lets the customer pay; declining is final. Every decision needs a note.
      </p>
      {message && <p className="notice">{message}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {proposals.length === 0 && <p className="card">No referred proposals waiting.</p>}
      {proposals.map((p) => (
        <article key={p.proposalId} className="card staff-item">
          <h2>
            Proposal #{p.proposalId} · {p.customer ?? "Customer"}
          </h2>
          <p>
            {p.plan} · cover {inr(p.cover)} · {inr(p.total)} a year · submitted {p.submittedOn}
          </p>
          <p className="staff-reason">Referred because: {p.reason}</p>
          <table className="staff-table">
            <thead>
              <tr><th>Member</th><th>Relationship</th><th>Age</th><th>Declared condition</th></tr>
            </thead>
            <tbody>
              {p.members.map((m) => (
                <tr key={m.name + m.age}>
                  <td>{m.name}</td>
                  <td>{m.relationship}</td>
                  <td>{m.age}</td>
                  <td>{m.condition ? `${m.condition} since ${m.conditionSince}` : "None"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <label>
            Note for the file (at least 5 characters)
            <input value={notes[p.proposalId] ?? ""}
              onChange={(e) => setNotes({ ...notes, [p.proposalId]: e.target.value })} />
          </label>
          <div className="staff-actions">
            <button className="btn" onClick={() => review(p.proposalId, "ACCEPT")}>Accept</button>
            <button onClick={() => review(p.proposalId, "DECLINE")}>Decline</button>
          </div>
        </article>
      ))}
    </section>
  );
}

// ---------- Claims officer and senior claims manager ----------

function ClaimsQueue({ role }: { role: string }) {
  const [claims, setClaims] = useState<StaffClaim[] | null>(null);
  const [openClaim, setOpenClaim] = useState<string | null>(null);
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  function load() {
    listStaffClaims().then(setClaims).catch((err: Error) => setError(err.message));
  }
  useEffect(load, []);

  async function decide(claimNo: string, decision: "APPROVE" | "REJECT") {
    setError("");
    try {
      // Empty amount = approve the full estimate.
      await decideClaim(claimNo, decision, note, decision === "APPROVE" && amount ? amount : null);
      setMessage(`${claimNo}: ${decision === "APPROVE" ? "approved" : "rejected"}.`);
      setOpenClaim(null);
      setAmount("");
      setNote("");
      load();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  if (claims === null) return <p className="muted">Loading the claims queue…</p>;
  return (
    <section>
      <p className="muted">
        Authority limit (Claims Approval Authority Matrix 2026.1): a claims officer decides claims
        up to INR 1,00,000; a senior claims manager decides claims above that.
        {role === "CLAIMS_OFFICER" && " Claims above your limit are shown but locked."}
      </p>
      {message && <p className="notice">{message}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <div className="table-scroll">
        <table className="staff-table">
          <thead>
            <tr>
              <th>Claim</th><th>Member / hospital</th><th>Claimed</th><th>Status</th>
              <th>Authority</th><th>Action</th>
            </tr>
          </thead>
          <tbody>
            {claims.map((c) => (
              <tr key={c.claimNo}>
                <td>
                  <strong>{c.claimNo}</strong>
                  <br />
                  <span className="muted">{c.plan} · {c.policyNo}</span>
                </td>
                <td>{c.member}<br /><span className="muted">{c.hospital} · {c.mode}</span></td>
                <td>{inr(c.estimate)}</td>
                <td>{c.status.replace(/_/g, " ").toLowerCase()}</td>
                <td>{c.decidedBy}</td>
                <td>
                  {c.decision ? (
                    <span>
                      {c.decision === "APPROVED" ? `Approved ${inr(c.approvedAmount ?? 0)}` : "Rejected"}
                      <br /><span className="muted">{c.decisionNote}</span>
                    </span>
                  ) : c.canDecide ? (
                    <button className="btn" onClick={() => setOpenClaim(c.claimNo)}>Decide</button>
                  ) : c.documentsDue > 0 ? (
                    <span className="muted">Documents still due</span>
                  ) : (
                    <span className="muted">Above your authority</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {openClaim && (
        <div className="card staff-item">
          <h2>Decide {openClaim}</h2>
          <label>
            Approved amount in INR <span className="muted">(leave empty for the full amount claimed)</span>
            <input value={amount} onChange={(e) => setAmount(e.target.value)} inputMode="decimal" />
          </label>
          <label>
            Reason (shown to the customer on the claim tracker)
            <input value={note} onChange={(e) => setNote(e.target.value)} />
          </label>
          <div className="staff-actions">
            <button className="btn" onClick={() => decide(openClaim, "APPROVE")}>Approve</button>
            <button onClick={() => decide(openClaim, "REJECT")}>Reject</button>
            <button onClick={() => setOpenClaim(null)}>Cancel</button>
          </div>
        </div>
      )}
    </section>
  );
}

// ---------- Admin (read only) ----------

function AdminPanel() {
  const [documents, setDocuments] = useState<KbDocument[]>([]);
  const [logs, setLogs] = useState<AiLogRow[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([listKbDocuments(), listAiLogs()])
      .then(([docs, rows]) => {
        setDocuments(docs);
        setLogs(rows);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  return (
    <section>
      {error && <p className="error" role="alert">{error}</p>}
      <h2>Knowledge documents</h2>
      <p className="muted">
        What the knowledge assistant may answer from. New versions are loaded with
        <code> python -m scripts.ingest</code>; STAFF documents are never shown to customers.
      </p>
      <div className="table-scroll">
        <table className="staff-table">
          <thead>
            <tr><th>Title</th><th>Version</th><th>In force</th><th>Audience</th><th>Read with</th><th>Indexed</th></tr>
          </thead>
          <tbody>
            {documents.map((d) => (
              <tr key={d.title + d.version}>
                <td>{d.title}<br /><span className="muted">{d.sourceFile}</span></td>
                <td>{d.version}</td>
                <td>{d.effectiveDate}{d.supersededOn ? ` to ${d.supersededOn}` : " onwards"}</td>
                <td>{d.audience}</td>
                <td>{d.extractedWith === "docling" ? "Docling (PDF)" : "Markdown"}</td>
                <td>{d.indexed ? `Yes (${d.chunks} chunks)` : "No"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>AI audit log (last 50)</h2>
      <p className="muted">Inputs are masked before they are stored: no PAN, mobile or email.</p>
      <div className="table-scroll">
        <table className="staff-table">
          <thead>
            <tr><th>When</th><th>Who</th><th>Module</th><th>Question</th><th>Result</th></tr>
          </thead>
          <tbody>
            {logs.length === 0 && (
              <tr><td colSpan={5} className="muted">No AI calls yet.</td></tr>
            )}
            {logs.map((l) => (
              <tr key={l.id}>
                <td>{new Date(l.at).toLocaleString("en-IN")}</td>
                <td>{l.user}</td>
                <td>{l.module}</td>
                <td className="staff-input">{l.input}</td>
                <td>{l.status}{l.confidence ? ` · ${l.confidence}` : ""} · {l.latencyMs} ms</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
