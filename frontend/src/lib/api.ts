/**
 * Typed fetch wrapper for the TechNova OS v1 FastAPI backend.
 *
 * All requests include credentials: 'include' so the httpOnly JWT cookie
 * is sent automatically. Never import Claude, Tavily, or psycopg2 here
 * — all data flows through the FastAPI backend (ADR-005 boundary rule).
 */
import type { ApiResponse } from "@/types";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<ApiResponse<T>> {
  const res = await fetch(`${BASE_URL}${path}`, {
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(options.headers ?? {}),
    },
    ...options,
  });

  if (res.status === 401) {
    // Redirect to login on auth failure (client-side only)
    if (typeof window !== "undefined") {
      window.location.href = "/login";
    }
    throw new ApiError("Unauthorized", 401);
  }

  const body = await res.json();

  if (!res.ok) {
    throw new ApiError(body?.error ?? `HTTP ${res.status}`, res.status);
  }

  return body as ApiResponse<T>;
}

export const api = {
  get: <T>(path: string) => request<T>(path),

  post: <T>(path: string, data?: unknown) =>
    request<T>(path, {
      method: "POST",
      body: data ? JSON.stringify(data) : undefined,
    }),

  patch: <T>(path: string, data?: unknown) =>
    request<T>(path, {
      method: "PATCH",
      body: data ? JSON.stringify(data) : undefined,
    }),

  del: <T>(path: string) =>
    request<T>(path, { method: "DELETE" }),

  download: async (path: string): Promise<Blob> => {
    const res = await fetch(`${BASE_URL}${path}`, { credentials: "include" });
    if (!res.ok) throw new ApiError(`Download failed: HTTP ${res.status}`, res.status);
    return res.blob();
  },
};

export { ApiError, BASE_URL };
