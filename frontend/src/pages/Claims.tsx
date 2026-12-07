// Owner: Harshita. My claims: one line per claim with a link to its tracker.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { listClaims } from "../api";
import { isLoggedIn } from "../auth";
import type { ClaimSummary } from "../types";

export default function Claims() {
  const [claims, setClaims] = useState<ClaimSummary[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!isLoggedIn()) return;
    listClaims()
      .then(setClaims)
      .catch((err) => setError((err as Error).message));
  }, []);

  if (!isLoggedIn()) return <Link to="/login?returnTo=/claims">Login to see your claims</Link>;

  return (
    <>
      <h1>My claims</h1>
      <p><Link className="btn" to="/claims/new">Raise a claim</Link></p>
      {error && <p className="error" role="alert">{error}</p>}
      {claims === null && !error && <p>Loading…</p>}
      {claims?.length === 0 && <p>No claims yet.</p>}
      {claims?.map((c) => (
        <article className="card" key={c.claimNo}>
          <h2><Link to={`/claims/${c.claimNo}`}>{c.claimNo}</Link></h2>
          <p>
            {c.member} · {c.hospital} · admitted {c.admissionDate} · {c.mode} · {c.status.replace("_", " ")}
          </p>
        </article>
      ))}
    </>
  );
}
