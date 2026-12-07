// Owner: Vaibhav. Plan list with exact premiums (PS 3.5 module B, SS-B1, SS-B2).
// URL: /plans?ages=35,33,6&cover=1000000. Public: no login needed.
// Prices come from GET /api/plans (the premium engine); this page only displays them.
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { getPlans } from "../api";
import type { PlanListResponse } from "../types";

// 21417 -> "INR 21,417" (Indian grouping: 1,00,000)
function rupees(amount: number): string {
  return "INR " + amount.toLocaleString("en-IN");
}

// 1000000 -> "10 lakh"
function lakh(amount: number): string {
  return `${amount / 100000} lakh`;
}

// "2A1C" -> "2 adults, 1 child"
function describeFamily(familyType: string): string {
  const match = /^(\d+)A(\d+)C$/.exec(familyType);
  if (!match) return familyType;
  const adults = Number(match[1]);
  const children = Number(match[2]);
  const parts = [`${adults} adult${adults === 1 ? "" : "s"}`];
  if (children > 0) parts.push(`${children} child${children === 1 ? "" : "ren"}`);
  return parts.join(", ");
}

export default function Plans() {
  const [params] = useSearchParams();
  const agesParam = params.get("ages") ?? "";
  const coverParam = params.get("cover") ?? "";

  // The last answer from the API, tagged with the request it answers.
  // "Loading" = the URL asks for something newer than what we have; it is derived, not stored.
  const requestKey = `${agesParam}|${coverParam}`;
  const [loaded, setLoaded] = useState<{
    key: string;
    data: PlanListResponse | null;
    error: string | null;
  }>({ key: "", data: null, error: null });

  useEffect(() => {
    if (!agesParam || !coverParam) return;
    const ages = agesParam.split(",").map(Number);
    let ignore = false; // a newer request replaced this one: drop its late answer
    getPlans(ages, Number(coverParam))
      .then((data) => {
        if (!ignore) setLoaded({ key: requestKey, data, error: null });
      })
      .catch((err: unknown) => {
        const message = err instanceof Error ? err.message : "Could not load the plans";
        if (!ignore) setLoaded({ key: requestKey, data: null, error: message });
      });
    return () => {
      ignore = true;
    };
  }, [agesParam, coverParam, requestKey]);

  const loading = loaded.key !== requestKey;
  const result = loaded.data; // the previous cards stay visible while new ones load
  const error = loading ? null : loaded.error;

  const changeLink = `/?ages=${agesParam}&cover=${coverParam}`;

  if (!agesParam || !coverParam) {
    return (
      <div>
        <h2>Plans</h2>
        <p>
          Tell us who needs cover to see exact prices. <Link to="/">Get a quick quote</Link>
        </p>
      </div>
    );
  }

  return (
    <div>
      <h2>Plans for your family</h2>

      {result && (
        <p className="muted">
          {describeFamily(result.familyType)} (ages {result.members.join(", ")}) · cover{" "}
          {lakh(result.cover)} · eldest member in age band {result.ageBand} ·{" "}
          <Link to={changeLink}>Change details</Link>
        </p>
      )}

      {loading && <p className="muted">Loading plans...</p>}

      {error && (
        <div className="card">
          <p className="error">{error}</p>
          <Link to={changeLink}>Change details</Link>
        </div>
      )}

      {result && (
        <>
          <div className="plan-cards">
            {result.plans.map((plan) => (
              <div key={plan.planId} className="card">
                <p className="muted">{plan.insurer}</p>
                <h3>{plan.planName}</h3>
                <p className="price">
                  {rupees(plan.annualPremium)} <span className="muted">a year</span>
                </p>
                <ul className="features">
                  <li>Room: {plan.roomRent}</li>
                  <li>Co-payment: {plan.copayPct === 0 ? "None" : `${plan.copayPct}%`}</li>
                  <li>Waiting period for existing illness: {plan.pedWaitMonths} months</li>
                  <li>Restoration: {plan.restoration}</li>
                  <li>Maternity: {plan.maternityCover}</li>
                  <li>
                    {plan.cashlessHospitals.toLocaleString("en-IN")} cashless hospitals ·{" "}
                    {plan.claimSettlementPct}% claims settled
                  </li>
                </ul>
                <Link
                  className="btn"
                  to={`/breakdown?planId=${plan.planId}&cover=${result.cover}&ages=${result.members.join(",")}`}
                >
                  View price breakdown
                </Link>
              </div>
            ))}
          </div>

          {result.notOffered.length > 0 && (
            <p className="muted">
              Not offered at a cover of {lakh(result.cover)}:{" "}
              {result.notOffered.map((p) => p.planName).join(", ")}
            </p>
          )}

          <p className="disclaimer">
            Yearly premiums for the members above, before the online discount and any add-ons
            (see the price breakdown).
            The final price is confirmed after the health declaration.
          </p>
        </>
      )}
    </div>
  );
}
