// Login token storage. Login/Register screens use these functions.
//
// The token (a JWT) is kept in localStorage so the user stays logged in after a
// page refresh. Trade-off: JavaScript on the page can read localStorage, so an
// XSS bug could steal the token. Acceptable for a hackathon demo.
const TOKEN_KEY = "token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function saveToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export function isLoggedIn(): boolean {
  return getToken() !== null;
}
