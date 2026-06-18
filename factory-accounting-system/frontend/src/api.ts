export const API_BASE = import.meta.env.VITE_API_BASE || "";

export type AnyRecord = Record<string, any>;

function authHeaders(): Record<string, string> {
  const token = localStorage.getItem("soy_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...authHeaders(),
    ...((options?.headers as Record<string, string> | undefined) || {})
  };
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${url}`, {
      ...options,
      headers
    });
  } catch {
    throw new Error("后端服务未连接，请先启动后端或检查云服务器接口地址。");
  }

  if (!response.ok) {
    let errorMessage = response.status === 401 ? "登录已过期，请重新登录。" : "请求失败";
    try {
      const body = await response.json();
      errorMessage = body.detail || errorMessage;
    } catch {
      errorMessage = response.statusText || errorMessage;
    }
    if (response.status === 401) {
      localStorage.removeItem("soy_token");
      localStorage.removeItem("soy_user");
      window.dispatchEvent(new CustomEvent("soy:auth-expired"));
    }
    throw new Error(errorMessage);
  }
  return response.json();
}

export const api = {
  list: (endpoint: string, search = "") =>
    request<{ items: AnyRecord[]; total: number }>(`${endpoint}${search ? `?search=${encodeURIComponent(search)}` : ""}`),
  get: <T>(endpoint: string) => request<T>(endpoint),
  login: (username: string, password: string) =>
    request<{ token: string; user: AnyRecord }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password })
    }),
  logout: () => request<{ ok: boolean }>("/api/auth/logout", { method: "POST" }),
  create: (endpoint: string, body: AnyRecord) =>
    request<AnyRecord>(endpoint, { method: "POST", body: JSON.stringify(body) }),
  update: (endpoint: string, id: number, body: AnyRecord) =>
    request<AnyRecord>(`${endpoint}/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  remove: (endpoint: string, id: number) => request<{ ok: boolean }>(`${endpoint}/${id}`, { method: "DELETE" }),
  setStatus: (endpoint: string, id: number, status: string, reason = "") =>
    request<AnyRecord>(`${endpoint}/${id}/status`, { method: "PUT", body: JSON.stringify({ status, reason }) }),
  changePassword: (old_password: string, new_password: string) =>
    request<{ user: AnyRecord }>("/api/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ old_password, new_password })
    }),
  exportUrl: (module: string) => {
    const token = localStorage.getItem("soy_token");
    return `/api/export/${module}${token ? `?token=${encodeURIComponent(token)}` : ""}`;
  },
  upload: async (file: File, module: string) => {
    const form = new FormData();
    form.append("file", file);
    let response: Response;
    try {
      response = await fetch(`/api/uploads?module=${module}`, { method: "POST", headers: authHeaders(), body: form });
    } catch {
      throw new Error("后端服务未连接，图片上传失败。");
    }
    if (!response.ok) {
      if (response.status === 401) {
        localStorage.removeItem("soy_token");
        localStorage.removeItem("soy_user");
        window.dispatchEvent(new CustomEvent("soy:auth-expired"));
        throw new Error("登录已过期，请重新登录。");
      }
      throw new Error("上传失败");
    }
    return response.json();
  }
};

export const money = (value: number | string | undefined) =>
  `¥${Number(value || 0).toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export const tons = (value: number | string | undefined) =>
  `${Number(value || 0).toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 4 })} 吨`;
