export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

const TOKEN_KEY = "ai_examprep_token";
const REMEMBER_FLAG_KEY = "ai_examprep_remember";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY);
}

export function isRememberMeEnabled(): boolean {
  return localStorage.getItem(REMEMBER_FLAG_KEY) === "1";
}

export function setStoredToken(token: string | null, rememberMe?: boolean): void {
  if (!token) {
    localStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REMEMBER_FLAG_KEY);
    return;
  }

  const persist = rememberMe !== undefined ? rememberMe : isRememberMeEnabled();
  if (persist) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(REMEMBER_FLAG_KEY, "1");
    sessionStorage.removeItem(TOKEN_KEY);
  } else {
    sessionStorage.setItem(TOKEN_KEY, token);
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REMEMBER_FLAG_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let inflightRefresh: Promise<string | null> | null = null;

export async function tryRefreshAccessToken(): Promise<string | null> {
  if (inflightRefresh) return inflightRefresh;
  inflightRefresh = (async () => {
    try {
      const res = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: "POST",
        credentials: "include",
      });
      if (!res.ok) return null;
      const data = await res.json();
      if (data?.access_token) {
        setStoredToken(data.access_token, Boolean(data.remember_me));
        return data.access_token as string;
      }
      return null;
    } catch {
      return null;
    } finally {
      inflightRefresh = null;
    }
  })();
  return inflightRefresh;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  _retried = false
): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string>),
  };

  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
    credentials: "include",
  });

  // Automatically attempt silent refresh once on 401 for non-auth endpoints
  if (
    response.status === 401 &&
    !_retried &&
    !path.startsWith("/auth/login") &&
    !path.startsWith("/auth/refresh") &&
    !path.startsWith("/auth/register") &&
    !path.startsWith("/auth/logout")
  ) {
    const renewed = await tryRefreshAccessToken();
    if (renewed) {
      return apiRequest<T>(path, options, true);
    }
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      if (typeof data?.detail === "string") {
        detail = data.detail;
      } else if (data?.detail && typeof data.detail.message === "string") {
        detail = data.detail.message;
      } else if (typeof data?.message === "string") {
        detail = data.message;
      }
    } catch {
      // keep fallback
    }
    throw new ApiError(response.status, detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export async function fetchAuthorizedBlobUrl(apiPath: string): Promise<string> {
  const token = getStoredToken();
  const cleanUrl = apiPath.startsWith("http")
    ? apiPath
    : `${API_BASE_URL.replace(/\/api\/v1$/, "")}${apiPath}`;
  const res = await fetch(cleanUrl, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    credentials: "include",
  });
  if (!res.ok) throw new Error("Unable to load protected image preview.");
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}
