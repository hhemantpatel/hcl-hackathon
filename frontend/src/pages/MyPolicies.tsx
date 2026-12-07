// Owner: Abhishek. My policies: details, digital health cards, print, renewal link,
// free-look cancel (PS SS-F1..F3, scenarios 10-11). Login required.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { cancelPolicy, listPolicies } from "../api";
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
  const [busy, setBusy] = useState(false);

  // Load the list whenever the page number changes or after a cancel.
  useEffect(() => {
    let active = true; // false once the user has left, so we do not update a closed page
    setBusy(true);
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
        // Renewal link from the expiry until the end of the 30-day grace period (and earlier).
        const canRenew = p.status !== "CANCELLED" && p.renewalDays >= -29;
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
              {canRenew && <Link to={`/plans?renewPolicyId=${p.id}&planId=${p.planId}`}>Get renewal quote</Link>}{" "}
              {p.canCancel && (
                <button disabled={busy} onClick={() => handleCancel(p)}>
                  Cancel in free-look
                </button>
              )}
            </div>
          </article>
        );
      })}

      <div className="policy-actions">
        <button disabled={page === 1 || busy} onClick={() => setPage(page - 1)}>
          Previous
        </button>{" "}
        Page {page}{" "}
        <button disabled={!hasNext || busy} onClick={() => setPage(page + 1)}>
          Next
        </button>
      </div>
    </>
  );
}
