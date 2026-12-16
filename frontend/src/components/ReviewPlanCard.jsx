import { useEffect, useState } from "react";
import { Link } from "react-router";
import { getReviewPlan } from "../api/endpoints";
import ScoreBadge from "./ScoreBadge";

function when(iso) {
  const days = Math.round((new Date(iso) - Date.now()) / 86_400_000);
  if (days <= 0) return "today";
  if (days === 1) return "tomorrow";
  return `in ${days} days`;
}

/** "Today's review": spaced-repetition topics due now, weakest first. Hidden until there's history. */
export default function ReviewPlanCard() {
  const [plan, setPlan] = useState(null);

  useEffect(() => {
    let cancelled = false;
    getReviewPlan()
      .then((p) => !cancelled && setPlan(p))
      .catch(() => {}); // optional card: the rest of the dashboard still works
    return () => {
      cancelled = true;
    };
  }, []);

  if (!plan || plan.topics_tracked === 0) return null;

  return (
    <section aria-labelledby="review-heading" className="card space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id="review-heading" className="text-lg font-semibold text-slate-900">Today's review</h2>
          <p className="text-sm text-slate-600">
            Topics come back just before you'd forget them: weak ones tomorrow, strong ones later.
          </p>
        </div>
        <div className="flex gap-2 text-xs">
          <span className="chip">{plan.streak_days ? `🔥 ${plan.streak_days}-day streak` : "Start a streak today"}</span>
          <span className="chip bg-emerald-50 text-emerald-800">{plan.mastered}/{plan.topics_tracked} mastered</span>
        </div>
      </div>

      {plan.due.length ? (
        <ul className="divide-y divide-slate-100">
          {plan.due.map((item) => (
            <li key={`${item.category}:${item.topic}`} className="flex items-center justify-between gap-3 py-2.5">
              <span className="min-w-0">
                <span className="block text-sm font-medium text-slate-900">
                  {item.topic} <span className="font-normal text-slate-500">· {item.category_name}</span>
                </span>
                <span className="block text-xs text-slate-500">{item.reason}</span>
              </span>
              <span className="flex shrink-0 items-center gap-3">
                <ScoreBadge score={item.last_score} />
                <Link
                  to={`/category/${item.category}?topic=${encodeURIComponent(item.topic)}`}
                  className="btn-secondary py-1.5 text-sm"
                >
                  Review
                </Link>
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-slate-600">
          ✓ Nothing due today.{plan.upcoming[0] && ` Next up: ${plan.upcoming[0].topic}, ${when(plan.upcoming[0].due_at)}.`}
        </p>
      )}
      {plan.due_count > plan.due.length && (
        <p className="text-xs text-slate-500">+{plan.due_count - plan.due.length} more due. Start with the ones above.</p>
      )}
    </section>
  );
}
