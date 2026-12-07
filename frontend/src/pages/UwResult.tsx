import {Link} from "react-router-dom";
import type {Decision} from "../types";

export default function UwResult({decision}: {decision: Decision}) {
  return <section className="card" aria-live="polite">
    <h2>{decision.status}</h2><p>{decision.reason}</p>
    {decision.status === "ACCEPTED" && <Link className="btn" to={`/pay?proposalId=${decision.proposalId}`} state={{total:decision.total}}>Continue to payment</Link>}
  </section>;
}
