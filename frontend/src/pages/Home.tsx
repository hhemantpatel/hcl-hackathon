// Owner: Vaibhav. Quick quote (PS 3.4, SS-B1): a visitor gets prices first, no login, no personal data.
// The form only collects ages and cover, then opens /plans?ages=35,33,6&cover=1000000.
// The family travels in the URL, so it survives a refresh, the back button and the login detour (SS-B5).
import { useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import HomeSections from "./HomeSections";

// Cover amounts the plans are sold at (PS 3.12 base table). The backend checks the value again.
const COVERS = [
  { value: 500000, label: "INR 5 lakh" },
  { value: 1000000, label: "INR 10 lakh" },
  { value: 2000000, label: "INR 20 lakh" },
];

// "6, 4" -> [6, 4]; null if any part is not a whole number from 0 to 120.
function parseAgeList(text: string): number[] | null {
  const parts = text
    .split(",")
    .map((p) => p.trim())
    .filter((p) => p !== "");
  const ages = parts.map(Number);
  return ages.every((a) => Number.isInteger(a) && a >= 0 && a <= 120)
    ? ages
    : null;
}

export default function Home() {
  const navigate = useNavigate();
  // "Change details" on the plans page comes back here with the old values in the URL.
  const [params] = useSearchParams();
  const previous = (params.get("ages") ?? "")
    .split(",")
    .filter((a) => a !== "");

  const [selfAge, setSelfAge] = useState(previous[0] ?? "");
  const [spouseAge, setSpouseAge] = useState(previous[1] ?? "");
  const [childAges, setChildAges] = useState(previous.slice(2).join(", "));
  const [cover, setCover] = useState(params.get("cover") ?? "1000000");
  const [error, setError] = useState<string | null>(null);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const self = Number(selfAge);
    if (!Number.isInteger(self) || self < 18 || self > 120) {
      setError("Your age must be a whole number, 18 or more.");
      return;
    }
    const spouse = spouseAge.trim() === "" ? [] : parseAgeList(spouseAge);
    const children = parseAgeList(childAges);
    if (spouse === null || children === null) {
      setError("Ages must be whole numbers between 0 and 120, e.g. 6, 4.");
      return;
    }
    // The rating table (PS SS-B1) prices self, self + spouse, or both with up to two children.
    if (children.length > 2) {
      setError("We can quote up to two children online. For a bigger family, please call us.");
      return;
    }
    if (children.length > 0 && spouse.length === 0) {
      setError("Children are quoted with both parents on the plan. Add your spouse's age, or call us.");
      return;
    }
    const ages = [self, ...spouse, ...children];
    if (ages.length > 6) {
      setError("At most 6 members can be insured on one plan.");
      return;
    }
    setError(null);
    navigate(`/plans?ages=${ages.join(",")}&cover=${cover}`);
  }

  return (
    <div>
      {/* Layout of PS Figure 1: message + facts on the left, the quick quote on the right. */}
      <section className="hero">
        <div>
          <span className="eyebrow">Health insurance marketplace</span>
          <h1>Cover your whole family. Compare plans in minutes.</h1>
          <p className="muted">
            See exact yearly premiums from six insurers side by side, buy
            online, and keep your policy and claims in one place. No login
            needed for a quote.
          </p>
          <div className="stats">
            <div className="stat">
              <strong>10</strong>
              <span>plans from six insurers, compared side by side</span>
            </div>
            <div className="stat">
              <strong>30 days</strong>
              <span>free-look period to cancel for a refund</span>
            </div>
            <div className="stat">
              <strong>5%</strong>
              <span>online discount on the plan premium</span>
            </div>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="card quick-quote" noValidate>
          <h3>Get your health quote</h3>
          <p className="muted">Takes about a minute. No sign-in needed.</p>
          <div className="form-row">
            <label>
              Your age
              <input
                type="number"
                min={18}
                max={120}
                value={selfAge}
                onChange={(e) => setSelfAge(e.target.value)}
                placeholder="35"
                required
              />
            </label>
            <label>
              Spouse's age <span className="muted">(optional)</span>
              <input
                type="number"
                min={18}
                max={120}
                value={spouseAge}
                onChange={(e) => setSpouseAge(e.target.value)}
                placeholder="33"
              />
            </label>
          </div>
          <label>
            Children's ages{" "}
            <span className="muted">(optional, up to two, separated by commas)</span>
            <input
              type="text"
              inputMode="numeric"
              value={childAges}
              onChange={(e) => setChildAges(e.target.value)}
              placeholder="6"
            />
          </label>
          <label>
            Cover amount (sum insured)
            <select value={cover} onChange={(e) => setCover(e.target.value)}>
              {COVERS.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>
          </label>

          {error && <p className="error">{error}</p>}

          <button type="submit" className="btn">
            View plans
          </button>
        </form>
      </section>

      <div className="steps-row">
        <div>
          <b>1</b>
          <p>
            Get a quote<small>Tell us who to cover.</small>
          </p>
        </div>
        <div>
          <b>2</b>
          <p>
            Compare plans<small>Premiums and features side by side.</small>
          </p>
        </div>
        <div>
          <b>3</b>
          <p>
            Buy online<small>Proposal, KYC and payment.</small>
          </p>
        </div>
        <div>
          <b>4</b>
          <p>
            Manage and claim
            <small>Policy, renewals and claims in one place.</small>
          </p>
        </div>
      </div>
      <HomeSections />
    </div>
  );
}
