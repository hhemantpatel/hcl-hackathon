// Owner: Hemant. AI-B knowledge assistant (PS 3.9, SS-I1..I7, scenarios 16-20).
// Login is optional. A plan page can link here as /ask?planId=BG-FS so the answer
// uses that plan's wording (SS-I7).
import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { askKnowledge } from "../api";
import type { KnowledgeAnswer } from "../types";

// One question and what came back for it.
interface Entry {
  id: number;
  question: string;
  answer: KnowledgeAnswer | null; // null if the request failed
  error: string | null;
}

export default function Ask() {
  const [searchParams] = useSearchParams();
  const planId = searchParams.get("planId"); // null = no plan selected
  const [question, setQuestion] = useState("");
  const [entries, setEntries] = useState<Entry[]>([]);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault(); // stop the browser reloading the page
    const text = question.trim();
    if (!text) return;

    setLoading(true);
    setQuestion("");
    let entry: Entry;
    try {
      const answer = await askKnowledge(text, planId);
      entry = { id: Date.now(), question: text, answer, error: null };
    } catch (err) {
      entry = { id: Date.now(), question: text, answer: null, error: (err as Error).message };
    }
    setEntries((current) => [...current, entry]); // newest at the bottom, like a chat
    setLoading(false);
  }

  return (
    <div>
      <h2>Ask about your policy</h2>
      <p className="muted">
        Answers come only from approved SecureShield documents, with the document, section and
        version. Try "What is the waiting period for existing conditions?"
        {planId && <> You are asking about plan <strong>{planId}</strong>.</>}
      </p>

      {entries.map((entry) => (
        <div key={entry.id} className="card">
          <p>
            <strong>You:</strong> {entry.question}
          </p>

          {entry.error && <p className="error">{entry.error}</p>}

          {entry.answer && (
            <>
              <p>
                <span className={`badge badge-${entry.answer.confidence.toLowerCase()}`}>
                  {entry.answer.confidence}
                </span>{" "}
                {entry.answer.answer}
              </p>

              {entry.answer.sources.length > 0 && (
                <ul className="sources">
                  {entry.answer.sources.map((s) => (
                    <li key={`${s.document}-${s.version}-${s.section}`}>
                      {/* <details> = a built-in "click to open" box, no JavaScript needed */}
                      <details>
                        <summary>
                          {s.document}, section "{s.section}", version {s.version}
                        </summary>
                        <p className="excerpt">{s.excerpt}</p>
                      </details>
                    </li>
                  ))}
                </ul>
              )}

              {entry.answer.followUpRequired && (
                <p className="notice">
                  Not fully sure? Customer care can check this for you. Your question is logged
                  for follow-up.
                </p>
              )}
            </>
          )}
        </div>
      ))}

      {loading && <p className="muted">Searching the approved documents...</p>}

      <form onSubmit={handleSubmit} className="ask-form">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a question about cover, claims, renewal..."
          minLength={3} // same limits as the backend (3..500 characters)
          maxLength={500}
          required
        />
        <button type="submit" className="btn" disabled={loading}>
          Ask
        </button>
      </form>

      <p className="muted">
        Looking for a plan instead? Try the <Link to="/advisor">plan advisor</Link>.
      </p>
    </div>
  );
}
