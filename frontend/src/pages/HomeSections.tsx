// Owner: Hemant. The lower part of the home page: real plans from the database, why to buy
// health insurance, and short answers from our approved documents (with a link to Ask).
// Prices come from the premium engine (GET /api/plans), never typed in here.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getPlans } from "../api";
import FamilyScene, { CAPTIONS } from "../FamilyArt";
import { OPEN_ADVISOR } from "../FloatingAdvisor";
import type { PlanCard } from "../types";

// The sample family the home page prices for: one adult aged 30, cover 20 lakh.
const SAMPLE_AGES = [30];
const SAMPLE_COVER = 2000000;

const REASONS = [
  {
    title: "One hospital stay can cost years of savings",
    text: "A few days in hospital can run into lakhs. Insurance pays the big bills so your savings stay safe.",
  },
  {
    title: "Cashless treatment",
    text: "At network hospitals the insurer pays the hospital directly. You show your health card, not your bank balance.",
  },
  {
    title: "Buy young, pay less",
    text: "Premiums go up with the age of the eldest member, and waiting periods start from the day you buy.",
  },
  {
    title: "Save tax",
    text: "Health insurance premiums can be claimed under section 80D of the Income Tax Act, within its limits.",
  },
  {
    title: "Cover for the whole family",
    text: "One floater policy covers you, your spouse and your children under one sum insured.",
  },
  {
    title: "30 days to change your mind",
    text: "Not happy? Cancel within the free-look period: if no claim was made, you get a refund less the days you were covered.",
  },
];

// Each answer comes from an approved SecureShield document; Ask shows the exact source and version.
const QUESTIONS = [
  {
    q: "How long is the free-look period?",
    a: "30 days from the day you receive the policy.",
  },
  {
    q: "Is anything covered in the first month?",
    a: "Accidents are covered from day one. Illness claims start after a 30-day initial waiting period.",
  },
  {
    q: "What do I need for a cashless claim?",
    a: "Your health card or ID, the doctor's advice and the hospital's cost estimate. The discharge summary follows after discharge.",
  },
  {
    q: "What if I renew late?",
    a: "There is a 30-day grace period after the expiry date, but there is no cover during it.",
  },
];

function rupees(amount: number): string {
  return "₹" + amount.toLocaleString("en-IN");
}

export default function HomeSections() {
  const [plans, setPlans] = useState<PlanCard[]>([]);

  useEffect(() => {
    getPlans(SAMPLE_AGES, SAMPLE_COVER)
      .then((result) => setPlans(result.plans))
      .catch(() => setPlans([])); // the section simply stays hidden if the API is down
  }, []);

  return (
    <>
      {plans.length > 0 && (
        <section className="home-section">
          <div className="section-head">
            <div>
              <span className="eyebrow">Our plans</span>
              <h2>Plans from trusted insurers</h2>
              <p className="muted">
                Yearly price for one adult aged 30 with 20 lakh cover. Your
                family's price is one click away.
              </p>
            </div>
            <Link className="btn btn-light" to="/plans">
              See all plans
            </Link>
          </div>
          <div className="mini-plans">
            {plans.map((p) => (
              <article className="card mini-plan" key={p.planId}>
                <span className="muted">{p.insurer}</span>
                <h3>
                  {p.planName}{" "}
                  {p.popular && (
                    <span className="badge badge-popular">Popular</span>
                  )}
                </h3>
                <p className="price">
                  {rupees(p.annualPremium)}{" "}
                  <span className="muted">a year</span>
                </p>
                <ul className="ticks">
                  <li>
                    {p.cashlessHospitals.toLocaleString("en-IN")} cashless
                    hospitals
                  </li>
                  <li>{p.claimSettlementPct}% claims settled</li>
                  <li>
                    {p.copayPct === 0
                      ? "No co-payment"
                      : `${p.copayPct}% co-payment`}
                  </li>
                </ul>
                <Link
                  to={`/breakdown?planId=${p.planId}&ages=${SAMPLE_AGES.join(",")}&cover=${SAMPLE_COVER}`}
                >
                  View price breakdown
                </Link>
              </article>
            ))}
          </div>
        </section>
      )}

      <section className="home-section">
        <span className="eyebrow">Every kind of family</span>
        <h2>One plan for the people you love</h2>
        <div className="family-cards">
          <div className="card">
            <FamilyScene kind="couple" />
            <h3>{CAPTIONS.couple}</h3>
            <p className="muted">Enter your age and your spouse's age. Two adults, one price.</p>
          </div>
          <div className="card">
            <FamilyScene kind="single" />
            <h3>{CAPTIONS.single}</h3>
            <p className="muted">
              No spouse? Leave that box empty and add your children's ages. A parent on their own
              is covered, whatever the reason.
            </p>
          </div>
          <div className="card">
            <FamilyScene kind="big" />
            <h3>{CAPTIONS.big}</h3>
            <p className="muted">Add as many children as you need: up to six people share one sum insured.</p>
          </div>
        </div>
      </section>

      <section className="home-section why">
        <span className="eyebrow">Why health insurance</span>
        <h2>Why every family should have health cover</h2>
        <div className="reasons">
          {REASONS.map((r) => (
            <div className="reason" key={r.title}>
              <h3>{r.title}</h3>
              <p className="muted">{r.text}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="home-section">
        <div className="advisor-banner">
          <div>
            <h2>Not sure which plan fits?</h2>
            <p>
              Describe your family in your own words. The plan advisor suggests
              plans with exact premiums and says why.
            </p>
          </div>
          <button
            className="btn"
            onClick={() => window.dispatchEvent(new Event(OPEN_ADVISOR))}
          >
            Try the plan advisor
          </button>
        </div>
      </section>

      <section className="home-section">
        <span className="eyebrow">Common questions</span>
        <h2>Quick answers</h2>
        <div className="faq">
          {QUESTIONS.map((item) => (
            <details key={item.q}>
              <summary>{item.q}</summary>
              <p>{item.a}</p>
            </details>
          ))}
        </div>
        <p className="muted">
          More questions? <Link to="/ask">Ask SecureShield</Link>: answers with
          the document, section and version.
        </p>
      </section>
    </>
  );
}
