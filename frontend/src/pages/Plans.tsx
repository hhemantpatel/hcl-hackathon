// Owner: Vaibhav. Plan list with exact premiums, search, filters, sort and compare picks
// (PS 3.5 module B, SS-B1..B5). Public: no login needed.
//
// URL: /plans?ages=35,33,6&cover=1000000[&q=shield&noCopay=1&maternity=1&max=25000&sort=wait
//      &compare=OR-CP,BG-FS]
// Everything the customer chose lives in the URL, so refresh, the back button and the login
// detour keep it (SS-B5). Prices, filters and sorting all come from GET /api/plans (one SQL
// query on the server); this page only displays them.
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { getPlans } from "../api";
import type { PlanListResponse, PlanSort } from "../types";

const DEBOUNCE_MS = 300; // wait this long after the last key press before searching
const MAX_COMPARE = 3; // SS-B3

const SORT_OPTIONS: { value: PlanSort; label: string }[] = [
  { value: "premium", label: "Premium: low to high" },
  { value: "premium_desc", label: "Premium: high to low" },
  { value: "wait", label: "Shortest waiting period" },
  { value: "hospitals", label: "Most cashless hospitals" },
  { value: "claims", label: "Highest claims settled" },
];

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

function isSort(value: string | null): value is PlanSort {
  return SORT_OPTIONS.some((o) => o.value === value);
}

const SAMPLE_AGES = "30";
const SAMPLE_COVER = "2000000";

