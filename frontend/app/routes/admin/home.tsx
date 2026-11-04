import { Navigate } from "react-router";

/** A12 Dashboard home arrives in M5. Until then, go straight to the only section. */
export default function AdminHome() {
  return <Navigate to="/admin/branding" replace />;
}
