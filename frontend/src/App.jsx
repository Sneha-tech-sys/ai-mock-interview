import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router";
import LoadIndicator from "./components/LoadIndicator";
import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import PublicOnlyRoute from "./components/PublicOnlyRoute";
import AttemptDetail from "./pages/AttemptDetail";
import Category from "./pages/Category";
import Dashboard from "./pages/Dashboard";
import History from "./pages/History";
import JobMatch from "./pages/JobMatch";
import Landing from "./pages/Landing";
import Login from "./pages/Login";
import MockInterview from "./pages/MockInterview";
import MockReport from "./pages/MockReport";
import NotesList from "./pages/NotesList";
import NotFound from "./pages/NotFound";
import Profile from "./pages/Profile";
import Question from "./pages/Question";
import Resume from "./pages/Resume";
import Stack from "./pages/Stack";
import Signup from "./pages/Signup";

// Markdown + syntax highlighting is heavy; load it only when a note is opened.
const Note = lazy(() => import("./pages/Note"));
// Charts (recharts) are only needed on the analytics page.
const Analytics = lazy(() => import("./pages/Analytics"));

export default function App() {
  return (
    <Routes>
      <Route element={<PublicOnlyRoute />}>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<Signup />} />
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/category/:slug" element={<Category />} />
          <Route path="/question/:id" element={<Question />} />
          <Route path="/attempt/:id" element={<AttemptDetail />} />
          <Route path="/history" element={<History />} />
          <Route path="/stack" element={<Stack />} />
          <Route path="/resume" element={<Resume />} />
          <Route path="/job" element={<JobMatch />} />
          <Route path="/mock/:sessionId" element={<MockInterview />} />
          <Route path="/mock/:sessionId/report" element={<MockReport />} />
          <Route
            path="/analytics"
            element={
              <Suspense fallback={<LoadIndicator />}>
                <Analytics />
              </Suspense>
            }
          />
          <Route path="/notes" element={<NotesList />} />
          <Route
            path="/notes/:topic"
            element={
              <Suspense fallback={<LoadIndicator />}>
                <Note />
              </Suspense>
            }
          />
          <Route path="/profile" element={<Profile />} />
        </Route>
      </Route>

      <Route path="/home" element={<Navigate to="/dashboard" replace />} />
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
