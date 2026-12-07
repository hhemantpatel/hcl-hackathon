// Owner: Hemant. KYC portal (PS SS-A2, SS-A5): two simulated steps before a customer can pay.
//   1. Mobile OTP. The sandbox code is 123456 (no SMS is sent), like the payment sandbox tokens.
//   2. Identity: name as on PAN, date of birth and PAN must match the registration.
// The server does every check (backend/routers/auth.py); this page only shows the steps.
// ?returnTo=/pay?proposalId=7 sends the customer back to their payment when KYC is done.
import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { getMe, sendKycOtp, verifyKyc, verifyKycOtp } from "../api";
import type { Profile } from "../types";

export default function Kyc() {
  const [query] = useSearchParams();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [otpSentTo, setOtpSentTo] = useState<string | null>(null);
  const [otpNote, setOtpNote] = useState("");
  const [otp, setOtp] = useState("");
  const [fullName, setFullName] = useState("");
  const [dob, setDob] = useState("");
  const [pan, setPan] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getMe().then(setProfile).catch((err: Error) => setError(err.message));
  }, []);

  // One wrapper for the three buttons: busy flag on, clear the old error, show a new one.
  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function handleSendOtp() {
    return run(async () => {
      const sent = await sendKycOtp();
      setOtpSentTo(sent.sentTo);
      setOtpNote(sent.sandboxNote);
    });
  }

  function handleVerifyOtp(event: FormEvent) {
    event.preventDefault();
    return run(async () => setProfile(await verifyKycOtp(otp)));
  }

  function handleVerifyIdentity(event: FormEvent) {
    event.preventDefault();
    return run(async () => setProfile(await verifyKyc({ fullName, dob, pan })));
  }

  if (!profile) {
    return <p className={error ? "error" : "muted"}>{error || "Loading your KYC…"}</p>;
  }
  if (profile.kycStatus === null) {
    return <p className="card">KYC is only for customer accounts. Staff accounts have no KYC.</p>;
  }

  const returnTo = query.get("returnTo") ?? "";
  const safeReturn = returnTo.startsWith("/") && !returnTo.startsWith("//") ? returnTo : null;
  const verified = profile.kycStatus === "VERIFIED";

  return (
    <div className="kyc">
      <h1>KYC portal</h1>
      <p className="muted">
        We confirm who you are before we issue a policy. Your PAN is stored encrypted and is only
        ever shown masked.
      </p>

      {/* Status card: the badges the PS asks for (KYC Pending/Verified, mobile verified). */}
      <section className="card kyc-status">
        <div>
          <span className="muted">Name</span>
          <strong>{profile.fullName}</strong>
        </div>
        <div>
          <span className="muted">PAN</span>
          <strong>{profile.panMasked}</strong>
        </div>
        <div>
          <span className="muted">Mobile</span>
          <strong>
            {profile.mobile}{" "}
            {profile.mobileVerified && <span className="badge badge-ok">Verified</span>}
          </strong>
        </div>
        <div>
          <span className="muted">KYC</span>
          <span className={verified ? "badge badge-ok" : "badge badge-wait"}>
            {verified ? "Verified" : "Pending"}
          </span>
        </div>
      </section>

      {verified ? (
        <section className="card">
          <h2>Your KYC is complete</h2>
          <p>You can buy a policy now.</p>
          {safeReturn ? (
            <Link className="btn" to={safeReturn}>
              Continue to payment
            </Link>
          ) : (
            <Link className="btn" to="/plans">
              Compare plans
            </Link>
          )}
        </section>
      ) : (
        <div className="kyc-steps">
          <section className="card">
            <h2>Step 1 · Verify your mobile</h2>
            {profile.mobileVerified ? (
              <p>Done: your mobile number is verified.</p>
            ) : otpSentTo === null ? (
              <button className="btn" disabled={busy} onClick={handleSendOtp}>
                Send OTP to my mobile
              </button>
            ) : (
              <form onSubmit={handleVerifyOtp}>
                <p>
                  We sent a 6-digit code to {otpSentTo}. <span className="muted">{otpNote}</span>
                </p>
                <label>
                  OTP
                  <input value={otp} onChange={(e) => setOtp(e.target.value)} inputMode="numeric"
                    pattern="[0-9]{6}" maxLength={6} required autoComplete="one-time-code" />
                </label>
                <button className="btn" disabled={busy}>Verify OTP</button>
              </form>
            )}
          </section>

          <section className={profile.mobileVerified ? "card" : "card kyc-locked"}>
            <h2>Step 2 · Confirm your PAN details</h2>
            <p className="muted">Type them exactly as they appear on your PAN card.</p>
            <form onSubmit={handleVerifyIdentity}>
              <label>
                Name as on PAN
                <input value={fullName} onChange={(e) => setFullName(e.target.value)} required
                  disabled={!profile.mobileVerified} />
              </label>
              <label>
                Date of birth
                <input type="date" value={dob} onChange={(e) => setDob(e.target.value)} required
                  disabled={!profile.mobileVerified} />
              </label>
              <label>
                PAN
                <input value={pan} onChange={(e) => setPan(e.target.value.toUpperCase())} required
                  maxLength={10} placeholder="ABCDE1234F" disabled={!profile.mobileVerified} />
              </label>
              <button className="btn" disabled={busy || !profile.mobileVerified}>
                Verify my KYC
              </button>
            </form>
          </section>
        </div>
      )}

      {error && <p className="error" role="alert">{error}</p>}
    </div>
  );
}
