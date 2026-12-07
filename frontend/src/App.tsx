// The page frame: a navigation bar on top and the URL -> page table below.
// One file per page lives in src/pages/ (the owner is named inside each file).
// NavLink = a Link that adds class "active" when its page is open (the green underline).
import { useState, type ReactNode } from "react";
import {
  Link,
  Navigate,
  NavLink,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router-dom";
import Alerts from "./Alerts";
import FloatingAdvisor from "./FloatingAdvisor";
import { clearToken, isLoggedIn, isStaff } from "./auth";
import Ask from "./pages/Ask";
import Breakdown from "./pages/Breakdown";
import ClaimNew from "./pages/ClaimNew";
import ClaimTracker from "./pages/ClaimTracker";
import Claims from "./pages/Claims";
import Compare from "./pages/Compare";
import Home from "./pages/Home";
import Kyc from "./pages/Kyc";
import Login from "./pages/Login";
import MyPolicies from "./pages/MyPolicies";
import Pay from "./pages/Pay";
import Plans from "./pages/Plans";
import Proposal from "./pages/Proposal";
import Register from "./pages/Register";
import StaffDesk from "./pages/StaffDesk";
import Agents from "./pages/Agents";

// Pages with personal data (policies, claims, Ask) need login. A visitor is sent to Login,
// and ?returnTo= brings them back to the page they wanted. The backend checks the token
// again on every request: this is for a friendly experience, the security is on the server.
function RequireLogin({ children }: { children: ReactNode }) {
  const location = useLocation();
  if (isLoggedIn()) return <>{children}</>;
  const returnTo = encodeURIComponent(location.pathname + location.search);
  return <Navigate to={`/login?returnTo=${returnTo}`} replace />;
}

export default function App() {
  // useLocation makes the frame draw again after every page change, so the
  // Login / Logout link always matches the token in localStorage.
  const location = useLocation();
  const navigate = useNavigate();
  // Phone menu: open only on the page where it was opened, so it closes by itself after a
  // link is clicked (the path changes) without any extra effect code.
  const [menuOpenOn, setMenuOpenOn] = useState<string | null>(null);
  const menuOpen = menuOpenOn === location.pathname;
  const loggedIn = isLoggedIn();
  const staff = loggedIn && isStaff();

  function logout() {
    clearToken();
    navigate("/login");
  }

  return (
    <>
      <div className="top-strip">
        <span>Health insurance marketplace</span>
        <span>Claims helpline 1800-000-0000 (sample)</span>
      </div>
      <header className="nav">
        <Link to="/" className="brand">
          <span className="logo">S</span> SecureShield
        </Link>
        {/* Shown only on narrow screens (CSS); wide screens always show the links. */}
        <button
          className="link-button menu-toggle"
          aria-expanded={menuOpen}
          aria-controls="main-menu"
          onClick={() => setMenuOpenOn(menuOpen ? null : location.pathname)}
        >
          {menuOpen ? "Close" : "Menu"}
        </button>
        <nav id="main-menu" className={menuOpen ? "nav-links open" : "nav-links"}>
          <NavLink to="/" end>
            Home
          </NavLink>
          <NavLink to="/plans">Plans</NavLink>
          <NavLink to="/ask">Ask SecureShield</NavLink>
          {staff ? (
            <>
              <NavLink to="/staff">Staff desk</NavLink>
              <NavLink to="/agents">AI agents</NavLink>
            </>
          ) : (
            <>
              <NavLink to="/policies">My policies</NavLink>
              <NavLink to="/claims">Claims</NavLink>
              {loggedIn && <NavLink to="/kyc">KYC</NavLink>}
            </>
          )}
          <span className="nav-right" />
          {!staff && <Alerts />}
          {loggedIn ? (
            <button className="link-button" onClick={logout}>
              Logout
            </button>
          ) : (
            <NavLink to="/login">Sign in / Register</NavLink>
          )}
        </nav>
      </header>

      <main className="container">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/plans" element={<Plans />} />
          <Route path="/compare" element={<Compare />} />
          <Route path="/breakdown" element={<Breakdown />} />
          <Route path="/register" element={<Register />} />
          <Route
            path="/kyc"
            element={
              <RequireLogin>
                <Kyc />
              </RequireLogin>
            }
          />
          <Route
            path="/staff"
            element={
              <RequireLogin>
                <StaffDesk />
              </RequireLogin>
            }
          />
          <Route
            path="/agents"
            element={
              <RequireLogin>
                <Agents />
              </RequireLogin>
            }
          />
          <Route path="/login" element={<Login />} />
          <Route
            path="/claims"
            element={
              <RequireLogin>
                <Claims />
              </RequireLogin>
            }
          />
          <Route
            path="/claims/new"
            element={
              <RequireLogin>
                <ClaimNew />
              </RequireLogin>
            }
          />
          <Route
            path="/claims/:id"
            element={
              <RequireLogin>
                <ClaimTracker />
              </RequireLogin>
            }
          />
          <Route path="/proposal" element={<Proposal />} />
          <Route path="/pay" element={<Pay />} />
          <Route
            path="/policies"
            element={
              <RequireLogin>
                <MyPolicies />
              </RequireLogin>
            }
          />
          <Route
            path="/advisor"
            element={<Navigate to="/?advisor=open" replace />}
          />
          <Route
            path="/ask"
            element={
              <RequireLogin>
                <Ask />
              </RequireLogin>
            }
          />
          <Route path="*" element={<p>Page not found.</p>} />
        </Routes>
      </main>
      <FloatingAdvisor />
      <footer className="site-footer">
        SecureShield is a hackathon demo: plans, insurers and prices are
        invented sample data.
      </footer>
    </>
  );
}
