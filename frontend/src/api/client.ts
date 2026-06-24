const TOKEN_KEY = "kb_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(t: string) {
  localStorage.setItem(TOKEN_KEY, t);
}
export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

async function request(path: string, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  const tok = getToken();
  if (tok) headers.set("Authorization", `Bearer ${tok}`);
  const res = await fetch(path, { ...init, headers });
  if (res.status === 401) {
    clearToken();
    window.location.href = "/login";
    throw new Error("未登录");
  }
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export const api = {
  login: (code: string) => fetch(`/api/auth/login?code=${code}`).then((r) => r.json()),
  search: (q: string) => request(`/api/search?q=${encodeURIComponent(q)}`),
  listFolders: () => request(`/api/admin/folders`),
  addFolder: (token: string, name: string) =>
    request(`/api/admin/folders`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ feishu_folder_token: token, name }) }),
};
