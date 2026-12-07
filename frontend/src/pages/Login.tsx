// Owner: Harshita. Login with email OR mobile + password (PS SS-A3, scenario 2).
// The backend gives the same message for every wrong login, so we just show it.
// ?returnTo=/proposal?quoteId=12 sends the customer back to their saved quote after login.
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { login } from "../api";
import { saveRole, saveToken } from "../auth";

export default function Login() {
  const [query] = useSearchParams();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await login(username.trim(), password);
      saveToken(result.access_token);
      saveRole(result.role);
      // Only a path inside our own site: "/x" yes, a full URL or "//other.site" no.
      const returnTo = query.get("returnTo") ?? "";
      const home = result.role === "CUSTOMER" ? "/policies" : "/staff"; // staff land on their desk
      navigate(returnTo.startsWith("/") && !returnTo.startsWith("//") ? returnTo : home);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card auth-form" onSubmit={handleSubmit}>
      <h1>Login</h1>
      <label>
        Email or mobile
        <input value={username} onChange={(e) => setUsername(e.target.value)} required autoComplete="username" />
      </label>
      <label>
        Password
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required
          autoComplete="current-password" />
      </label>
      {error && <p className="error" role="alert">{error}</p>}
      <button className="btn" disabled={busy}>{busy ? "Logging in…" : "Login"}</button>
      <p className="muted">
        New customer? <Link to="/register">Register</Link>
      </p>
    </form>
  );
}
