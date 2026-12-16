import { Link } from "react-router";
import ThemeToggle from "../components/ThemeToggle";

export default function AuthShell({ title, subtitle, children, footer }) {
  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center px-4 py-12">
      <ThemeToggle className="absolute top-4 right-4" />
      <Link to="/" className="mb-8 flex items-center gap-2 font-semibold text-slate-900">
        <span className="logo-mark h-8 w-8 text-xs">AI</span>
        Mock Interview
      </Link>
      <div className="card w-full max-w-sm p-7">
        <h1 className="text-xl font-semibold text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-600">{subtitle}</p>}
        <div className="mt-6">{children}</div>
      </div>
      {footer && <p className="mt-6 text-sm text-slate-600">{footer}</p>}
    </div>
  );
}
