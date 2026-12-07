// Owner: Vaibhav. Side-by-side comparison of up to 3 plans (PS 3.5 module B, SS-B3).
// URL: /compare?plans=OR-CP,BG-FS,HL-PH[&ages=35,33,6&cover=1000000]
// Opened from the plan cards (with the family, so premiums are shown) or from the AI-A
// advisor (plans only). Public: no login needed. Data from GET /api/plans/compare.
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { comparePlans } from "../api";
import type { ComparePlan, CompareResponse } from "../types";

function rupees(amount: number): string {
  return "INR " + amount.toLocaleString("en-IN");
}

function lakh(amount: number): string {
  return `${amount / 100000} lakh`;
}

// One row of the table: a label and how to show that feature for one plan.
const ROWS: { label: string; show: (p: ComparePlan) => string }[] = [
  { label: "Insurer", show: (p) => p.insurer },
  { label: "Room rent", show: (p) => p.roomRent },
  { label: "Co-payment", show: (p) => (p.copayPct === 0 ? "None" : `${p.copayPct}%`) },
  { label: "Waiting period (existing illness)", show: (p) => `${p.pedWaitMonths} months` },
  { label: "Restoration of cover", show: (p) => p.restoration },
  { label: "Maternity", show: (p) => p.maternityCover },
  { label: "Cashless hospitals", show: (p) => p.cashlessHospitals.toLocaleString("en-IN") },
  { label: "Claims settled", show: (p) => `${p.claimSettlementPct}%` },
];

export default function Compare() {
  const [params] = useSearchParams();
  const plansParam = params.get("plans") ?? "";
  const ages = params.get("ages") ?? "";
  const cover = params.get("cover") ?? "";
  const ids = plansParam.split(",").filter((id) => id !== "");

  const requestKey = `${plansParam}|${ages}|${cover}`;
  const [loaded, setLoaded] = useState<{
    key: string;
    data: CompareResponse | null;
    error: string | null;
  }>({ key: "", data: null, error: null });

  useEffect(() => {
    if (!plansParam) return;
    let ignore = false;
    comparePlans(
      plansParam.split(",").filter((id) => id !== ""),
      ages ? ages.split(",").map(Number) : null,
      cover ? Number(cover) : null,
    )
      .then((data) => {
        if (!ignore) setLoaded({ key: requestKey, data, error: null });
      })
      .catch((err: unknown) => {
        const message = err instanceof Error ? err.message : "Could not load the comparison";
        if (!ignore) setLoaded({ key: requestKey, data: null, error: message });
      });
    return () => {
      ignore = true;
    };
  }, [plansParam, ages, cover, requestKey]);

  const loading = loaded.key !== requestKey;
  const result = loading ? null : loaded.data;
  const error = loading ? null : loaded.error;
  const hasFamily = ages !== "" && cover !== "";
  // Back to the plan list with the same family and the same plans still ticked (SS-B5).
  const backLink = hasFamily ? `/plans?ages=${ages}&cover=${cover}&compare=${plansParam}` : "/";

  if (ids.length === 0) {
    return (
      <div>
        <h2>Compare plans</h2>
        <p>
          Tick 2 or 3 plans on the plan list to compare them side by side.{" "}
          <Link to="/">Get a quick quote</Link>
        </p>
      </div>
    );
  }

  return (
    <div>
      <p>
        <Link to={backLink}>{hasFamily ? "← Back to all plans" : "← Get a quick quote"}</Link>
      </p>
      <h2>Compare plans</h2>
      {result?.cover && result.members && (
        <p className="muted">
          Yearly premiums for ages {result.members.join(", ")} · cover {lakh(result.cover)}
        </p>
      )}

      {loading && <p className="muted">Loading...</p>}
      {error && <p className="error">{error}</p>}

      {result && (
        <div className="card table-scroll">
          <table className="compare">
            <thead>
              <tr>
                <th scope="col">Feature</th>
                {result.plans.map((p) => (
                  <th key={p.planId} scope="col">
                    {p.planName}
                    {p.popular && <span className="badge badge-popular">Popular</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {result.members && (
                <tr className="compare-price">
                  <th scope="row">Yearly premium</th>
                  {result.plans.map((p) => (
                    <td key={p.planId}>
                      {p.annualPremium === null ? "Not offered at this cover" : rupees(p.annualPremium)}
                    </td>
                  ))}
                </tr>
              )}
              {ROWS.map((row) => (
                <tr key={row.label}>
                  <th scope="row">{row.label}</th>
                  {result.plans.map((p) => (
                    <td key={p.planId}>{row.show(p)}</td>
                  ))}
                </tr>
              ))}
              {hasFamily && (
                <tr>
                  <th scope="row"></th>
                  {result.plans.map((p) => (
                    <td key={p.planId}>
                      {p.annualPremium !== null && (
                        <Link
                          className="btn"
                          to={`/breakdown?planId=${p.planId}&cover=${cover}&ages=${ages}`}
                        >
                          View breakdown
                        </Link>
                      )}
                    </td>
                  ))}
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
