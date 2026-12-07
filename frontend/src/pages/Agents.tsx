// Owner: Hemant. AI-C agents desk (PS 3.9 stretch, scenarios 21 and 22). Staff only.
//   1. Kill switch (G8): pause all agents or one.
//   2. Run an agent on a claim. The agents only PREPARE: they never approve or reject (G4).
//   3. Approval queue (G2): a person with the right role accepts or dismisses each proposal.
//   4. Activity timeline (G6): every step, with the guardrail that stopped it, if any.
// The buttons are only UX. The server checks the role and the authority limit again on every call.
import { useEffect, useState } from "react";
import {
  decideAgentProposal,
  getAgentSwitches,
  listAgentProposals,
  listAgentRuns,
  runAgent,
  setAgentSwitch,
} from "../api";
import type { AgentProposal, AgentRun, AgentSwitch } from "../types";

const AGENT_NAMES: Record<string, string> = {
  ALL: "All agents",
  INTAKE: "Intake agent",
  ELIGIBILITY: "Eligibility agent",
  RENEWAL: "Renewal agent",
};

const ROLE_NAMES: Record<string, string> = {
  CLAIMS_OFFICER: "Claims officer",
  CLAIMS_MANAGER: "Senior claims manager",
};

// The goals the orchestrator understands (backend/agents.py GOALS).
const GOALS: { goal: string; label: string; needsClaim: boolean }[] = [
  { goal: "CHECK_DOCUMENTS", label: "Intake: check documents", needsClaim: true },
  { goal: "REVIEW_CLAIM", label: "Eligibility: review claim", needsClaim: true },
  { goal: "RENEWAL_SWEEP", label: "Renewal: remind policies ending in 30 days", needsClaim: false },
  { goal: "TRY_APPROVE", label: "Guardrail test: agent tries to approve", needsClaim: true },
];

function inr(amount: string | number): string {
  return "INR " + Number(amount).toLocaleString("en-IN");
}

