import { request } from "./api";
import type { User } from "./authService";
export type Theme = "light" | "dark" | "system";
export const profile = () => request<User>("/auth/me");
export const rename = (full_name: string) =>
  request<User>("/users/me", undefined, { full_name }, "PATCH");
export const changePassword = (
  current_password: string,
  new_password: string,
) =>
  request("/users/me/password", undefined, { current_password, new_password });
export const preferences = (theme?: Theme) =>
  request<{ theme: Theme }>(
    "/preferences",
    undefined,
    theme ? { theme } : undefined,
    theme ? "PATCH" : "GET",
  );
