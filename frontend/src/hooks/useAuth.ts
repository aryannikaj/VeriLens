import { useContext } from "react";
import { AuthContext } from "../context/AuthContext";
export function useAuth() {
  const auth = useContext(AuthContext);
  if (!auth) throw Error("Missing AuthProvider");
  return auth;
}
