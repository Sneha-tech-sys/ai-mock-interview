import { useState } from "react";
import { useNavigate } from "react-router";
import { useAuth } from "../context/AuthContext";
import { formatDate } from "../utils/format";

export default function Profile() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);

  async function handleLogout() {
    setBusy(true);
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="mx-auto max-w-xl space-y-6">
      <h1 className="text-xl font-semibold sm:text-2xl text-slate-900">Profile</h1>
      <dl className="card divide-y divide-slate-100 p-0 text-sm">
        {[
          ["Name", user.full_name || "—"],
          ["Email", user.email],
          ["Plan", user.role === "admin" ? "Admin (no limits)" : "Free"],
          ["Member since", formatDate(user.created_at)],
        ].map(([k, v]) => (
          <div key={k} className="flex justify-between gap-4 px-5 py-3">
            <dt className="text-slate-500">{k}</dt>
            <dd className="font-medium text-slate-900">{v}</dd>
          </div>
        ))}
      </dl>
      {user.role !== "admin" && (
        <p className="text-sm text-slate-600">
          The free plan includes a daily number of scored answers and newly generated questions. Limits reset at midnight UTC.
          Questions from the existing bank never count towards the limit.
        </p>
      )}
      <button type="button" className="btn-secondary" onClick={handleLogout} disabled={busy}>
        {busy ? "Logging out…" : "Log out"}
      </button>
    </div>
  );
}
