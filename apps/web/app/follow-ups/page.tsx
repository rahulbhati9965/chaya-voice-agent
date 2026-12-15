"use client";

import { useCallback, useEffect, useState } from "react";

import { FollowUpStatusBadge } from "@/components/applications/StatusBadge";
import { AppShell } from "@/components/layout/AppShell";
import {
  extractApiErrorMessage,
  listFollowUpsApi,
  updateFollowUpApi,
  type FollowUpStatus,
  type FollowUpTask,
} from "@/lib/api-client";

function FollowUpsContent({ token }: { token: string }) {
  const [followUps, setFollowUps] = useState<FollowUpTask[]>([]);
  const [statusFilter, setStatusFilter] = useState<FollowUpStatus | "">("pending");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadFollowUps = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listFollowUpsApi(token, {
        status: statusFilter || undefined,
        limit: 50,
      });
      setFollowUps(res.follow_ups);
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [token, statusFilter]);

  useEffect(() => {
    void loadFollowUps();
  }, [loadFollowUps]);

  const handleComplete = async (id: string) => {
    try {
      await updateFollowUpApi(token, id, { status: "completed" });
      await loadFollowUps();
    } catch (err) {
      setError(extractApiErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Follow-up Tasks</h1>
          <p className="text-sm text-slate-600">
            Persistent reminders created during your voice conversations.
          </p>
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as FollowUpStatus | "")}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="pending">Pending</option>
          <option value="completed">Completed</option>
          <option value="cancelled">Cancelled</option>
          <option value="">All</option>
        </select>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-sm text-slate-600">Loading follow-up tasks...</p>
      ) : followUps.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          No follow-up tasks in this view.
        </div>
      ) : (
        <div className="space-y-3">
          {followUps.map((task) => (
            <div
              key={task.id}
              className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="font-semibold text-slate-900">{task.title}</h2>
                  <FollowUpStatusBadge status={task.status} />
                </div>
                <p className="mt-1 text-sm text-slate-600">
                  {task.company_name ?? "Application"}
                  {task.role_title ? ` · ${task.role_title}` : ""} · Due{" "}
                  <span className="font-medium">{task.due_date}</span>
                </p>
                {task.notes && <p className="mt-1 text-xs text-slate-500">{task.notes}</p>}
              </div>

              {task.status === "pending" && (
                <button
                  type="button"
                  onClick={() => handleComplete(task.id)}
                  className="rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                >
                  Complete
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function FollowUpsPage() {
  return <AppShell>{({ token }) => <FollowUpsContent token={token} />}</AppShell>;
}
