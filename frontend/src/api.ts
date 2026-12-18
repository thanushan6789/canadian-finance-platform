let csrf = "";
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json", ...(init.headers as Record<string, string>) };
  if (csrf) headers["X-CSRF-Token"] = csrf;
  const res = await fetch(path, { ...init, headers, credentials: "same-origin" });
  if (!res.ok) throw new Error((await res.json().catch(() => ({ detail: res.statusText }))).detail ?? res.statusText);
  return res.json() as Promise<T>;
}
export async function login(username: string, password: string) {
  const r = await api<{ csrf_token: string }>("/api/auth/login", { method: "POST", body: JSON.stringify({ username, password }) });
  csrf = r.csrf_token;
}
export const setup = (username: string, password: string) =>
  api("/api/auth/setup", { method: "POST", body: JSON.stringify({ username, password }) });
