import "highlight.js/styles/github-dark.css";
import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import { Link, useParams } from "react-router";
import rehypeHighlight from "rehype-highlight";
import remarkGfm from "remark-gfm";
import { getNote } from "../api/endpoints";
import ErrorMessage from "../components/ErrorMessage";
import LoadIndicator from "../components/LoadIndicator";
import { errorMessage } from "../utils/format";

function NotePage({ topic }) {
  const [note, setNote] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getNote(topic)
      .then(setNote)
      .catch((err) => setError(errorMessage(err, "Couldn't load this note.")));
  }, [topic]);

  if (error) {
    return (
      <div className="space-y-4">
        <ErrorMessage>{error}</ErrorMessage>
        <Link to="/notes" className="btn-secondary">All notes</Link>
      </div>
    );
  }
  if (!note) return <LoadIndicator />;

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <Link to="/notes" className="text-sm text-slate-500 hover:text-slate-700">← All notes</Link>
      {/* Raw HTML in notes is not rendered (react-markdown's default), so uploaded notes can't inject scripts. */}
      <article className="card prose prose-slate dark:prose-invert max-w-none prose-pre:bg-[#0d1117] prose-pre:text-[#e6edf3] prose-pre:ring-1 prose-pre:ring-slate-200 prose-code:before:content-none prose-code:after:content-none prose-headings:scroll-mt-20 prose-table:text-sm">
        <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]}>
          {note.content_md}
        </ReactMarkdown>
      </article>
    </div>
  );
}

export default function Note() {
  const { topic } = useParams();
  return <NotePage key={topic} topic={topic} />;
}