export default function Plans() {
  const [params, setParams] = useSearchParams();
  // Opened from the menu without a family? Show sample prices (one adult, 30, cover 20 lakh)
  // instead of an empty page; "Change details" opens the quick quote for the real family.
  const usingSample = !params.get("ages") || !params.get("cover");
  const agesParam = usingSample ? SAMPLE_AGES : (params.get("ages") ?? "");
  const coverParam = usingSample ? SAMPLE_COVER : (params.get("cover") ?? "");
  const qParam = params.get("q") ?? "";
  const maxParam = params.get("max") ?? "";
  const noCopay = params.get("noCopay") === "1";
  const maternity = params.get("maternity") === "1";
  const sortParam = params.get("sort");
  const sort: PlanSort = isSort(sortParam) ? sortParam : "premium";
  const compareIds = (params.get("compare") ?? "").split(",").filter((id) => id !== "");

  // Change some URL params, keep the others. replace = no new history entry per key press.
  function updateParams(changes: Record<string, string | null>) {
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        for (const [key, value] of Object.entries(changes)) {
          if (value === null || value === "") next.delete(key);
          else next.set(key, value);
        }
        return next;
      },
      { replace: true },
    );
  }

  // ----- search box and max premium: typed text is local, copied to the URL after 300 ms -----
  const [searchText, setSearchText] = useState(qParam);
  const [maxText, setMaxText] = useState(maxParam);

  useEffect(() => {
    const q = searchText.trim();
    const max = /^\d+$/.test(maxText.trim()) ? maxText.trim() : "";
    if (q === qParam && max === maxParam) return; // nothing new to search for
    const timer = setTimeout(() => updateParams({ q, max }), DEBOUNCE_MS);
    return () => clearTimeout(timer); // another key press within 300 ms: start waiting again
    // updateParams only wraps setParams, which React Router keeps stable
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchText, maxText, qParam, maxParam]);

  // ----- load the plans whenever the URL asks for something new -----
  // The last answer, tagged with the request it answers. "Loading" is derived, not stored.
  const requestKey = [agesParam, coverParam, qParam, maxParam, noCopay, maternity, sort].join("|");
  const [loaded, setLoaded] = useState<{
    key: string;
    data: PlanListResponse | null;
    error: string | null;
  }>({ key: "", data: null, error: null });

  useEffect(() => {
    if (!agesParam || !coverParam) return;
    let ignore = false; // a newer request replaced this one: drop its late answer
    getPlans(agesParam.split(",").map(Number), Number(coverParam), {
      q: qParam || undefined,
      noCopay,
      maternity,
      maxPremium: maxParam ? Number(maxParam) : undefined,
      sort,
    })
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
  }, [agesParam, coverParam, qParam, maxParam, noCopay, maternity, sort, requestKey]);

  const loading = loaded.key !== requestKey;
  const result = loaded.data; // the previous cards stay visible while new ones load
  const error = loading ? null : loaded.error;

  function toggleCompare(planId: string) {
    const next = compareIds.includes(planId)
      ? compareIds.filter((id) => id !== planId)
      : [...compareIds, planId].slice(0, MAX_COMPARE);
    updateParams({ compare: next.join(",") });
  }

  function clearFilters() {
    setSearchText("");
    setMaxText("");
    updateParams({ q: null, max: null, noCopay: null, maternity: null, sort: null });
  }

  const filtersActive = qParam !== "" || maxParam !== "" || noCopay || maternity;
  const family = `ages=${agesParam}&cover=${coverParam}`;
  const changeLink = `/?${family}`;

  return (
    <div>
      <h2>{usingSample ? "All plans" : "Plans for your family"}</h2>
      {usingSample && (
        <p className="notice">
          Sample prices for one adult aged 30 with 20 lakh cover.{" "}
          <Link to="/">Enter your family</Link> to see your exact premiums.
        </p>
      )}

      {result && (
        <p className="muted">
          {describeFamily(result.familyType)} (ages {result.members.join(", ")}) · cover{" "}
          {lakh(result.cover)} · eldest member in age band {result.ageBand} ·{" "}
          <Link to={changeLink}>Change details</Link>
        </p>
      )}

      {/* ----- search, filter chips and sort ----- */}
      <div className="card filters">
        <label className="filter-search">
          Search
          <input
            type="search"
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            placeholder="Plan or insurer, e.g. Shield"
            maxLength={50}
          />
        </label>
        <label className="filter-max">
          Max premium a year (INR)
          <input
            type="number"
            min={1}
            value={maxText}
            onChange={(e) => setMaxText(e.target.value)}
            placeholder="25000"
          />
        </label>
        <label className="filter-sort">
          Sort by
          <select value={sort} onChange={(e) => updateParams({ sort: e.target.value })}>
            {SORT_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <div className="chips">
          <button
            type="button"
            className={noCopay ? "chip chip-on" : "chip"}
            aria-pressed={noCopay}
            onClick={() => updateParams({ noCopay: noCopay ? null : "1" })}
          >
            {noCopay ? "✓ " : ""}No co-payment
          </button>
          <button
            type="button"
            className={maternity ? "chip chip-on" : "chip"}
            aria-pressed={maternity}
            onClick={() => updateParams({ maternity: maternity ? null : "1" })}
          >
            {maternity ? "✓ " : ""}Maternity cover
          </button>
          {filtersActive && (
            <button type="button" className="chip-clear" onClick={clearFilters}>
              Clear filters
            </button>
          )}
        </div>
      </div>

      {/* ----- compare bar: appears once a plan is ticked ----- */}
      {compareIds.length > 0 && (
        <div className="compare-bar">
          <span>
            {compareIds.length} of {MAX_COMPARE} plans picked to compare
          </span>
          {compareIds.length >= 2 ? (
            <Link className="btn" to={`/compare?plans=${compareIds.join(",")}&${family}`}>
              Compare {compareIds.length} plans
            </Link>
          ) : (
            <span className="muted">Pick one more plan</span>
          )}
          <button type="button" className="chip-clear" onClick={() => updateParams({ compare: null })}>
            Clear
          </button>
        </div>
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
          {result.plans.length === 0 && !loading && (
            <div className="card">
              <p>No plans match these filters.</p>
              <button type="button" className="btn btn-light" onClick={clearFilters}>
                Clear filters
              </button>
            </div>
          )}

          <div className="plan-cards">
            {result.plans.map((plan) => {
              const picked = compareIds.includes(plan.planId);
              const full = compareIds.length >= MAX_COMPARE && !picked;
              return (
                <div key={plan.planId} className={picked ? "card card-picked" : "card"}>
                  <p className="muted">
                    {plan.insurer}
                    {plan.popular && <span className="badge badge-popular">Popular</span>}
                  </p>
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
                  <label className="compare-tick" title={full ? "You can compare at most 3 plans" : ""}>
                    <input
                      type="checkbox"
                      checked={picked}
                      disabled={full}
                      onChange={() => toggleCompare(plan.planId)}
                    />
                    Compare
                  </label>
                  <Link
                    className="btn"
                    to={`/breakdown?planId=${plan.planId}&cover=${result.cover}&ages=${result.members.join(",")}`}
                  >
                    View price breakdown
                  </Link>
                </div>
              );
            })}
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
          </p>
        </>
      )}
    </div>
  );
}
