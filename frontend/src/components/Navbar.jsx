import { useState } from "react";
import { Link, NavLink } from "react-router";
import { useAuth } from "../context/AuthContext";
import ThemeToggle from "./ThemeToggle";

const LINKS = [
  { to: "/dashboard", label: "Dashboard" },
  { to: "/stack", label: "My stack" },
  { to: "/resume", label: "Resume" },
  { to: "/job", label: "Job match" },
  { to: "/history", label: "History" },
  { to: "/analytics", label: "Analytics" },
  { to: "/notes", label: "Notes" },
];

function linkClass({ isActive }) {
  return `rounded-md px-2.5 py-2 text-sm font-medium ${
    isActive ? "bg-indigo-50 text-indigo-700 ring-1 ring-inset ring-indigo-200" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
  }`;
}

export default function Navbar() {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const initials = (user?.full_name || user?.email || "?")
    .split(/[\s@]/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join("");

  return (
    <header className="sticky top-0 z-20 border-b pt-[env(safe-area-inset-top)] print:hidden border-slate-200 bg-surface/70 backdrop-blur-xl">
      <nav className="mx-auto flex h-14 max-w-5xl items-center justify-between px-4 sm:px-6">
        <Link to="/dashboard" className="flex items-center gap-2 font-semibold text-slate-900">
          <span className="logo-mark h-7 w-7 text-xs">AI</span>
          Mock Interview
        </Link>

        <div className="hidden items-center gap-0.5 md:flex">
          {LINKS.map((l) => (
            <NavLink key={l.to} to={l.to} className={linkClass}>
              {l.label}
            </NavLink>
          ))}
          <ThemeToggle className="ml-1" />
          <NavLink
            to="/profile"
            aria-label="Profile"
            className="ml-1 grid h-8 w-8 place-items-center rounded-full bg-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-300"
          >
            {initials}
          </NavLink>
        </div>

        <div className="flex items-center gap-1 md:hidden">
        <ThemeToggle />
        <button
          type="button"
          className="rounded-md p-2 text-slate-600"
          aria-expanded={open}
          aria-label="Menu"
          onClick={() => setOpen((o) => !o)}
        >
          <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M3 5h14M3 10h14M3 15h14" />
          </svg>
        </button>
        </div>
      </nav>

      {open && (
        <div className="flex flex-col gap-1 border-t border-slate-200 px-4 py-2 md:hidden">
          {[...LINKS, { to: "/profile", label: "Profile" }].map((l) => (
            <NavLink key={l.to} to={l.to} className={linkClass} onClick={() => setOpen(false)}>
              {l.label}
            </NavLink>
          ))}
        </div>
      )}
    </header>
  );
}
