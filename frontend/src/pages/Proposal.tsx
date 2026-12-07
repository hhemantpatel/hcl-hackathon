// Owner: Abhishek. Proposal form with the health declaration (PS SS-D1..D4, scenarios 8-9).
// Opened as /proposal?quoteId=12 after a quote is saved. Login is required here:
// a proposal holds personal health data.
import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { submitProposal } from "../api";
import { isLoggedIn } from "../auth";
import type { Decision, InsuredMember } from "../types";
import UwResult from "./UwResult";

type Relationship = InsuredMember["relationship"];

function emptyMember(relationship: Relationship): InsuredMember {
  return { name: "", dob: "", relationship, condition: null, conditionSince: null };
}

export default function Proposal() {
  const [query] = useSearchParams();
  const [quoteId, setQuoteId] = useState(query.get("quoteId") ?? "");
  const [members, setMembers] = useState<InsuredMember[]>([emptyMember("SELF")]);
  const [nominee, setNominee] = useState("");
  const [nomineeRelation, setNomineeRelation] = useState("");
  const [address, setAddress] = useState("");
  const [declared, setDeclared] = useState(false);
  const [wordingRead, setWordingRead] = useState(false);
  const [decision, setDecision] = useState<Decision | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // Change one field of member number i, keep the others as they are.
  function updateMember(i: number, change: Partial<InsuredMember>) {
    setMembers((old) => old.map((m, j) => (j === i ? { ...m, ...change } : m)));
    setDecision(null); // an old decision no longer matches the form
  }

  function addMember() {
    // The second person is usually the spouse, the rest are children.
    setMembers([...members, emptyMember(members.length === 1 ? "SPOUSE" : "CHILD")]);
    setDecision(null);
  }

  function removeMember(i: number) {
    setMembers(members.filter((_, j) => j !== i));
    setDecision(null);
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (busy) return; // ignore a double click while we wait
    setBusy(true);
    setError("");
    setDecision(null);
    try {
      const result = await submitProposal({
        quoteId: Number(quoteId),
        members,
        nomineeName: nominee,
        nomineeRelationship: nomineeRelation,
        nomineeShare: 100,
        address,
        declarationAccepted: declared,
        wordingRead,
      });
      setDecision(result);
    } catch (err) {
      setError((err as Error).message);
    }
    setBusy(false);
  }

  if (!isLoggedIn()) {
    // After login the user comes back to this same page with the same quote.
    const returnTo = encodeURIComponent("/proposal?" + query.toString());
    return <Link to={`/login?returnTo=${returnTo}`}>Sign in to continue with your saved quote</Link>;
  }

  return (
    <>
      <h1>Health declaration</h1>
      <form className="card" onSubmit={handleSubmit}>
        <label>
          Saved quote ID
          <input type="number" min="1" required value={quoteId} onChange={(e) => setQuoteId(e.target.value)} />
        </label>

        {members.map((m, i) => (
          <fieldset key={i}>
            <legend>Member {i + 1}</legend>
            <label>
              Name
              <input required value={m.name} onChange={(e) => updateMember(i, { name: e.target.value })} />
            </label>
            <label>
              Date of birth
              <input type="date" required value={m.dob} onChange={(e) => updateMember(i, { dob: e.target.value })} />
            </label>
            <label>
              Relationship
              <select
                value={m.relationship}
                onChange={(e) => updateMember(i, { relationship: e.target.value as Relationship })}
              >
                <option>SELF</option>
                <option>SPOUSE</option>
                <option>CHILD</option>
              </select>
            </label>
            <label>
              Existing condition?
              {/* condition = null means "No"; "" means "Yes, not typed yet" */}
              <select
                value={m.condition === null ? "no" : "yes"}
                onChange={(e) =>
                  updateMember(i, { condition: e.target.value === "yes" ? "" : null, conditionSince: null })
                }
              >
                <option value="no">No</option>
                <option value="yes">Yes</option>
              </select>
            </label>
            {m.condition !== null && (
              <>
                <label>
                  Condition
                  <input required value={m.condition} onChange={(e) => updateMember(i, { condition: e.target.value })} />
                </label>
                <label>
                  Since when
                  <input
                    type="date"
                    required
                    value={m.conditionSince ?? ""}
                    onChange={(e) => updateMember(i, { conditionSince: e.target.value })}
                  />
                </label>
              </>
            )}
            {i > 0 && (
              <button type="button" onClick={() => removeMember(i)}>
                Remove member
              </button>
            )}
          </fieldset>
        ))}

        {members.length < 4 && (
          <button type="button" onClick={addMember}>
            Add member
          </button>
        )}

        <label>
          Nominee name (100% share)
          <input required value={nominee} onChange={(e) => setNominee(e.target.value)} />
        </label>
        <label>
          Relationship to nominee
          <input required value={nomineeRelation} onChange={(e) => setNomineeRelation(e.target.value)} />
        </label>
        <label>
          Communication address
          <textarea required value={address} onChange={(e) => setAddress(e.target.value)} />
        </label>
        <label>
          <input type="checkbox" required checked={declared} onChange={(e) => setDeclared(e.target.checked)} />
          My declarations are complete and accurate.
        </label>
        <label>
          <input type="checkbox" required checked={wordingRead} onChange={(e) => setWordingRead(e.target.checked)} />
          I have read the wording, exclusions and waiting periods.
        </label>
        <button className="btn" disabled={busy}>
          {busy ? "Checking…" : "Check proposal"}
        </button>
      </form>

      {error && <p className="error" role="alert">{error}</p>}
      {decision && <UwResult decision={decision} />}
    </>
  );
}
