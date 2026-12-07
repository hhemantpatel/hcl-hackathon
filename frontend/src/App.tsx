import { useEffect, useState } from 'react';
import { apiRequest } from './api/client';

type Tab = 'plans' | 'advisor' | 'rag' | 'journey' | 'policies';

interface Plan {
  id: string;
  code: string;
  name: string;
  tier: string;
  basePremium: number;
  minSumInsured: number;
  maxSumInsured: number;
  waitingPeriodDays: number;
  coPayPercent: number;
  roomRentLimit: string;
  latestWordingVersion: string;
}

interface RatingBreakdown {
  planId: string;
  planName: string;
  sumInsured: number;
  basePremium: number;
  ageLoading: number;
  familyLoading: number;
  riderTotal: number;
  subtotal: number;
  gstAmount: number;
  totalAnnualPremium: number;
  currency: string;
}

export function App() {
  const [tab, setTab] = useState<Tab>('plans');
  const [token, setToken] = useState<string | null>(localStorage.getItem('ss_token'));
  const [userEmail, setUserEmail] = useState<string | null>(localStorage.getItem('ss_email'));
  const [plans, setPlans] = useState<Plan[]>([]);
  const [selectedPlanId, setSelectedPlanId] = useState<string>('');
  const [age, setAge] = useState<number>(32);
  const [familyCount, setFamilyCount] = useState<number>(2);
  const [sumInsured, setSumInsured] = useState<number>(500000);
  const [rating, setRating] = useState<RatingBreakdown | null>(null);
  const [statusMsg, setStatusMsg] = useState<string>('');

  // Auth & KYC
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [kycDoc, setKycDoc] = useState('ABCDE1234F');

  // AI-A Advisor
  const [advisorQuery, setAdvisorQuery] = useState('Need a family health plan for 3 members with zero co-pay');
  const [advisorResult, setAdvisorResult] = useState<any>(null);

  // AI-B RAG
  const [ragQuestion, setRagQuestion] = useState('What is the waiting period and co-pay?');
  const [ragVersion, setRagVersion] = useState('v1.0');
  const [ragResult, setRagResult] = useState<any>(null);

  // Policies & Claims
  const [policies, setPolicies] = useState<any[]>([]);

  useEffect(() => {
    apiRequest<Plan[]>('/plans')
      .then((data) => {
        setPlans(data);
        if (data.length > 0) setSelectedPlanId(data[0].id);
      })
      .catch((err) => setStatusMsg(`Could not load plans: ${err.message}`));
  }, []);

  const handleCalculate = async () => {
    if (!selectedPlanId) return;
    try {
      const res = await apiRequest<RatingBreakdown>('/rating/calculate', {
        method: 'POST',
        body: JSON.stringify({
          planId: selectedPlanId,
          sumInsured,
          primaryApplicantAge: age,
          familyMembersCount: familyCount,
          includeMaternityRider: false,
          includeCriticalIllnessRider: false,
        }),
      });
      setRating(res);
      setStatusMsg('');
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  };

  const handleRegister = async () => {
    try {
      const res = await apiRequest<any>('/auth/register', {
        method: 'POST',
        body: JSON.stringify({ email, password, fullName }),
      });
      localStorage.setItem('ss_token', res.token);
      localStorage.setItem('ss_email', res.email);
      setToken(res.token);
      setUserEmail(res.email);
      setStatusMsg('Registered & logged in!');
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  };

  const handleLogin = async () => {
    try {
      const res = await apiRequest<any>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      });
      localStorage.setItem('ss_token', res.token);
      localStorage.setItem('ss_email', res.email);
      setToken(res.token);
      setUserEmail(res.email);
      setStatusMsg('Logged in!');
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  };

  const handleKyc = async () => {
    try {
      await apiRequest('/kyc/verify', {
        method: 'POST',
        body: JSON.stringify({ documentType: 'PAN', documentNumber: kycDoc }),
      }, token);
      setStatusMsg('KYC verified!');
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  };

  const handleAdvisor = async () => {
    try {
      const res = await apiRequest('/ai/advisor/recommend', {
        method: 'POST',
        body: JSON.stringify({ query: advisorQuery, applicantAge: age, familyMembersCount: familyCount, desiredSumInsured: sumInsured }),
      }, token);
      setAdvisorResult(res);
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  };

  const handleRag = async () => {
    try {
      const res = await apiRequest('/ai/rag/ask', {
        method: 'POST',
        body: JSON.stringify({ question: ragQuestion, wordingVersion: ragVersion }),
      }, token);
      setRagResult(res);
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  };

  const loadPolicies = async () => {
    if (!token) return;
    try {
      const res = await apiRequest<any[]>('/policies', {}, token);
      setPolicies(res);
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="bg-indigo-700 text-white px-6 py-4 flex items-center justify-between shadow">
        <div>
          <h1 className="text-xl font-bold">SecureShield Health Insurance Marketplace</h1>
          <p className="text-xs text-indigo-200">HCLTech AI Commerce Hackathon • Synthetic Data Only</p>
        </div>
        <div className="text-sm">
          {userEmail ? (
            <div className="flex items-center gap-3">
              <span>Signed in: {userEmail}</span>
              <button
                onClick={() => { localStorage.clear(); setToken(null); setUserEmail(null); }}
                className="bg-indigo-900 px-3 py-1 rounded hover:bg-indigo-800"
              >
                Logout
              </button>
            </div>
          ) : (
            <span className="text-indigo-200">Not signed in</span>
          )}
        </div>
      </header>

      <nav className="bg-white border-b px-6 flex gap-4">
        {([
          ['plans', 'Plans & Rating'],
          ['advisor', 'AI-A Plan Advisor'],
          ['rag', 'AI-B Policy RAG'],
          ['journey', 'Auth & KYC'],
          ['policies', 'My Policies'],
        ] as [Tab, string][]).map(([key, label]) => (
          <button
            key={key}
            onClick={() => { setTab(key); if (key === 'policies') loadPolicies(); }}
            className={`py-3 px-2 text-sm font-medium border-b-2 ${
              tab === key ? 'border-indigo-600 text-indigo-600' : 'border-transparent text-slate-600 hover:text-slate-900'
            }`}
          >
            {label}
          </button>
        ))}
      </nav>

      <main className="max-w-5xl mx-auto p-6 space-y-6">
        {statusMsg && (
          <div className="bg-amber-50 border border-amber-300 text-amber-900 px-4 py-2 rounded text-sm">
            {statusMsg}
          </div>
        )}

        {tab === 'plans' && (
          <div className="space-y-6">
            <div className="grid md:grid-cols-3 gap-4">
              {plans.map((p) => (
                <div
                  key={p.id}
                  onClick={() => setSelectedPlanId(p.id)}
                  className={`p-4 rounded-lg border bg-white cursor-pointer transition ${
                    selectedPlanId === p.id ? 'border-indigo-600 ring-2 ring-indigo-200' : 'border-slate-200'
                  }`}
                >
                  <div className="text-xs font-semibold text-indigo-600">{p.tier} • {p.latestWordingVersion}</div>
                  <h2 className="font-bold text-lg mt-1">{p.name}</h2>
                  <p className="text-sm text-slate-600 mt-2">Base: ₹{p.basePremium} / yr</p>
                  <p className="text-xs text-slate-500 mt-1">Co-pay: {p.coPayPercent}% • Wait: {p.waitingPeriodDays}d</p>
                  <p className="text-xs text-slate-500">Room: {p.roomRentLimit}</p>
                </div>
              ))}
            </div>

            <div className="bg-white p-5 rounded-lg border border-slate-200 space-y-4">
              <h3 className="font-semibold text-lg">Deterministic BigDecimal Rating Calculator</h3>
              <div className="grid md:grid-cols-3 gap-4">
                <label className="text-sm">
                  Applicant Age
                  <input type="number" value={age} onChange={(e) => setAge(Number(e.target.value))} className="mt-1 w-full border rounded px-3 py-2" />
                </label>
                <label className="text-sm">
                  Family Members
                  <input type="number" value={familyCount} onChange={(e) => setFamilyCount(Number(e.target.value))} className="mt-1 w-full border rounded px-3 py-2" />
                </label>
                <label className="text-sm">
                  Sum Insured (INR)
                  <input type="number" step="100000" value={sumInsured} onChange={(e) => setSumInsured(Number(e.target.value))} className="mt-1 w-full border rounded px-3 py-2" />
                </label>
              </div>
              <button onClick={handleCalculate} className="bg-indigo-600 text-white px-4 py-2 rounded hover:bg-indigo-700 text-sm font-medium">
                Calculate Premium
              </button>
              {rating && (
                <div className="bg-slate-50 p-4 rounded border text-sm grid grid-cols-2 gap-2">
                  <div>Base Premium: <strong>₹{rating.basePremium}</strong></div>
                  <div>Age Loading: <strong>₹{rating.ageLoading}</strong></div>
                  <div>Family Loading: <strong>₹{rating.familyLoading}</strong></div>
                  <div>GST (18%): <strong>₹{rating.gstAmount}</strong></div>
                  <div className="col-span-2 text-base font-bold text-indigo-700 pt-2 border-t">
                    Total Annual Premium: ₹{rating.totalAnnualPremium} {rating.currency}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {tab === 'advisor' && (
          <div className="bg-white p-5 rounded-lg border space-y-4">
            <h2 className="font-bold text-lg">AI-A Intelligent Plan Advisor</h2>
            <textarea
              value={advisorQuery}
              onChange={(e) => setAdvisorQuery(e.target.value)}
              rows={3}
              className="w-full border rounded p-3 text-sm"
            />
            <button onClick={handleAdvisor} className="bg-indigo-600 text-white px-4 py-2 rounded text-sm font-medium">
              Ask Advisor
            </button>
            {advisorResult && (
              <pre className="bg-slate-900 text-slate-100 p-4 rounded text-xs overflow-auto">
                {JSON.stringify(advisorResult, null, 2)}
              </pre>
            )}
          </div>
        )}

        {tab === 'rag' && (
          <div className="bg-white p-5 rounded-lg border space-y-4">
            <h2 className="font-bold text-lg">AI-B Version-Aware Policy RAG Assistant</h2>
            <div className="flex gap-3">
              <input value={ragQuestion} onChange={(e) => setRagQuestion(e.target.value)} className="flex-1 border rounded px-3 py-2 text-sm" />
              <input value={ragVersion} onChange={(e) => setRagVersion(e.target.value)} className="w-28 border rounded px-3 py-2 text-sm" placeholder="v1.0" />
              <button onClick={handleRag} className="bg-indigo-600 text-white px-4 py-2 rounded text-sm font-medium">
                Ask RAG
              </button>
            </div>
            {ragResult && (
              <div className="bg-slate-50 p-4 rounded border space-y-2 text-sm">
                <p><strong>Answer:</strong> {ragResult.answer}</p>
                <p className="text-xs text-slate-500">Grounded: {String(ragResult.grounded)} • Version: {ragResult.wordingVersion}</p>
              </div>
            )}
          </div>
        )}

        {tab === 'journey' && (
          <div className="grid md:grid-cols-2 gap-6">
            <div className="bg-white p-5 rounded-lg border space-y-3">
              <h2 className="font-bold text-lg">Register / Login</h2>
              <input placeholder="Full Name (for register)" value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full border rounded px-3 py-2 text-sm" />
              <input placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} className="w-full border rounded px-3 py-2 text-sm" />
              <input type="password" placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} className="w-full border rounded px-3 py-2 text-sm" />
              <div className="flex gap-2">
                <button onClick={handleRegister} className="bg-indigo-600 text-white px-4 py-2 rounded text-sm">Register</button>
                <button onClick={handleLogin} className="bg-slate-800 text-white px-4 py-2 rounded text-sm">Login</button>
              </div>
            </div>
            <div className="bg-white p-5 rounded-lg border space-y-3">
              <h2 className="font-bold text-lg">Synthetic KYC Verification</h2>
              <input placeholder="PAN / Synthetic ID" value={kycDoc} onChange={(e) => setKycDoc(e.target.value)} className="w-full border rounded px-3 py-2 text-sm" />
              <button onClick={handleKyc} disabled={!token} className="bg-emerald-600 disabled:opacity-50 text-white px-4 py-2 rounded text-sm">
                Verify KYC
              </button>
            </div>
          </div>
        )}

        {tab === 'policies' && (
          <div className="bg-white p-5 rounded-lg border space-y-4">
            <h2 className="font-bold text-lg">My Issued Policies</h2>
            {!token ? (
              <p className="text-sm text-slate-500">Please sign in under Auth & KYC to view policies.</p>
            ) : policies.length === 0 ? (
              <p className="text-sm text-slate-500">No policies issued yet.</p>
            ) : (
              <pre className="bg-slate-900 text-slate-100 p-4 rounded text-xs overflow-auto">
                {JSON.stringify(policies, null, 2)}
              </pre>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
