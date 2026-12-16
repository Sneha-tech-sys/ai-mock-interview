import { Outlet, useLocation } from "react-router";
import BottomNav from "./BottomNav";
import Navbar from "./Navbar";

export default function Layout() {
  const { pathname } = useLocation();
  return (
    <div className="min-h-screen">
      <Navbar />
      {/* Extra bottom padding on phones so content clears the tab bar. */}
      <main className="mx-auto max-w-5xl px-4 pt-5 pb-28 sm:px-6 md:py-8">
        {/* Keyed by path so each page fades in when you navigate. */}
        <div key={pathname} className="page-enter">
          <Outlet />
        </div>
      </main>
      <BottomNav />
    </div>
  );
}
