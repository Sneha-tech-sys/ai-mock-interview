import { Navigate, Outlet } from "react-router";
import { useAuth } from "../context/AuthContext";
import LoadIndicator from "./LoadIndicator";

/** Landing, login and signup: send signed-in users straight to the dashboard. */
export default function PublicOnlyRoute() {
  const { user, loading } = useAuth();
  if (loading) return <LoadIndicator fullPage />;
  if (user) return <Navigate to="/dashboard" replace />;
  return <Outlet />;
}
