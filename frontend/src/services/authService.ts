import { request } from "./api";
export interface User {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  created_at: string;
}
export interface Session {
  access_token: string;
  expires_in: number;
  user: User;
}
export const registerAccount = (
  full_name: string,
  email: string,
  password: string,
) => request<User>("/auth/register", undefined, { full_name, email, password });
export const signIn = (email: string, password: string) =>
  request<Session>("/auth/login", undefined, { email, password });
