import type { DashboardSummary } from "@/lib/api-client";

export function SummaryCards({
  summary,
  compact = false,
}: {
  summary: DashboardSummary;
  compact?: boolean;
}) {
  const cards = compact
    ? [
        { label: "Total Applications", value: summary.total_applications },
        { label: "Awaiting Response", value: summary.applied },
        { label: "Interviews", value: summary.interview },
        { label: "Upcoming Follow-ups", value: summary.upcoming_follow_ups },
      ]
    : [
        { label: "Total Applications", value: summary.total_applications },
        { label: "Awaiting Response (Applied)", value: summary.applied },
        { label: "Assessments", value: summary.assessment },
        { label: "Interviews", value: summary.interview },
        { label: "Offers", value: summary.offer },
        { label: "Rejections", value: summary.rejected },
        { label: "Upcoming Follow-ups", value: summary.upcoming_follow_ups },
        { label: "Overdue Follow-ups", value: summary.overdue_follow_ups },
      ];

  return (
    <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
      {cards.map((card) => (
        <div
          key={card.label}
          className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
        >
          <p className="text-xs font-medium text-slate-500">{card.label}</p>
          <p className="mt-2 text-2xl font-bold text-slate-900">{card.value}</p>
        </div>
      ))}
    </div>
  );
}
