import { useAuth } from './auth';

export function NavBar({ onNavigate }: { onNavigate: (tab: string) => void }) {
  const { email, logout } = useAuth();

  return (
    <header className="bg-indigo-700 text-white px-6 py-4 flex items-center justify-between shadow">
      <div>
        <h1 className="text-xl font-bold">SecureShield Health Insurance</h1>
        <p className="text-xs text-indigo-200">HCLTech AI Commerce Hackathon • Synthetic Data Only</p>
      </div>
      <div className="flex items-center gap-3 text-sm">
        {email ? (
          <>
            <span>{email}</span>
            <button onClick={logout} className="bg-indigo-900 px-3 py-1 rounded hover:bg-indigo-800">
              Logout
            </button>
          </>
        ) : (
          <button onClick={() => onNavigate('login')} className="bg-white text-indigo-700 px-3 py-1 rounded font-medium">
            Login
          </button>
        )}
      </div>
    </header>
  );
}
