// Owner: Harshita. Claim tracker (PS SS-G2, SS-G3, scenario 12): four steps with status and
// date, then the documents: which are received, which are still due, and an upload for each.
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getClaim, uploadClaimDocument } from "../api";
import type { ClaimDetail } from "../types";

const STEP_LABEL = { DONE: "Done", IN_PROGRESS: "In progress", PENDING: "Pending" };

export default function ClaimTracker() {
  const { id } = useParams(); // the claim number, e.g. CL-26-0388
  const [claim, setClaim] = useState<ClaimDetail | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!id) return;
    getClaim(id)
      .then(setClaim)
      .catch((err) => setError((err as Error).message));
  }, [id]);

  async function handleUpload(docType: string, file: File | undefined) {
    if (!id || !file) return;
    setBusy(true);
    setError("");
    try {
      setClaim(await uploadClaimDocument(id, docType, file)); // the reply is the updated tracker
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (error && !claim) return <p className="error" role="alert">{error}</p>;
  if (!claim) return <p>Loading…</p>;

  return (
    <>
      <h1>Claim {claim.claimNo}</h1>
      <p className="muted">
        {claim.member} · {claim.hospital} · admitted {claim.admissionDate} · {claim.mode} · estimate ₹
        {Number(claim.estimate).toLocaleString("en-IN")} · policy {claim.policyNo}
      </p>

      <ol className="tracker">
        {claim.steps.map((s) => (
          <li key={s.step} className={`step step-${s.status.toLowerCase()}`}>
            <strong>{s.step}</strong>
            <span>{STEP_LABEL[s.status]}{s.date ? ` · ${s.date}` : ""}</span>
            {s.note && <small>{s.note}</small>}
          </li>
        ))}
      </ol>

      <section className="card">
        <h2>Documents</h2>
        <table className="docs">
          <tbody>
            {claim.documents.map((d) => (
              <tr key={d.type}>
                <td>{d.label}</td>
                <td className={d.status === "RECEIVED" ? "ok" : "due"}>
                  {d.status === "RECEIVED" ? `Received ${d.date}` : "Due"}
                </td>
                <td>
                  {d.status === "DUE" && (
                    <input type="file" accept=".pdf,.jpg,.jpeg,.png" disabled={busy}
                      aria-label={`Upload ${d.label}`}
                      onChange={(e) => handleUpload(d.type, e.target.files?.[0])} />
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {error && <p className="error" role="alert">{error}</p>}
      </section>
      <p><Link to="/claims">All my claims</Link></p>
    </>
  );
}
