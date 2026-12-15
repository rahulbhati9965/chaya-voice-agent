import type { ApplicationStatus, FollowUpStatus } from "@/lib/api-client";
import { cn } from "@/lib/utils";

const APPLICATION_STATUS_STYLES: Record<ApplicationStatus, string> = {
  interested: "bg-slate-100 text-slate-700",
  applied: "bg-blue-50 text-blue-700",
  assessment: "bg-amber-50 text-amber-700",
  interview: "bg-indigo-50 text-indigo-700",
  offer: "bg-emerald-50 text-emerald-700",
  rejected: "bg-rose-50 text-rose-700",
  withdrawn: "bg-zinc-100 text-zinc-600",
};

const FOLLOW_UP_STATUS_STYLES: Record<FollowUpStatus, string> = {
  pending: "bg-amber-50 text-amber-700",
  completed: "bg-emerald-50 text-emerald-700",
  cancelled: "bg-slate-100 text-slate-600",
};

export function ApplicationStatusBadge({ status }: { status: ApplicationStatus }) {
  return (
    <span
      className={cn(
        "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium capitalize",
        APPLICATION_STATUS_STYLES[status] ?? "bg-slate-100 text-slate-700"
      )}
    >
      {status}
    </span>
  );
}

export function FollowUpStatusBadge({ status }: { status: FollowUpStatus }) {
  return (
    <span
      className={cn(
        "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium capitalize",
        FOLLOW_UP_STATUS_STYLES[status] ?? "bg-slate-100 text-slate-700"
      )}
    >
      {status}
    </span>
  );
}
