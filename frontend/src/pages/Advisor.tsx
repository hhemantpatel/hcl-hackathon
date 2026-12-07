// Owner: Hemant. AI-A plan advisor (PS 3.9, SS-H1..H8, scenarios 13-15).
// The customer describes the family in plain words; the backend returns ranked plans.
// Every premium shown here comes from the rating engine, never from the model.
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { askAdvisor } from "../api";
import type { AdvisorResponse } from "../types";

const EXAMPLE =
  "I'm 35 and live in Pune. My wife is 33 and our son is 6. We want INR 10 lakh health " +
  "cover for all three of us. Maternity isn't needed. A short waiting period matters most, " +
  "and we'd like to stay under INR 25,000 a year.";

// 21417 -> "21,417" (Indian grouping: 1,00,000)
function rupees(amount: number): string {
  return "INR " + amount.toLocaleString("en-IN");
}

export default function Advisor() {
  const [message, setMessage] = useState("");
  const [result, setResult] = useState<AdvisorResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      setResult(await askAdvisor(message.trim()));
    } catch (err) {
      setError((err as Error).message);
    }
    setLoading(false);
  }

  // Links for "Get quote" and "Compare these" (SS-H8). Query strings carry the family.
  const ages = result ? result.members.join(",") : "";
  const cover = result?.coverAmount ?? "";
  const compareIds = result ? result.recommendations.map((r) => r.planId).join(",") : "";

  return (
    <div>
      <h2>Plan advisor</h2>
      <p className="muted">
        Tell us who needs cover, their ages, your city, the cover amount, your budget and what
        matters most. No login needed.
      </p>

      <form onSubmit={handleSubmit} className="card">
        <textarea
          rows={4}
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder={EXAMPLE}
          minLength={3} // same limits as the backend
          maxLength={1000}
          required
        />
        <p>
          <button type="submit" className="btn" disabled={loading}>
            {loading ? "Finding plans..." : "Suggest plans"}
          </button>{" "}
          <button type="button" className="btn btn-light" onClick={() => setMessage(EXAMPLE)}>
            Use the example
          </button>
        </p>
      </form>

      {error && <p className="error">{error}</p>}

      {result && (
        <>
          {result.interpretedRequirement && (
            <p>
              <strong>We understood:</strong> {result.interpretedRequirement}
            </p>
          )}

          {result.clarifyingQuestion && <p className="notice">{result.clarifyingQuestion}</p>}

          {result.message && <p className="notice">{result.message}</p>}

          {result.fallback && (
            <p>
              <Link to="/compare">Open the plan comparison</Link>
            </p>
          )}

          <div className="plan-cards">
            {result.recommendations.map((r, index) => (
              <div key={r.planId} className="card">
                <p className="muted">
                  #{index + 1} · {r.insurer}
                </p>
                <h3>{r.planName}</h3>
                <p className="price">
                  {rupees(r.annualPremium)} <span className="muted">a year</span>
                </p>
                {r.flags.map((flag) => (
                  <span key={flag} className="badge badge-low">
                    {flag}
                  </span>
                ))}
                <p>{r.reason}</p>
                <Link
                  className="btn"
                  to={`/breakdown?planId=${r.planId}&cover=${cover}&ages=${ages}`}
                >
                  Get quote
                </Link>
              </div>
            ))}
          </div>

          {result.recommendations.length > 1 && (
            <p>
              <Link to={`/compare?plans=${compareIds}`}>
                Compare these {result.recommendations.length} plans
              </Link>
            </p>
          )}

          {result.excludedPlans.length > 0 && (
            <div className="card">
              <strong>Plans not shown</strong>
              <ul>
                {result.excludedPlans.map((p) => (
                  <li key={p.planName}>
                    {p.planName}: {p.why}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* PS 3.9: the disclaimer is ALWAYS shown */}
          <p className="disclaimer">{result.disclaimer}</p>
        </>
      )}
    </div>
  );
}
