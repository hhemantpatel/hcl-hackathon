// Owner: Hemant. The plan advisor (AI-A) as a floating chat button on the shopping pages,
// instead of a page of its own. Inside it is the same <Advisor /> component, so the rules
// and tests do not change; only where it is shown changed.
import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import Advisor from "./pages/Advisor";

// Pages where a customer is still choosing a plan.
const SHOPPING_PAGES = ["/", "/plans", "/compare", "/breakdown"];

// Any button on a page can open the advisor: window.dispatchEvent(new Event(OPEN_ADVISOR)).
export const OPEN_ADVISOR = "open-advisor";

export default function FloatingAdvisor() {
  const location = useLocation();
  // /?advisor=open (old /advisor links are sent here) opens it straight away.
  const [open, setOpen] = useState(
    new URLSearchParams(location.search).get("advisor") === "open",
  );

  useEffect(() => {
    const show = () => setOpen(true);
    window.addEventListener(OPEN_ADVISOR, show);
    return () => window.removeEventListener(OPEN_ADVISOR, show);
  }, []);

  if (!SHOPPING_PAGES.includes(location.pathname)) return null;

  return (
    <>
      {open && (
        <aside className="advisor-float" aria-label="Plan advisor">
          <div className="advisor-float-head">
            <strong>Plan advisor</strong>
            <span className="muted">
              Premiums come from our rating engine, not the AI.
            </span>
            <button
              className="link-button"
              onClick={() => setOpen(false)}
              aria-label="Close the plan advisor"
            >
              ✕
            </button>
          </div>
          <div className="advisor-float-body">
            <Advisor />
          </div>
        </aside>
      )}
      {!open && (
        <button className="advisor-fab" onClick={() => setOpen(true)}>
          Not sure? Ask the plan advisor
        </button>
      )}
    </>
  );
}
