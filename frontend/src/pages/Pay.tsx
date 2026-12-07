// Owner: Abhishek. Sandbox payment (PS SS-E1..E4, scenario 10).
// Double-click safe in two ways:
//  1. `sending` (a ref) ignores a second click while the first request is running.
//  2. The idempotency key is kept in sessionStorage, so a retry after a network error sends
//     the SAME key and the server returns the first result instead of charging again.
import { useRef, useState, type FormEvent } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { payProposal } from "../api";
import type { Receipt } from "../types";

export default function Pay() {
  const [params] = useSearchParams();
  const location = useLocation();
  const proposalId = Number(params.get("proposalId"));
  const [method, setMethod] = useState("UPI");
  const [token, setToken] = useState("neha.kulkarni@okbank");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  // useRef changes immediately (useState waits for the next render), so it stops fast double clicks.
  const sending = useRef(false);

  if (!proposalId) {
    return (
      <p>
        Select an accepted proposal to pay. <Link to="/proposal">Open proposal</Link>
      </p>
    );
  }

  const storageKey = `payment:${proposalId}:${method}`;
  // The total is passed from the proposal page (UwResult) through router state.
  const total = (location.state as { total?: string } | null)?.total;

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (sending.current) return;
    sending.current = true;
    setBusy(true);
    setError("");

    // Reuse the key of an unfinished attempt, or make a new random one.
    const key = sessionStorage.getItem(storageKey) ?? crypto.randomUUID();
    sessionStorage.setItem(storageKey, key);
    try {
      const result = await payProposal({ proposalId, method, sandboxToken: token, idempotencyKey: key });
      setReceipt(result);
      // A FAILED payment is final for this key: the next try must use a new key.
      if (result.status === "FAILED") sessionStorage.removeItem(storageKey);
    } catch (err) {
      setError((err as Error).message); // keep the key: the retry may be the same request
    }
    sending.current = false;
    setBusy(false);
  }

  return (
    <>
      <h1>Sandbox payment</h1>
      <form className="card" onSubmit={handleSubmit}>
        <p>
          Proposal #{proposalId}
          {total && ` · ₹${Number(total).toLocaleString("en-IN")}`}
        </p>
        <label>
          Payment method
          <select value={method} onChange={(e) => setMethod(e.target.value)}>
            <option>UPI</option>
            <option>CARD</option>
            <option>NETBANKING</option>
          </select>
        </label>
        <label>
          Sandbox token
          <input required value={token} onChange={(e) => setToken(e.target.value)} />
        </label>
        <p className="muted">Use a synthetic token ending in @okbank for success or @fail for rejection.</p>
        <button className="btn" disabled={busy || receipt?.status === "SUCCESS"}>
          {busy ? "Processing…" : "Pay"}
        </button>
      </form>

      {error && <p className="error" role="alert">{error}</p>}
      {/* The server refuses payment until KYC is verified: send the customer to the portal and back. */}
      {error?.includes("KYC") && (
        <p>
          <Link className="btn" to={`/kyc?returnTo=${encodeURIComponent(`/pay?proposalId=${proposalId}`)}`}>
            Complete KYC
          </Link>
        </p>
      )}

      {receipt && (
        <section aria-live="polite" className="card">
          {receipt.status === "SUCCESS" ? (
            <>
              <h2>Policy issued</h2>
              <p>
                {receipt.policyNo} · ₹{Number(receipt.amount).toLocaleString("en-IN")}
              </p>
              <Link to="/policies">View my policies</Link>
            </>
          ) : (
            <p>Payment failed. Change the sandbox token and retry.</p>
          )}
        </section>
      )}
    </>
  );
}
