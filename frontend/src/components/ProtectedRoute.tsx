import { Navigate } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import AppLayout from "../layouts/AppLayout";
export default function ProtectedRoute() {
  const { user, isLoading } = useAuth();
  if (isLoading) return <p role="status">Signing in…</p>;
  return user ? <AppLayout key={user.id} /> : <Navigate to="/login" replace />;
}
