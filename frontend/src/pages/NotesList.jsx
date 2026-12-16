import { useEffect, useState } from "react";
import { Link } from "react-router";
import { listNotes } from "../api/endpoints";
import ErrorMessage from "../components/ErrorMessage";
import LoadIndicator from "../components/LoadIndicator";
import { errorMessage, formatDate } from "../utils/format";

export default function NotesList() {
  const [notes, setNotes] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    listNotes()
      .then(setNotes)
      .catch((err) => setError(errorMessage(err, "Couldn't load notes.")));
  }, []);

  if (error) return <ErrorMessage>{error}</ErrorMessage>;
  if (!notes) return <LoadIndicator />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold sm:text-2xl text-slate-900">Study notes</h1>
        <p className="mt-1 text-sm text-slate-600">Short revision notes for common interview topics.</p>
      </div>
      {notes.length === 0 ? (
        <p className="card text-sm text-slate-600">No notes yet.</p>
      ) : (
        <div className="stagger grid gap-3 sm:grid-cols-2 sm:gap-4">
          {notes.map((n) => (
            <Link key={n.topic} to={`/notes/${n.topic}`} className="card card-link hover:border-indigo-300 hover:shadow-md">
              <h2 className="font-semibold text-slate-900">{n.title}</h2>
              <p className="mt-1 text-xs text-slate-500">Updated {formatDate(n.updated_at)}</p>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
