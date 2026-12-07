// Where the FastAPI backend lives.
// import.meta.env.VITE_API_URL is read at build time from a .env file
// (e.g. VITE_API_URL=http://localhost:9000). If it is not set, we use :8001.
// Only variables starting with VITE_ are visible to browser code.
export const API_URL: string =
  import.meta.env.VITE_API_URL ?? "http://localhost:8001";
