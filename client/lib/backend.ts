/** Base URL of the internal backend API (never exposed publicly). */
export const backendUrl = () => (process.env.BACKEND_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");

/** Server-only credential for the restricted HTTPS gateway. Local Docker uses direct access. */
export function backendFetch(url: string | URL, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  const token = process.env.BACKEND_GATEWAY_TOKEN;
  if (process.env.VERCEL && (!token || new URL(url).protocol !== "https:")) {
    throw new Error("Vercel requires an authenticated HTTPS backend");
  }
  if (token) headers.set("authorization", `Bearer ${token}`);
  return fetch(url, { ...init, headers, redirect: "error" });
}
