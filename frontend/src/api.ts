const API_BASE = "/api";

export function getToken(): string | null {
  return localStorage.getItem("secop_token");
}

export function setAuth(token: string, companyName: string, userName: string) {
  localStorage.setItem("secop_token", token);
  localStorage.setItem("secop_company", companyName);
  localStorage.setItem("secop_user", userName);
}

export function clearAuth() {
  localStorage.removeItem("secop_token");
  localStorage.removeItem("secop_company");
  localStorage.removeItem("secop_user");
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers || {});
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Error en la solicitud");
  }
  return res.json();
}
