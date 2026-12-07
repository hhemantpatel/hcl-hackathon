// Owner: Abhishek. Shows the underwriting decision under the proposal form.
// Only an ACCEPTED proposal gets the "Continue to payment" button (the server checks it too).
import { Link } from "react-router-dom";
import type { Decision } from "../types";

export default function UwResult({ decision }: { decision: Decision }) {
  return (
    <section className="card" aria-live="polite">
      <h2>{decision.status}</h2>
      <p>{decision.reason}</p>
      {decision.status === "ACCEPTED" && (
        // state = data handed to the next page without putting it in the URL
        <Link className="btn" to={`/pay?proposalId=${decision.proposalId}`} state={{ total: decision.total }}>
          Continue to payment
        </Link>
      )}
    </section>
  );
}
