import { scoreBand } from "../utils/format";

export default function ScoreBadge({ score, size = "sm" }) {
  if (score === null || score === undefined) return <span className="chip">Not scored</span>;
  const band = scoreBand(score);
  const sizing = size === "lg" ? "px-4 py-2 text-base" : "px-2.5 py-0.5 text-xs";
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full font-semibold ring-1 ring-inset ${band.className} ${sizing}`}>
      {score}/10 · {band.label}
    </span>
  );
}
