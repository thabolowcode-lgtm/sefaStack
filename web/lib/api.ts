import { clearToken } from "./auth";
import { createClient } from "./supabase";

export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let sessionExpiredRedirected = false;

async function handleSessionExpired() {
  clearToken();
  try {
    await createClient().auth.signOut();
  } catch {
    // ignore: best-effort sign-out
  }
  if (
    typeof window !== "undefined" &&
    !sessionExpiredRedirected &&
    !window.location.pathname.startsWith("/login")
  ) {
    sessionExpiredRedirected = true;
    window.location.assign("/login?expired=1");
  }
}

export async function api<T>(path: string, options: RequestInit & { token?: string } = {}): Promise<T> {
  const { token, ...rest } = options;
  const headers: Record<string, string> = {
    ...(rest.headers as Record<string, string> | undefined),
  };
  if (token) headers["Authorization"] = "Bearer " + token;
  if (rest.body && !(rest.body instanceof FormData)) headers["Content-Type"] = "application/json";

  const res = await fetch(API_URL + path, { ...rest, headers });

  if (res.status === 401) {
    await handleSessionExpired();
    throw new ApiError(401, "Your session has expired. Please sign in again.");
  }

  if (!res.ok) {
    let detail = res.statusText;
    try {
      const j = await res.json();
      detail = j.detail || detail;
    } catch {
      // ignore
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as unknown as T;
  return (await res.json()) as T;
}

export function apiUpload<T>(path: string, file: File, token: string): Promise<T> {
  const fd = new FormData();
  fd.append("file", file);
  return api<T>(path, { method: "POST", token, body: fd });
}
