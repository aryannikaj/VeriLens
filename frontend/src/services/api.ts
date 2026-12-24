import type { ApiError, ApiResponse } from "../types/api";
const base = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1"
).replace(/\/+$/, "");
let token: string | null = null;
let clear: (() => void) | undefined;
export function setSession(value: string | null, onInvalid?: () => void) {
  token = value;
  clear = onInvalid;
}
export class RequestError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly problem?: ApiError,
  ) {
    super(message);
  }
}
export async function request<T>(
  path: string,
  signal?: AbortSignal,
  body?: FormData | Record<string, string>,
  method?: string,
): Promise<ApiResponse<T>> {
  const multipart = body instanceof FormData;
  const current =
    path.startsWith("/auth/") && path !== "/auth/me" ? null : token;
  let response: Response;
  const detection = path.startsWith("/detect/");
  const deadline = AbortSignal.timeout(detection ? 180000 : 30000);
  const combined = signal ? AbortSignal.any([signal, deadline]) : deadline;
  let result: ApiResponse<T> | ApiError | null;
  try {
    response = await fetch(base + path, {
      signal: combined,
      method: method ?? (body ? "POST" : "GET"),
      headers: {
        ...(body && !multipart ? { "Content-Type": "application/json" } : {}),
        ...(current ? { Authorization: "Bearer " + current } : {}),
      },
      body: multipart ? body : JSON.stringify(body),
    });
    if (current && token === current && [401, 403].includes(response.status))
      clear?.();
    result = await response.json().catch((error) => {
      if (error instanceof SyntaxError) return null;
      throw error;
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    if (deadline.aborted)
      throw new RequestError(detection
        ? "Analysis timed out. Check history before retrying."
        : "Request timed out. Please try again.", 408);
    throw new RequestError("Cannot reach VeriLens. Check your connection.", 0);
  }
  if (!result || typeof result.success !== "boolean" || !result.request_id)
    throw new RequestError("Unexpected API response.", response.status);
  if (!result.success)
    throw new RequestError(result.message, response.status, result);
  if (!response.ok || !result.data)
    throw new RequestError("Invalid API response.", response.status);
  return result;
}
