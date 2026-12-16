import { Outlet } from "react-router";
import BottomNav from "./BottomNav";
import Navbar from "./Navbar";

export default function Layout() {
  return (
    <div className="min-h-screen">
      <Navbar />
      {/* Extra bottom padding on phones so content clears the tab bar. */}
      <main className="mx-auto max-w-5xl px-4 pt-6 pb-28 sm:px-6 md:py-8">
        <Outlet />
      </main>
      <BottomNav />
    </div>
  );
}
