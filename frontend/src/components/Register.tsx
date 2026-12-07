import { useState } from 'react';
import { apiRequest } from '../api/client';
import { useAuth } from './auth';

export function Register({ onSuccess }: { onSuccess?: () => void }) {
  const { loginSuccess } = useAuth();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [mobile, setMobile] = useState('');
  const [password, setPassword] = useState('');
  const [pan, setPan] = useState('');
  const [dob, setDob] = useState('1995-01-01');
  const [pinCode, setPinCode] = useState('');
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      const res = await apiRequest<any>('/auth/register', {
        method: 'POST',
        body: JSON.stringify({ fullName, email, mobile, password, pan, dob, pinCode, consent }),
      });
      loginSuccess(res.token, res.email);
      onSuccess?.();
    } catch (err: any) {
      setError(err.message || 'Registration failed');
    }
  };

  return (
    <form onSubmit={handleSubmit} className="bg-white p-5 rounded-lg border space-y-3 max-w-md">
      <h2 className="font-bold text-lg">Customer Registration & KYC</h2>
      {error && <div className="text-sm text-red-600 bg-red-50 p-2 rounded">{error}</div>}
      <input placeholder="Full Name" value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full border rounded px-3 py-2 text-sm" required />
      <input placeholder="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="w-full border rounded px-3 py-2 text-sm" required />
      <input placeholder="10-digit Mobile" value={mobile} onChange={(e) => setMobile(e.target.value)} className="w-full border rounded px-3 py-2 text-sm" required />
      <input placeholder="Password (8+ chars, letters+digits)" type="password" value={password} onChange={(e) => setPassword(e.target.value)} className="w-full border rounded px-3 py-2 text-sm" required />
      <input placeholder="PAN (e.g. ABCDE1234F)" value={pan} onChange={(e) => setPan(e.target.value.toUpperCase())} className="w-full border rounded px-3 py-2 text-sm" required />
      <input type="date" value={dob} onChange={(e) => setDob(e.target.value)} className="w-full border rounded px-3 py-2 text-sm" required />
      <input placeholder="6-digit PIN" value={pinCode} onChange={(e) => setPinCode(e.target.value)} className="w-full border rounded px-3 py-2 text-sm" required />
      <label className="flex items-center gap-2 text-xs text-slate-600">
        <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
        I consent to synthetic KYC verification
      </label>
      <button type="submit" className="w-full bg-indigo-600 text-white py-2 rounded text-sm font-medium">Register</button>
    </form>
  );
}