export default function Agents() {
  const [switches, setSwitches] = useState<AgentSwitch[]>([]);
  const [proposals, setProposals] = useState<AgentProposal[]>([]);
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [claimNo, setClaimNo] = useState("CL-26-0388");
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  function load() {
    Promise.all([getAgentSwitches(), listAgentProposals(), listAgentRuns()])
      .then(([status, queue, timeline]) => {
        setSwitches(status.switches);
        setProposals(queue);
        setRuns(timeline);
      })
      .catch((err: Error) => setError(err.message));
  }
  useEffect(load, []);

  // One small helper so every button shows errors the same way.
  async function attempt(action: () => Promise<string>) {
    setError("");
    setMessage("");
    try {
      setMessage(await action());
      load();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  const run = (goal: string, needsClaim: boolean) =>
    attempt(async () => {
      const result = await runAgent(goal, needsClaim ? claimNo.trim() : null);
      return `Run #${result.runId} ${result.status}: ${result.summary}`;
    });

  const toggle = (agent: string, enabled: boolean) =>
    attempt(async () => {
      await setAgentSwitch(agent, enabled);
      return `${AGENT_NAMES[agent]} ${enabled ? "resumed" : "paused"}.`;
    });

  const decide = (id: number, action: "ACCEPT" | "DISMISS") =>
    attempt(async () => {
      const result = await decideAgentProposal(id, action, notes[id] ?? "");
      return `Proposal #${result.proposalId} ${result.status.toLowerCase()}.`;
    });

  const open = proposals.filter((p) => p.status === "PENDING");
  const closed = proposals.filter((p) => p.status !== "PENDING");

  return (
    <div className="staff-desk">
      <span className="eyebrow">Staff desk</span>
      <h1>AI agents</h1>
      <p className="muted">
        Agents prepare the checks and propose. Only a person with the right authority decides a claim,
        and an agent never changes a premium or a policy.
      </p>
      {message && <p className="notice">{message}</p>}
      {error && <p className="error" role="alert">{error}</p>}

      <h2>Kill switch</h2>
      <div className="staff-actions">
        {switches.map((s) => (
          <button key={s.agent} className={s.enabled ? "" : "btn"} onClick={() => toggle(s.agent, !s.enabled)}>
            {AGENT_NAMES[s.agent]}: {s.enabled ? "running, click to pause" : "PAUSED, click to resume"}
          </button>
        ))}
      </div>

      <h2>Run an agent</h2>
      <div className="card staff-item">
        <label>
          Claim number <span className="muted">(for the claim goals)</span>
          <input value={claimNo} onChange={(e) => setClaimNo(e.target.value)} />
        </label>
        <div className="staff-actions">
          {GOALS.map((g) => (
            <button key={g.goal} className="btn" onClick={() => run(g.goal, g.needsClaim)}>{g.label}</button>
          ))}
        </div>
      </div>

      <h2>Approval queue</h2>
      {open.length === 0 && <p className="card">No proposal is waiting for a decision.</p>}
      {open.map((p) => (
        <article key={p.id} className="card staff-item">
          <h2>
            {p.claimNo} · agent proposes to {p.decision === "APPROVE" ? `pay ${inr(p.amount ?? 0)}` : "reject"}
          </h2>
          <p>
            {p.member} · {p.hospital} · claimed {inr(p.estimate)} · confidence {p.confidence.toFixed(2)} ·
            waits for: <strong>{ROLE_NAMES[p.requiredRole]}</strong>
          </p>
          <ul className="staff-reason">
            {p.reasons.map((reason) => <li key={reason}>{reason}</li>)}
          </ul>
          {p.sources && <p className="muted">Sources: {p.sources}</p>}
          <label>
            Your reason (at least 5 characters)
            <input value={notes[p.id] ?? ""} onChange={(e) => setNotes({ ...notes, [p.id]: e.target.value })} />
          </label>
          <div className="staff-actions">
            <button className="btn" disabled={!p.canAccept} onClick={() => decide(p.id, "ACCEPT")}>
              Accept: decide the claim as proposed
            </button>
            <button disabled={!p.canDismiss} onClick={() => decide(p.id, "DISMISS")}>Dismiss</button>
            {!p.canAccept && <span className="muted">Only a {ROLE_NAMES[p.requiredRole].toLowerCase()} can decide this one.</span>}
          </div>
        </article>
      ))}
      {closed.length > 0 && (
        <p className="muted">
          Earlier: {closed.map((p) => `#${p.id} ${p.claimNo} ${p.status.toLowerCase()}${p.decidedBy ? " by " + p.decidedBy : ""}`).join(" · ")}
        </p>
      )}

      <h2>Activity timeline</h2>
      <p className="muted">Every step is stored and cannot be edited. A blocked step shows its guardrail.</p>
      {runs.length === 0 && <p className="card">No agent has run yet.</p>}
      {runs.map((r) => (
        <article key={r.runId} className="card staff-item">
          <h3>
            Run #{r.runId} · {r.goal.replace(/_/g, " ").toLowerCase()} {r.claimNo ?? ""} ·{" "}
            <span className={r.status === "DONE" ? "badge badge-ok" : "badge badge-low"}>{r.status}</span>
          </h3>
          <p>{r.summary}</p>
          <div className="table-scroll">
            <table className="staff-table">
              <thead>
                <tr><th>#</th><th>Who</th><th>Tool</th><th>Result</th><th>Why</th></tr>
              </thead>
              <tbody>
                {r.steps.map((s) => (
                  <tr key={s.stepNo}>
                    <td>{s.stepNo}</td>
                    <td>{s.agent.toLowerCase()}{s.approver ? <><br /><span className="muted">{s.approver}</span></> : null}</td>
                    <td>{s.tool}</td>
                    <td>
                      {s.status === "BLOCKED"
                        ? <span className="badge badge-low">BLOCKED {s.guardrail}</span>
                        : <span className="badge badge-ok">OK{s.guardrail ? ` ${s.guardrail}` : ""}</span>}
                      {s.confidence !== null && <><br /><span className="muted">confidence {s.confidence.toFixed(2)}</span></>}
                    </td>
                    <td>
                      {s.reason}
                      <details>
                        <summary className="muted">input, output, sources</summary>
                        <p className="staff-input">in: {s.input}</p>
                        <p className="staff-input">out: {s.output}</p>
                        {s.sources && <p className="staff-input">sources: {s.sources}</p>}
                      </details>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </article>
      ))}
    </div>
  );
}
