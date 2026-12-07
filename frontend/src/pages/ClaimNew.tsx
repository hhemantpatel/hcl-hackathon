// Owner: Harshita. Raise a claim (PS SS-G1): policy, member, hospital, admission date,
// cashless or reimbursement, estimate. Then go to the tracker of the new claim.
import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { listClaimPolicies, raiseClaim } from "../api";
import { isLoggedIn } from "../auth";
import type { ClaimInput, ClaimPolicy } from "../types";

export default function ClaimNew() {
  const navigate = useNavigate();
  const [policies, setPolicies] = useState<ClaimPolicy[]>([]);
  const [policyId, setPolicyId] = useState(0);
  const [memberId, setMemberId] = useState(0);
  const [hospital, setHospital] = useState("");
  const [admissionDate, setAdmissionDate] = useState("");
  const [mode, setMode] = useState<ClaimInput["mode"]>("CASHLESS");
  const [estimate, setEstimate] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // Load my policies in force today; pick the first one and its first member.
  useEffect(() => {
    if (!isLoggedIn()) return;
    listClaimPolicies()
      .then((list) => {
        setPolicies(list);
        if (list.length > 0) {
          setPolicyId(list[0].id);
          setMemberId(list[0].members[0]?.id ?? 0);
        }
      })
      .catch((err) => setError((err as Error).message));
  }, []);

  if (!isLoggedIn()) {
    return <Link to="/login?returnTo=/claims/new">Login to raise a claim</Link>;
  }

  const policy = policies.find((p) => p.id === policyId);

  function choosePolicy(id: number) {
    setPolicyId(id);
    const chosen = policies.find((p) => p.id === id);
    setMemberId(chosen?.members[0]?.id ?? 0); // the old member belongs to the old policy
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (busy) return; // a double click must not raise two claims
    setBusy(true);
    setError("");
    try {
      const claim = await raiseClaim({
        policyId,
        memberId,
        hospital,
        admissionDate,
        mode,
        estimate: Number(estimate),
      });
      navigate(`/claims/${claim.claimNo}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <form className="card auth-form wide" onSubmit={handleSubmit}>
      <h1>Raise a claim</h1>
      {policies.length === 0 && !error && (
        <p className="muted">No policy in force today.</p>
      )}
      <label>
        Policy
        <select
          value={policyId}
          onChange={(e) => choosePolicy(Number(e.target.value))}
          required
        >
          {policies.map((p) => (
            <option key={p.id} value={p.id}>
              {p.policyNo} · {p.plan} ({p.startDate} to {p.endDate})
            </option>
          ))}
        </select>
      </label>
      <label>
        Insured member
        <select
          value={memberId}
          onChange={(e) => setMemberId(Number(e.target.value))}
          required
        >
          {policy?.members.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Hospital
        <input
          value={hospital}
          onChange={(e) => setHospital(e.target.value)}
          required
          minLength={3}
        />
      </label>
      <label>
        Admission date
        <input
          type="date"
          value={admissionDate}
          onChange={(e) => setAdmissionDate(e.target.value)}
          required
        />
      </label>
      <label>
        Claim type
        <select
          value={mode}
          onChange={(e) => setMode(e.target.value as ClaimInput["mode"])}
        >
          <option value="CASHLESS">
            Cashless (the insurer pays the hospital)
          </option>
          <option value="REIMBURSEMENT">
            Reimbursement (you pay, then claim)
          </option>
        </select>
      </label>
      <label>
        Estimate (INR)
        <input
          type="number"
          min={1}
          step="0.01"
          value={estimate}
          onChange={(e) => setEstimate(e.target.value)}
          required
        />
      </label>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <button className="btn" disabled={busy || policies.length === 0}>
        {busy ? "Sending…" : "Raise claim"}
      </button>
    </form>
  );
}
