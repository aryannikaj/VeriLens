import { request } from "./api";
import type { HealthResponse } from "../types/api";
export const health = (signal?: AbortSignal) =>
  request<HealthResponse>("/health", signal);
