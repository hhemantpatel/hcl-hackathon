import { useState } from 'react';
import { apiRequest } from '../api/client';
import { useAuth } from './auth';

export function Login({ onSuccess }: { onSuccess?: () => void }) {
  const { loginSuccess } = useAuth();
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      const res = await apiRequest<any>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ identifier, password }),
      });
      loginSuccess(res.token, res.email);
      onSuccess?.();
    } catch (err: any) {
      setError(err.message || 'Invalid email/mobile or password');
    }
  };

  return (
    <form onSubmit={handleSubmit} className="bg-white p-5 rounded-lg border space-y-3 max-w-md">
      <h2 className="font-bold text-lg">Login</h2>
      {error && <div className="text-sm text-red-600 bg-red-50 p-2 rounded">{error}</div>}
      <input placeholder="Email or Mobile" value={identifier} onChange={(e) => setIdentifier(e.target.value)} className="w-full border rounded px-3 py-2 text-sm" required />
      <input placeholder="Password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} className="w-full border rounded px-3 py-2 text-sm" required />
      <button type="submit" className="w-full bg-slate-800 text-white py-2 rounded text-sm font-medium">Login</button>
    </form>
  );
}
