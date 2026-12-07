import { useEffect, useState } from 'react';
import { apiRequest } from './api/client';
import { AuthProvider, useAuth } from './components/auth';
import { NavBar } from './components/NavBar';
import { Register } from './components/Register';
import { Login } from './components/Login';
import { ClaimNew } from './components/ClaimNew';
import { ClaimTracker } from './components/ClaimTracker';

type Tab = 'plans' | 'advisor' | 'rag' | 'auth' | 'policies';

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
  sumInsured: string;
  basePremium: string;
  ageLoading: string;
  familyLoading: string;
  riderTotal: string;
  subtotal: string;
  gstAmount: string;
  totalAnnualPremium: string;
  currency: string;
}

const TIER_BADGE: Record<string, string> = {
  SILVER: 'bg-slate-100 text-slate-700 border-slate-300',
  GOLD: 'bg-amber-50 text-amber-800 border-amber-300',
  PLATINUM: 'bg-indigo-50 text-indigo-800 border-indigo-300',
};

function SecureShieldApp() {
  const { token, returnTo, setReturnTo } = useAuth();
  const [tab, setTab] = useState<Tab>('plans');
  const [plans, setPlans] = useState<Plan[]>([]);
  const [selectedPlanId, setSelectedPlanId] = useState<string>('');
  const [age, setAge] = useState<number>(32);
  const [familyCount, setFamilyCount] = useState<number>(2);
  const [sumInsured, setSumInsured] = useState<number>(500000);
  const [rating, setRating] = useState<RatingBreakdown | null>(null);
  const [statusMsg, setStatusMsg] = useState<string>('');

  // Profile (/api/auth/me)
  const [profile, setProfile] = useState<any>(null);

  // AI-A Advisor
  const [advisorQuery, setAdvisorQuery] = useState('Need a family health plan for 3 members with zero co-pay');
  const [advisorResult, setAdvisorResult] = useState<any>(null);

  // AI-B RAG
  const [ragQuestion, setRagQuestion] = useState('What is the waiting period and co-pay?');
  const [ragVersion, setRagVersion] = useState('v1.0');
  const [ragResult, setRagResult] = useState<any>(null);

  // My Policies & Claims
  const [policies, setPolicies] = useState<any[]>([]);
  const [claims, setClaims] = useState<any[]>([]);
  const [activeClaimId, setActiveClaimId] = useState<string>('');

  useEffect(() => {
    apiRequest<Plan[]>('/plans')
      .then((data) => {
        setPlans(data);
        if (data.length > 0) setSelectedPlanId(data[0].id);
      })
      .catch((err) => setStatusMsg(`Could not load plans: ${err.message}`));
  }, []);

  useEffect(() => {
    if (!token) {
      setProfile(null);
      setPolicies([]);
      setClaims([]);
      return;
    }
    apiRequest('/auth/me', {}, token).then(setProfile).catch(() => setProfile(null));
  }, [token]);

  const loadPoliciesAndClaims = async () => {
    if (!token) return;
    try {
      const [pRes, cRes] = await Promise.all([
        apiRequest<any[]>('/policies', {}, token),
        apiRequest<any[]>('/claims', {}, token),
      ]);
      setPolicies(pRes);
      setClaims(cRes);
      if (cRes.length > 0 && !activeClaimId) {
        setActiveClaimId(cRes[0].id);
      }
      setStatusMsg('');
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  };

  const handleTabChange = (next: Tab) => {
    if (next === 'policies' && !token) {
      setReturnTo('policies');
      setTab('auth');
      return;
    }
    setTab(next);
    if (next === 'policies') loadPoliciesAndClaims();
  };

  const handleAuthSuccess = () => {
    if (returnTo === 'policies') {
      setReturnTo(null);
      setTab('policies');
      loadPoliciesAndClaims();
    } else {
      setTab('plans');
    }
  };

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

  const handleAdvisor = async () => {
    try {
      const res = await apiRequest('/ai/advisor/recommend', {
        method: 'POST',
        body: JSON.stringify({ query: advisorQuery, applicantAge: age, familyMembersCount: familyCount, desiredSumInsured: sumInsured }),
      }, token);
      setAdvisorResult(res);
      setStatusMsg('');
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
      setStatusMsg('');
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <NavBar onNavigate={() => handleTabChange('auth')} />

      <nav className="bg-white border-b border-slate-200 px-6 flex flex-wrap items-center justify-between gap-4 shadow-xs">
        <div className="flex gap-6">
          {([
            ['plans', 'Plans & Rating'],
            ['advisor', 'AI-A Plan Advisor'],
            ['rag', 'AI-B Policy RAG'],
            ['policies', 'My Policies & Claims'],
            ['auth', token ? 'Profile & KYC' : 'Login / Register'],
          ] as [Tab, string][]).map(([key, label]) => (
            <button
              key={key}
              onClick={() => handleTabChange(key)}
              className={`py-3.5 text-sm font-medium border-b-2 transition ${
                tab === key
                  ? 'border-indigo-600 text-indigo-700'
                  : 'border-transparent text-slate-600 hover:text-slate-900'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
        {profile && (
          <div className="flex items-center gap-2 text-xs py-2">
            <span className="px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-medium">
              KYC {profile.kycStatus} • {profile.panMasked || 'N/A'}
            </span>
          </div>
        )}
      </nav>

      <main className="max-w-6xl mx-auto p-6 space-y-6">
        {statusMsg && (
          <div className="bg-amber-50 border border-amber-300 text-amber-900 px-4 py-2.5 rounded-lg text-sm">
            {statusMsg}
          </div>
        )}

        {tab === 'plans' && (
          <div className="space-y-6">
            <div className="grid md:grid-cols-3 gap-5">
              {plans.map((p) => {
                const selected = selectedPlanId === p.id;
                return (
                  <div
                    key={p.id}
                    onClick={() => setSelectedPlanId(p.id)}
                    className={`p-5 rounded-xl border bg-white cursor-pointer transition shadow-xs hover:shadow-md ${
                      selected ? 'border-indigo-600 ring-2 ring-indigo-100' : 'border-slate-200'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className={`text-xs font-semibold px-2.5 py-0.5 rounded-full border ${TIER_BADGE[p.tier] || 'bg-slate-100'}`}>
                        {p.tier}
                      </span>
                      <span className="text-xs text-slate-400">{p.latestWordingVersion}</span>
                    </div>
                    <h2 className="font-bold text-lg mt-3 text-slate-900">{p.name}</h2>
                    <div className="text-2xl font-extrabold text-indigo-700 mt-2">
                      ₹{p.basePremium.toLocaleString()} <span className="text-xs font-normal text-slate-500">/ yr base</span>
                    </div>
                    <div className="mt-4 pt-3 border-t border-slate-100 space-y-1 text-xs text-slate-600">
                      <div>Co-pay: <strong>{p.coPayPercent}%</strong> • Waiting: <strong>{p.waitingPeriodDays} days</strong></div>
                      <div>Room: <strong>{p.roomRentLimit}</strong></div>
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-5">
              <div>
                <h3 className="font-bold text-lg text-slate-900">Deterministic Rating Calculator</h3>
                <p className="text-xs text-slate-500">Exact Decimal calculation (base + age loading + family loading + 18% GST)</p>
              </div>
              <div className="grid md:grid-cols-3 gap-4">
                <label className="text-sm font-medium text-slate-700">
                  Applicant Age
                  <input type="number" value={age} onChange={(e) => setAge(Number(e.target.value))} className="mt-1 w-full border border-slate-300 rounded-lg px-3 py-2 text-sm" />
                </label>
                <label className="text-sm font-medium text-slate-700">
                  Family Members
                  <input type="number" value={familyCount} onChange={(e) => setFamilyCount(Number(e.target.value))} className="mt-1 w-full border border-slate-300 rounded-lg px-3 py-2 text-sm" />
                </label>
                <label className="text-sm font-medium text-slate-700">
                  Sum Insured (INR)
                  <input type="number" step="100000" value={sumInsured} onChange={(e) => setSumInsured(Number(e.target.value))} className="mt-1 w-full border border-slate-300 rounded-lg px-3 py-2 text-sm" />
                </label>
              </div>
              <button onClick={handleCalculate} className="bg-indigo-600 text-white px-5 py-2.5 rounded-lg hover:bg-indigo-700 text-sm font-semibold shadow-xs">
                Calculate Premium
              </button>
              {rating && (
                <div className="bg-indigo-50/60 p-5 rounded-xl border border-indigo-200 text-sm grid sm:grid-cols-2 md:grid-cols-4 gap-3">
                  <div><span className="text-slate-500 block text-xs">Base Premium</span><strong>₹{rating.basePremium}</strong></div>
                  <div><span className="text-slate-500 block text-xs">Age Loading</span><strong>₹{rating.ageLoading}</strong></div>
                  <div><span className="text-slate-500 block text-xs">Family Loading</span><strong>₹{rating.familyLoading}</strong></div>
                  <div><span className="text-slate-500 block text-xs">GST (18%)</span><strong>₹{rating.gstAmount}</strong></div>
                  <div className="sm:col-span-2 md:col-span-4 text-base font-bold text-indigo-800 pt-3 border-t border-indigo-200 flex justify-between">
                    <span>Total Annual Premium ({rating.planName})</span>
                    <span>₹{rating.totalAnnualPremium} {rating.currency}</span>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {tab === 'advisor' && (
          <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-5">
            <div>
              <h2 className="font-bold text-lg">AI-A Intelligent Plan Advisor</h2>
              <p className="text-xs text-slate-500">Describe your family needs — premiums are always computed by the deterministic rating engine.</p>
            </div>
            <textarea
              value={advisorQuery}
              onChange={(e) => setAdvisorQuery(e.target.value)}
              rows={3}
              className="w-full border border-slate-300 rounded-lg p-3 text-sm"
            />
            <button onClick={handleAdvisor} className="bg-indigo-600 text-white px-5 py-2 rounded-lg text-sm font-semibold hover:bg-indigo-700">
              Get Recommendations
            </button>
            {advisorResult && (
              <div className="grid md:grid-cols-3 gap-4 pt-2">
                {advisorResult.recommendations?.map((rec: any) => (
                  <div key={rec.planId} className="p-4 rounded-xl border border-slate-200 bg-slate-50 space-y-2">
                    <span className="text-xs font-semibold text-indigo-600">{rec.tier}</span>
                    <h4 className="font-bold text-slate-900">{rec.planName}</h4>
                    <div className="text-lg font-extrabold text-indigo-700">₹{rec.totalAnnualPremium} / yr</div>
                    <div className="text-xs text-slate-500">Sum Insured: ₹{rec.sumInsured}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {tab === 'rag' && (
          <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-5">
            <div>
              <h2 className="font-bold text-lg">AI-B Version-Aware Policy RAG Assistant</h2>
              <p className="text-xs text-slate-500">Answers are strictly grounded in approved policy wordings.</p>
            </div>
            <div className="flex flex-wrap gap-3">
              <input value={ragQuestion} onChange={(e) => setRagQuestion(e.target.value)} className="flex-1 min-w-60 border border-slate-300 rounded-lg px-3 py-2 text-sm" />
              <input value={ragVersion} onChange={(e) => setRagVersion(e.target.value)} className="w-28 border border-slate-300 rounded-lg px-3 py-2 text-sm" placeholder="v1.0" />
              <button onClick={handleRag} className="bg-indigo-600 text-white px-5 py-2 rounded-lg text-sm font-semibold hover:bg-indigo-700">
                Ask Policy
              </button>
            </div>
            {ragResult && (
              <div className="bg-slate-50 p-4 rounded-xl border border-slate-200 space-y-3 text-sm">
                <div className="flex items-center gap-2">
                  <span className={`text-xs px-2 py-0.5 rounded-full font-semibold ${ragResult.grounded ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'}`}>
                    {ragResult.grounded ? 'Grounded Answer' : 'Guardrail Refusal'}
                  </span>
                  <span className="text-xs text-slate-500">Wording: {ragResult.wordingVersion}</span>
                </div>
                <p className="text-slate-800">{ragResult.answer}</p>
              </div>
            )}
          </div>
        )}

        {tab === 'auth' && (
          <div className="space-y-6">
            {profile && (
              <div className="bg-white p-5 rounded-xl border border-emerald-200 shadow-xs flex flex-wrap items-center justify-between gap-4">
                <div>
                  <div className="text-xs text-emerald-700 font-semibold uppercase">Verified Customer Profile</div>
                  <div className="text-lg font-bold">{profile.name} ({profile.email})</div>
                  <div className="text-xs text-slate-600 mt-1">PAN: {profile.panMasked} • Age: {profile.age ?? 'N/A'} • Role: {profile.role}</div>
                </div>
                <span className="px-3 py-1 rounded-full bg-emerald-100 text-emerald-800 text-xs font-bold">{profile.kycStatus}</span>
              </div>
            )}
            <div className="grid md:grid-cols-2 gap-6">
              <Login onSuccess={handleAuthSuccess} />
              <Register onSuccess={handleAuthSuccess} />
            </div>
          </div>
        )}

        {tab === 'policies' && (
          <div className="space-y-6">
            <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-bold text-lg">My Issued Policies</h2>
                <button onClick={loadPoliciesAndClaims} className="text-xs text-indigo-600 font-semibold hover:underline">Refresh</button>
              </div>
              {policies.length === 0 ? (
                <p className="text-sm text-slate-500">No active policies found for your account yet.</p>
              ) : (
                <div className="grid md:grid-cols-2 gap-4">
                  {policies.map((pol) => (
                    <div key={pol.id} className="p-4 rounded-xl border border-slate-200 bg-slate-50 space-y-1 text-sm">
                      <div className="flex justify-between items-center">
                        <span className="font-bold text-indigo-700">{pol.policyNumber}</span>
                        <span className="text-xs px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-semibold">{pol.status}</span>
                      </div>
                      <div className="font-semibold">{pol.planName} ({pol.wordingVersion})</div>
                      <div className="text-xs text-slate-600">Sum Insured: ₹{pol.sumInsured.toLocaleString()} • Premium: ₹{pol.annualPremium.toLocaleString()}</div>
                      <div className="text-xs text-slate-500">Valid: {pol.startDate} → {pol.endDate}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="grid md:grid-cols-2 gap-6 items-start">
              <ClaimNew onCreated={(id) => { setActiveClaimId(id); loadPoliciesAndClaims(); }} />
              <div className="space-y-4">
                {claims.length > 0 && (
                  <div className="bg-white p-4 rounded-xl border border-slate-200 space-y-2">
                    <div className="font-bold text-sm">My Claims</div>
                    <div className="flex flex-wrap gap-2">
                      {claims.map((c) => (
                        <button
                          key={c.id}
                          onClick={() => setActiveClaimId(c.id)}
                          className={`text-xs px-3 py-1.5 rounded-lg border ${
                            activeClaimId === c.id ? 'bg-indigo-600 text-white border-indigo-600' : 'bg-slate-50 text-slate-700'
                          }`}
                        >
                          ₹{c.claimedAmount} ({c.status})
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {activeClaimId && <ClaimTracker claimId={activeClaimId} />}
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

export function App() {
  return (
    <AuthProvider>
      <SecureShieldApp />
    </AuthProvider>
  );
}

export default App;
