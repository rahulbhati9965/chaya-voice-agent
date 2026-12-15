"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { SummaryCards } from "@/components/dashboard/SummaryCards";
import { AppShell } from "@/components/layout/AppShell";
import {
  extractApiErrorMessage,
  fetchDashboardSummary,
  listFollowUpsApi,
  searchApplicationsApi,
  type DashboardSummary,
  type FollowUpTask,
  type JobApplication,
} from "@/lib/api-client";
import { ApplicationStatusBadge } from "@/components/applications/StatusBadge";

function DashboardContent({ token }: { token: string }) {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [recentApps, setRecentApps] = useState<JobApplication[]>([]);
  const [pendingFollowUps, setPendingFollowUps] = useState<FollowUpTask[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumData, appsData, fuData] = await Promise.all([
        fetchDashboardSummary(token),
        searchApplicationsApi(token, { limit: 5 }),
        listFollowUpsApi(token, { status: "pending", limit: 5 }),
      ]);
      setSummary(sumData);
      setRecentApps(appsData.applications);
      setPendingFollowUps(fuData.follow_ups);
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (loading) {
    return <p className="text-sm text-slate-600">Loading dashboard metrics...</p>;
  }

  if (error) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Dashboard</h1>
          <p className="text-sm text-slate-600">
            Database-verified overview of your job search and follow-ups.
          </p>
        </div>
        <Link
          href="/voice"
          className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
        >
          Open Voice Assistant
        </Link>
      </div>

      {summary && <SummaryCards summary={summary} />}

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Recent Applications</h2>
            <Link href="/applications" className="text-xs font-medium text-indigo-600 hover:underline">
              View all
            </Link>
          </div>

          {recentApps.length === 0 ? (
            <p className="mt-4 text-sm text-slate-500">
              No applications saved yet. Tell ApplyMate about an application in Voice!
            </p>
          ) : (
            <ul className="mt-4 divide-y divide-slate-100">
              {recentApps.map((app) => (
                <li key={app.id} className="flex items-center justify-between py-3 text-sm">
                  <div>
                    <p className="font-medium text-slate-900">{app.company_name}</p>
                    <p className="text-xs text-slate-500">
                      {app.role_title} · {app.application_date}
                    </p>
                  </div>
                  <ApplicationStatusBadge status={app.status} />
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Pending Follow-ups</h2>
            <Link href="/follow-ups" className="text-xs font-medium text-indigo-600 hover:underline">
              View all
            </Link>
          </div>

          {pendingFollowUps.length === 0 ? (
            <p className="mt-4 text-sm text-slate-500">
              No pending follow-ups. Ask ApplyMate to remind you to follow up on an application.
            </p>
          ) : (
            <ul className="mt-4 divide-y divide-slate-100">
              {pendingFollowUps.map((task) => (
                <li key={task.id} className="flex items-center justify-between py-3 text-sm">
                  <div>
                    <p className="font-medium text-slate-900">{task.title}</p>
                    <p className="text-xs text-slate-500">
                      {task.company_name ?? "Application"} · Due {task.due_date}
                    </p>
                  </div>
                  <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700">
                    {task.due_date}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  return <AppShell>{({ token }) => <DashboardContent token={token} />}</AppShell>;
}
