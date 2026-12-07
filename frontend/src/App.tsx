// The page frame: a navigation bar on top and the URL -> page table below.
// One file per page lives in src/pages/ (the owner is named inside each file).
import { Link, Route, Routes } from "react-router-dom";
import Advisor from "./pages/Advisor";
import Ask from "./pages/Ask";
import Breakdown from "./pages/Breakdown";
import ClaimNew from "./pages/ClaimNew";
import ClaimTracker from "./pages/ClaimTracker";
import Compare from "./pages/Compare";
import Home from "./pages/Home";
import Login from "./pages/Login";
import MyPolicies from "./pages/MyPolicies";
import Pay from "./pages/Pay";
import Plans from "./pages/Plans";
import Proposal from "./pages/Proposal";
import Register from "./pages/Register";

export default function App() {
  return (
    <>
      <header className="nav">
        <Link to="/" className="brand">
          SecureShield
        </Link>
        <nav className="nav-links">
          <Link to="/">Home</Link>
          <Link to="/plans">Plans</Link>
          <Link to="/advisor">Advisor</Link>
          <Link to="/ask">Ask</Link>
          <Link to="/policies">My policies</Link>
          <Link to="/login">Login</Link>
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
    </>
  );
}
