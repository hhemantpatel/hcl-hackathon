// Owner: Harshita. Registration + simulated KYC (PS SS-A1, SS-A2, scenario 1).
// The browser checks the simple formats (pattern=) so the customer sees mistakes at once;
// the backend checks everything again, because a request can skip this page.
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { register, verifyKyc, type RegisterInput } from "../api";
import { saveToken } from "../auth";
import type { Profile } from "../types";

const EMPTY: RegisterInput = {
  fullName: "",
  dob: "",
  mobile: "",
  email: "",
  pan: "",
  pinCode: "",
  password: "",
  consent: false,
};

export default function Register() {
  const [form, setForm] = useState<RegisterInput>(EMPTY);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // Change one field, keep the others.
  function update(change: Partial<RegisterInput>) {
    setForm({ ...form, ...change });
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await register(form);
      saveToken(result.access_token); // registered = logged in
      setProfile(result.profile);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function handleKyc() {
    setBusy(true);
    try {
      setProfile(await verifyKyc());
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  // After registering: show the profile. The PAN is only ever shown masked.
  if (profile) {
    return (
      <section className="card auth-form">
        <h1>Welcome, {profile.fullName}</h1>
        <p>
          PAN: {profile.panMasked} · KYC: <strong>{profile.kycStatus}</strong>
        </p>
        {profile.kycStatus === "PENDING" && (
          <button className="btn" disabled={busy} onClick={handleKyc}>
            Verify KYC (simulated)
          </button>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <p>
          <Link to="/plans">Compare plans and get a quote</Link>
        </p>
      </section>
    );
  }

  return (
    <form className="card auth-form wide" onSubmit={handleSubmit}>
      <h1>Create your account</h1>
      <p className="muted">
        We need a few details to verify who you are before a policy can be
        issued.
      </p>
      <label>
        Full name (as on PAN)
        <input
          value={form.fullName}
          onChange={(e) => update({ fullName: e.target.value })}
          required
          minLength={2}
        />
      </label>
      <label>
        Date of birth (18 or older)
        <input
          type="date"
          value={form.dob}
          onChange={(e) => update({ dob: e.target.value })}
          required
        />
      </label>
      <label>
        Mobile (10 digits)
        <input
          value={form.mobile}
          onChange={(e) => update({ mobile: e.target.value })}
          required
          pattern="[6-9][0-9]{9}"
          inputMode="numeric"
        />
      </label>
      <label>
        Email
        <input
          type="email"
          value={form.email}
          onChange={(e) => update({ email: e.target.value })}
          required
        />
      </label>
      <label>
        PAN (5 letters, 4 digits, 1 letter)
        <input
          value={form.pan}
          onChange={(e) => update({ pan: e.target.value.toUpperCase() })}
          required
          pattern="[A-Z]{5}[0-9]{4}[A-Z]"
          maxLength={10}
        />
      </label>
      <label>
        PIN code (6 digits)
        <input
          value={form.pinCode}
          onChange={(e) => update({ pinCode: e.target.value })}
          required
          pattern="[0-9]{6}"
          inputMode="numeric"
        />
      </label>
      <label>
        Password (8+ characters: upper, lower, digit, symbol)
        <input
          type="password"
          value={form.password}
          onChange={(e) => update({ password: e.target.value })}
          required
          minLength={8}
          autoComplete="new-password"
        />
      </label>
      <label className="check">
        <input
          type="checkbox"
          checked={form.consent}
          onChange={(e) => update({ consent: e.target.checked })}
        />
        I accept the terms, the privacy policy and the KYC check
      </label>
      <p className="secure-note">
        PAN is stored encrypted and shown masked (ABCDE****F) everywhere in the
        application.
      </p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <button className="btn" disabled={busy || !form.consent}>
        {busy ? "Registering…" : "Create account"}
      </button>
      <p className="muted">
        Already registered? <Link to="/login">Login</Link>
      </p>
    </form>
  );
}
