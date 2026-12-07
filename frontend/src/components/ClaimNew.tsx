import { useState } from 'react';
import { apiRequest } from '../api/client';
import { useAuth } from './auth';

export function ClaimNew({ onCreated }: { onCreated?: (claimId: string) => void }) {
  const { token } = useAuth();
  const [policyId, setPolicyId] = useState('');
  const [claimedAmount, setClaimedAmount] = useState('25000');
  const [description, setDescription] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      const res = await apiRequest<any>('/claims', {
        method: 'POST',
        body: JSON.stringify({ policyId, claimedAmount: Number(claimedAmount), description }),
      }, token);
      onCreated?.(res.claimId);
    } catch (err: any) {
      setError(err.message || 'Could not raise claim');
    }
  };

  return (
    <form onSubmit={handleSubmit} className="bg-white p-5 rounded-lg border space-y-3 max-w-md">
      <h2 className="font-bold text-lg">Raise a Claim</h2>
      {error && <div className="text-sm text-red-600 bg-red-50 p-2 rounded">{error}</div>}
      <input placeholder="Policy ID (UUID)" value={policyId} onChange={(e) => setPolicyId(e.target.value)} className="w-full border rounded px-3 py-2 text-sm" required />
      <input placeholder="Claimed Amount (INR)" type="number" value={claimedAmount} onChange={(e) => setClaimedAmount(e.target.value)} className="w-full border rounded px-3 py-2 text-sm" required />
      <textarea placeholder="Hospitalization / Claim Description" value={description} onChange={(e) => setDescription(e.target.value)} className="w-full border rounded p-2 text-sm" rows={3} required />
      <button type="submit" className="bg-indigo-600 text-white px-4 py-2 rounded text-sm font-medium">Submit Claim</button>
    </form>
  );
}
