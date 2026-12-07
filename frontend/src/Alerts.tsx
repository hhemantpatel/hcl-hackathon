// Owner: Hemant. The "Alerts" bell in the header (in-app notifications, PS SS-G6 / renewals).
// Built only from data the customer can already see: renewal due, free-look still open,
// open claims and their missing documents. Nothing is stored; it is worked out on each login.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getClaim, listClaims, listPolicies } from "./api";
import { getToken } from "./auth";

interface Alert {
  text: string;
  link: string;
}

// The renewal document's EMAIL reminder goes 30 days before expiry; the in-app alert shows
// earlier (60 days), so a customer who logs in has time to compare before renewing.
const RENEWAL_WINDOW_DAYS = 60;

async function loadAlerts(): Promise<Alert[]> {
  const alerts: Alert[] = [];
  const policies = await listPolicies(1);
  for (const p of policies.items) {
    if (
      p.status !== "CANCELLED" &&
      p.renewalDays >= 0 &&
      p.renewalDays <= RENEWAL_WINDOW_DAYS
    ) {
      alerts.push({
        text: `${p.plan} (${p.policyNo}): renewal due in ${p.renewalDays} days`,
        link: "/policies",
      });
    }
    if (p.canCancel) {
      alerts.push({
        text: `${p.plan}: free-look open until ${p.freeLookEnd}`,
        link: "/policies",
      });
    }
  }
  const claims = await listClaims();
  for (const c of claims
    .filter((claim) => claim.status !== "DECIDED")
    .slice(0, 3)) {
    const detail = await getClaim(c.claimNo);
    const due = detail.documents
      .filter((d) => d.status === "DUE")
      .map((d) => d.label);
    const text =
      due.length > 0
        ? `Claim ${c.claimNo}: still due: ${due.join(", ")}`
        : `Claim ${c.claimNo}: ${c.status.replace(/_/g, " ").toLowerCase()}`;
    alerts.push({ text, link: `/claims/${c.claimNo}` });
  }
  return alerts;
}

export default function Alerts() {
  const token = getToken();
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [open, setOpen] = useState(false);

  // Load again whenever someone logs in or out (the token changes).
  useEffect(() => {
    if (!token) return;
    let active = true;
    loadAlerts()
      .then((list) => {
        if (active) setAlerts(list);
      })
      .catch(() => {
        if (active) setAlerts([]); // alerts are a convenience: never break the header
      });
    return () => {
      active = false;
    };
  }, [token]);

  if (!token) return null;

  return (
    <div className="alerts">
      <button
        className="link-button alerts-button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
      >
        Alerts{" "}
        {alerts.length > 0 && (
          <span className="alerts-count">{alerts.length}</span>
        )}
      </button>
      {open && (
        <div className="alerts-panel" role="dialog" aria-label="Alerts">
          {alerts.length === 0 && (
            <p className="muted">No alerts. You are all set.</p>
          )}
          {alerts.map((a) => (
            <Link key={a.text} to={a.link} onClick={() => setOpen(false)}>
              {a.text}
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
