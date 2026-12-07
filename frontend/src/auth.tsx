// Login token storage. Login/Register screens use these functions.
//
// The token (a JWT) is kept in localStorage so the user stays logged in after a
// page refresh. Trade-off: JavaScript on the page can read localStorage, so an
// XSS bug could steal the token. Acceptable for a hackathon demo.
const TOKEN_KEY = "token";
// The role (CUSTOMER, UNDERWRITER, ...) only decides which menu links to show. It is NOT
// security: every staff route on the server checks the role from the database (403 otherwise).
const ROLE_KEY = "role";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function saveToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(ROLE_KEY);
}

export function saveRole(role: string): void {
  localStorage.setItem(ROLE_KEY, role);
}

export function isStaff(): boolean {
  const role = localStorage.getItem(ROLE_KEY);
  return role !== null && role !== "CUSTOMER";
}

export function isLoggedIn(): boolean {
  return getToken() !== null;
}
