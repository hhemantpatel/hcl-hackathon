import { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { useAuth } from './auth';

export function ClaimTracker({ claimId }: { claimId: string }) {
  const { token } = useAuth();
  const [claim, setClaim] = useState<any>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!claimId || !token) return;
    apiRequest(`/claims/${claimId}`, {}, token)
      .then(setClaim)
      .catch((err) => setError(err.message));
  }, [claimId, token]);

  if (error) return <div className="text-sm text-red-600">{error}</div>;
  if (!claim) return <div className="text-sm text-slate-500">Loading claim tracker...</div>;

  return (
    <div className="bg-white p-5 rounded-lg border space-y-4">
      <h3 className="font-bold text-lg">Claim Tracker ({claim.status})</h3>
      <div className="grid grid-cols-4 gap-2 text-xs">
        {claim.tracker?.map((s: any) => (
          <div key={s.step} className={`p-2 rounded border ${s.completed ? 'bg-emerald-50 border-emerald-400' : 'bg-slate-50'}`}>
            <div className="font-semibold">{s.step}</div>
            <div className="text-slate-500">{s.completed ? 'Done' : 'Pending'}</div>
          </div>
        ))}
      </div>
      <div className="space-y-1 text-sm">
        <div className="font-semibold">Documents:</div>
        {claim.documents?.map((d: any) => (
          <div key={d.documentType} className="flex justify-between text-xs border-b py-1">
            <span>{d.documentType}</span>
            <span className={d.status === 'RECEIVED' ? 'text-emerald-600 font-semibold' : 'text-amber-600 font-semibold'}>{d.status}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
