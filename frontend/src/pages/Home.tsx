// Owner: Vaibhav (quick quote). For now it also shows whether the API is reachable.
import { useEffect, useState } from "react";
import { getHealth } from "../api";

export default function Home() {
  const [apiStatus, setApiStatus] = useState("checking...");
  const [error, setError] = useState("");

  // Runs once when the page opens: ask the backend GET /health.
  useEffect(() => {
    getHealth()
      .then((h) => setApiStatus(h.status))
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Cannot reach the API"));
  }, []);

  return (
    <div>
      <h2>Home</h2>
      {error ? <p className="error">API: {error}</p> : <p>API: {apiStatus}</p>}
    </div>
  );
}
