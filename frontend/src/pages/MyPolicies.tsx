// Owner: Abhishek. My policies: details, digital health cards, print, Renew now (pays the next year),
// free-look cancel (PS SS-F1..F3, scenarios 10-11). Login required.
import { useEffect, useRef, useState, type FormEvent } from "react";
import { cancelPolicy, listPolicies, renewPolicy } from "../api";
import type { Policy } from "../types";
import "./policies.css";

function rupees(amount: number | string): string {
  return "₹" + Number(amount).toLocaleString("en-IN");
}

// Print only this one policy: policies.css hides everything without the "print-policy" class.
function printPolicy(article: HTMLElement | null) {
  article?.classList.add("print-policy");
  window.print();
  article?.classList.remove("print-policy");
}

export default function MyPolicies() {
  const [page, setPage] = useState(1);
  const [reloadCount, setReloadCount] = useState(0); // +1 = fetch the list again
  const [items, setItems] = useState<Policy[]>([]);
  const [hasNext, setHasNext] = useState(false);
  const [message, setMessage] = useState("");
  // true while the list loads. It starts true (first load) and is switched on again by the click
  // that starts a new load (Previous/Next, cancel, renew), not inside the effect (lint rule).
  const [busy, setBusy] = useState(true);
  // Renew now: which policy's small payment form is open (null = none) and its inputs.
  const [renewingId, setRenewingId] = useState<number | null>(null);
  const [method, setMethod] = useState("UPI");
  const [token, setToken] = useState("neha.kulkarni@okbank");
  // useRef changes immediately (useState waits for the next render), so it stops fast double clicks.
  const sending = useRef(false);

  // Load the list whenever the page number changes or after a cancel or renewal.
  useEffect(() => {
    let active = true; // false once the user has left, so we do not update a closed page
    listPolicies(page)
      .then((result) => {
        if (!active) return;
        setItems(result.items);
        setHasNext(result.hasNext);
      })
      .catch((err) => {
        if (!active) return;
        setMessage((err as Error).message);
        setItems([]);
      })
      .finally(() => {
        if (active) setBusy(false);
      });
    return () => {
      active = false;
    };
  }, [page, reloadCount]);

  async function handleCancel(policy: Policy) {
    if (!window.confirm("Cancel this policy and calculate the free-look refund?")) return;
    setBusy(true);
    try {
      const result = await cancelPolicy(policy.id);
      setMessage("Cancelled. Sandbox refund " + rupees(result.refund));
      setReloadCount((n) => n + 1);
    } catch (err) {
      setMessage((err as Error).message);
      setBusy(false);
    }
  }

  async function handleRenew(event: FormEvent, policy: Policy) {
    event.preventDefault();
    if (sending.current) return;
    sending.current = true;
    setBusy(true);
    setMessage("");
    // Same rule as the Pay page: reuse the key of an unfinished try, so a retry never pays twice.
    const storageKey = `renewal:${policy.id}:${method}`;
    const key = sessionStorage.getItem(storageKey) ?? crypto.randomUUID();
    sessionStorage.setItem(storageKey, key);
    try {
      const result = await renewPolicy(policy.id, { method, sandboxToken: token, idempotencyKey: key });
      sessionStorage.removeItem(storageKey); // the server gave a final answer for this key
      if (result.status === "SUCCESS") {
        setMessage(`Renewed ${result.policyNo}: policy year ${result.policyYear} paid, ${rupees(result.amount)}.`);
        setRenewingId(null);
        setReloadCount((n) => n + 1); // show the new end date
      } else {
        setMessage("Payment failed. Nothing was charged. You can try again.");
        setBusy(false);
      }
    } catch (err) {
      setMessage((err as Error).message); // keep the key: the retry may be the same request
      setBusy(false);
    }
    sending.current = false;
  }

  return (
    <>
      <h1>My policies</h1>
      <p role="status">{message || (busy ? "Loading…" : "")}</p>
      {!busy && items.length === 0 && <p>No policies on this page.</p>}

      {items.map((p) => {
        // Label -> value, shown as a grid of facts.
        const facts = [
          ["Cover", rupees(p.sumInsured)],
          ["Premium paid", rupees(p.premiumPaid)],
          ["Coverage period", `${p.startDate} to ${p.endDate}`],
          ["Free-look end", p.freeLookEnd],
          ["Insured members", p.members.join(", ")],
          ["Nominee", p.nominee ?? "See original policy"],
          ["Wording version", p.wordingVersion],
          ["Renewal", p.renewalDays >= 0 ? `Due in ${p.renewalDays} days` : "Past expiry"],
          ["Grace period ends", p.graceEnd],
        ];
        return (
          <article className="card issued-policy" key={p.id}>
            <h2>{p.plan}</h2>
            <p>
              {p.policyNo} · {p.status} · {p.insurer}
            </p>
            <dl>
              {facts.map(([label, value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>

            <section>
              <h3>Digital health cards</h3>
              {p.members.map((member) => (
                <p key={member}>
                  {member} · {p.insurer} · {p.policyNo}
                </p>
              ))}
            </section>

            <div className="policy-actions">
              <button onClick={(e) => printPolicy(e.currentTarget.closest("article"))}>Print policy and cards</button>{" "}
              {/* The server decides canRenew (60 days before expiry to the end of the grace period). */}
              {p.canRenew && renewingId !== p.id && (
                <button disabled={busy} onClick={() => setRenewingId(p.id)}>
                  Renew now · {rupees(p.renewalAmount ?? 0)}
                </button>
              )}{" "}
              {p.canCancel && (
                <button disabled={busy} onClick={() => handleCancel(p)}>
                  Cancel in free-look
                </button>
              )}
            </div>
            {/* Not renewable yet and not expired: the renewal window has not opened. */}
            {!p.canRenew && p.status !== "CANCELLED" && p.renewalDays > 0 && (
              <p className="muted">Renewal opens on {p.renewalOpens}.</p>
            )}

            {renewingId === p.id && (
              <form className="policy-actions" onSubmit={(e) => handleRenew(e, p)}>
                <p>
                  Renew {p.policyNo} for one more year · {rupees(p.renewalAmount ?? 0)}
                </p>
                <label>
                  Payment method{" "}
                  <select value={method} onChange={(e) => setMethod(e.target.value)}>
                    <option>UPI</option>
                    <option>CARD</option>
                    <option>NETBANKING</option>
                  </select>
                </label>{" "}
                <label>
                  Sandbox token <input required value={token} onChange={(e) => setToken(e.target.value)} />
                </label>
                <p className="muted">A token ending in @okbank succeeds, @fail is rejected.</p>
                <button className="btn" disabled={busy}>
                  {busy ? "Processing…" : "Pay and renew"}
                </button>{" "}
                <button type="button" onClick={() => setRenewingId(null)}>
                  Close
                </button>
              </form>
            )}
          </article>
        );
      })}

      <div className="policy-actions">
        <button disabled={page === 1 || busy} onClick={() => { setBusy(true); setPage(page - 1); }}>
          Previous
        </button>{" "}
        Page {page}{" "}
        <button disabled={!hasNext || busy} onClick={() => { setBusy(true); setPage(page + 1); }}>
          Next
        </button>
      </div>
    </>
  );
}
