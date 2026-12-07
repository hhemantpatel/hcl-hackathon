// The page frame: a navigation bar on top and the URL -> page table below.
// One file per page lives in src/pages/ (the owner is named inside each file).
// NavLink = a Link that adds class "active" when its page is open (the green underline).
import {
  Link,
  NavLink,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { clearToken, isLoggedIn } from "./auth";
import Advisor from "./pages/Advisor";
import Ask from "./pages/Ask";
import Breakdown from "./pages/Breakdown";
import ClaimNew from "./pages/ClaimNew";
import ClaimTracker from "./pages/ClaimTracker";
import Claims from "./pages/Claims";
import Compare from "./pages/Compare";
import Home from "./pages/Home";
import Login from "./pages/Login";
import MyPolicies from "./pages/MyPolicies";
import Pay from "./pages/Pay";
import Plans from "./pages/Plans";
import Proposal from "./pages/Proposal";
import Register from "./pages/Register";

export default function App() {
  // useLocation makes the frame draw again after every page change, so the
  // Login / Logout link always matches the token in localStorage.
  useLocation();
  const navigate = useNavigate();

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
        <nav className="nav-links">
          <NavLink to="/" end>
            Home
          </NavLink>
          <NavLink to="/plans">Plans</NavLink>
          <NavLink to="/advisor">Plan advisor</NavLink>
          <NavLink to="/ask">Ask SecureShield</NavLink>
          <NavLink to="/policies">My policies</NavLink>
          <NavLink to="/claims">Claims</NavLink>
          {isLoggedIn() ? (
            <button className="link-button nav-right" onClick={logout}>
              Logout
            </button>
          ) : (
            <NavLink to="/login" className="nav-right">
              Sign in / Register
            </NavLink>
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
          <Route path="/login" element={<Login />} />
          <Route path="/claims" element={<Claims />} />
          <Route path="/claims/new" element={<ClaimNew />} />
          <Route path="/claims/:id" element={<ClaimTracker />} />
          <Route path="/proposal" element={<Proposal />} />
          <Route path="/pay" element={<Pay />} />
          <Route path="/policies" element={<MyPolicies />} />
          <Route path="/advisor" element={<Advisor />} />
          <Route path="/ask" element={<Ask />} />
          <Route path="*" element={<p>Page not found.</p>} />
        </Routes>
      </main>
      <footer className="site-footer">
        SecureShield is a hackathon demo: plans, insurers and prices are
        invented sample data.
      </footer>
    </>
  );
}
