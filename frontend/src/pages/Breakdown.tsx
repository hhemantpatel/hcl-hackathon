// Owner: Vaibhav. Premium breakdown, add-ons and "Buy this plan" (PS 3.5 module C, SS-C1..C5, SS-B5).
// URL: /breakdown?planId=BG-FS&cover=1000000&ages=35,33,6[&addons=OPD,CRITICAL_ILLNESS]
// (the same link the AI-A advisor's "Get quote" button opens). Public: no login needed to look.
// Every number comes from POST /api/quotes/preview; the browser never calculates a price.
// Ticking an add-on changes the URL, which triggers a new preview (any change recalculates).
// "Buy this plan": a visitor logs in first and comes back to this same URL (same plan, members,
// cover, add-ons); then the quote is saved (POST /api/quotes) and the proposal page opens.
import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { getAddons, previewQuote, saveQuote } from "../api";
import { isLoggedIn } from "../auth";
import type { Addon, QuoteBreakdown } from "../types";

function rupees(amount: number): string {
  return "INR " + amount.toLocaleString("en-IN");
}

function lakh(amount: number): string {
  return `${amount / 100000} lakh`;
}

// 0.05 -> "5%"
function percent(rate: number): string {
  return `${Math.round(rate * 10000) / 100}%`;
}

function describeFamily(familyType: string): string {
  const match = /^(\d+)A(\d+)C$/.exec(familyType);
  if (!match) return familyType;
  const adults = Number(match[1]);
  const children = Number(match[2]);
  const parts = [`${adults} adult${adults === 1 ? "" : "s"}`];
  if (children > 0) parts.push(`${children} child${children === 1 ? "" : "ren"}`);
  return parts.join(", ");
}

export default function Breakdown() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const location = useLocation();
  const planId = params.get("planId") ?? "";
  const cover = params.get("cover") ?? "";
  const ages = params.get("ages") ?? "";
  const addons = params.get("addons") ?? "";
  const chosenAddons = addons.split(",").filter((code) => code !== "");

  // ----- the add-on list (from the addons table) for the tick boxes; loaded once -----
  const [addonOptions, setAddonOptions] = useState<Addon[]>([]);
  useEffect(() => {
    let ignore = false;
    getAddons()
      .then((list) => {
        if (!ignore) setAddonOptions(list);
      })
      .catch(() => {
        // No list = no tick boxes; the breakdown itself still works.
      });
    return () => {
      ignore = true;
    };
  }, []);

  function toggleAddon(code: string) {
    const picked = chosenAddons.includes(code)
      ? chosenAddons.filter((c) => c !== code)
      : [...chosenAddons, code];
    // keep the list order of the tick boxes, so the same choice always gives the same URL
    const ordered = addonOptions.map((a) => a.code).filter((c) => picked.includes(c));
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (ordered.length > 0) next.set("addons", ordered.join(","));
        else next.delete("addons");
        return next;
      },
      { replace: true },
    );
  }

  // ----- Buy this plan: login if needed (and come back here), save the quote, open the proposal -----
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const loginLink = `/login?returnTo=${encodeURIComponent(location.pathname + location.search)}`;

  async function handleBuy() {
    if (saving) return; // ignore a double click while we wait
    if (!isLoggedIn()) {
      navigate(loginLink); // login brings the customer back to this exact URL
      return;
    }
    setSaving(true);
    setSaveError(null);
    try {
      const saved = await saveQuote({
        planId,
        cover: Number(cover),
        members: ages.split(",").map(Number),
        addons: chosenAddons,
      });
      navigate(`/proposal?quoteId=${saved.quoteId}`);
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Could not save the quote");
      setSaving(false);
    }
  }

  // The last answer from the API, tagged with the request it answers.
  // "Loading" = the URL asks for something newer than what we have; it is derived, not stored.
  const requestKey = `${planId}|${cover}|${ages}|${addons}`;
  const [loaded, setLoaded] = useState<{
    key: string;
    data: QuoteBreakdown | null;
    error: string | null;
  }>({ key: "", data: null, error: null });

  useEffect(() => {
    if (!planId || !cover || !ages) return;
    let ignore = false; // a newer request replaced this one: drop its late answer
    previewQuote({
      planId,
      cover: Number(cover),
      members: ages.split(",").map(Number),
      addons: addons ? addons.split(",") : [],
    })
      .then((data) => {
        if (!ignore) setLoaded({ key: requestKey, data, error: null });
      })
      .catch((err: unknown) => {
        const message = err instanceof Error ? err.message : "Could not calculate the price";
        if (!ignore) setLoaded({ key: requestKey, data: null, error: message });
      });
    return () => {
      ignore = true;
    };
  }, [planId, cover, ages, addons, requestKey]);

  const loading = loaded.key !== requestKey;
  const quote = loaded.data; // the previous breakdown stays visible while the new one loads
  const error = loading ? null : loaded.error;

  const plansLink = `/plans?ages=${ages}&cover=${cover}`;

  if (!planId || !cover || !ages) {
    return (
      <div>
        <h2>Premium breakdown</h2>
        <p>
          Pick a plan first. <Link to="/">Get a quick quote</Link>
        </p>
      </div>
    );
  }

  return (
    <div>
      <p>
        <Link to={plansLink}>← Back to all plans</Link>
      </p>
      <h2>Premium breakdown{quote ? `: ${quote.planName}` : ""}</h2>

      {loading && <p className="muted">Calculating...</p>}
      {error && (
        <div className="card">
          <p className="error" role="alert">
            {error}
          </p>
          <Link to={plansLink}>See all plans</Link> ·{" "}
          <Link to={`/?ages=${ages}&cover=${cover}`}>Change details</Link>
        </div>
      )}

      {quote && (
        <div className="card">
          <p className="muted">
            {quote.insurer} · cover {lakh(quote.sumInsured)} · {describeFamily(quote.familyType)}{" "}
            (ages {quote.memberAges.join(", ")})
          </p>

          <table className="breakdown">
            <tbody>
              <tr>
                <td>
                  Base premium ({quote.planName}, {lakh(quote.sumInsured)} cover)
                </td>
                <td>{rupees(quote.basePremium)}</td>
              </tr>
              <tr>
                <td>× Family factor ({describeFamily(quote.familyType)})</td>
                <td>× {quote.familyFactor.toFixed(2)}</td>
              </tr>
              <tr>
                <td>× Age factor (eldest member, age band {quote.ageBand})</td>
                <td>× {quote.ageFactor.toFixed(2)}</td>
              </tr>
              <tr className="subtotal">
                <td>Plan premium (rounded to the rupee)</td>
                <td>{rupees(quote.planPremium)}</td>
              </tr>
              <tr>
                <td>− Online discount ({percent(quote.discountRate)})</td>
                <td>− {rupees(quote.discount)}</td>
              </tr>
              {quote.addons.map((addon) => (
                <tr key={addon.code}>
                  <td>+ {addon.name}</td>
                  <td>+ {rupees(addon.price)}</td>
                </tr>
              ))}
              <tr>
                <td>+ Taxes ({percent(quote.taxRate)})</td>
                <td>+ {rupees(quote.taxes)}</td>
              </tr>
              <tr className="total">
                <td>Total a year</td>
                <td>{rupees(quote.total)}</td>
              </tr>
              <tr>
                <td className="muted">Monthly equivalent (paid yearly)</td>
                <td className="muted">about {rupees(quote.monthlyEquivalent)} a month</td>
              </tr>
            </tbody>
          </table>

          {addonOptions.length > 0 && (
            <fieldset className="addons">
              <legend>Optional add-ons (yearly)</legend>
              {addonOptions.map((addon) => (
                <label key={addon.code} className="addon-tick">
                  <input
                    type="checkbox"
                    checked={chosenAddons.includes(addon.code)}
                    onChange={() => toggleAddon(addon.code)}
                    disabled={saving}
                  />
                  {addon.name} <span className="muted">+ {rupees(addon.price)}</span>
                </label>
              ))}
            </fieldset>
          )}

          <div className="buy">
            <button type="button" className="btn" onClick={handleBuy} disabled={saving || loading}>
              {saving
                ? "Saving your quote..."
                : isLoggedIn()
                  ? `Buy this plan for ${rupees(quote.total)} a year`
                  : "Log in to buy this plan"}
            </button>
            {!isLoggedIn() && (
              <p className="muted">
                You'll come straight back to this plan with the same members, cover and add-ons.
              </p>
            )}
            {saveError && (
              <p className="error" role="alert">
                {saveError} {saveError.toLowerCase().includes("log in") && <Link to={loginLink}>Log in</Link>}
              </p>
            )}
          </div>

          <p className="disclaimer">
            Calculated by SecureShield's premium engine from the insurer's rating table. The price
            is confirmed after the health declaration (underwriting).
          </p>
        </div>
      )}
    </div>
  );
}
