"use client";

import { useCallback, useEffect, useState } from "react";

import { ApplicationStatusBadge } from "@/components/applications/StatusBadge";
import { AppShell } from "@/components/layout/AppShell";
import {
  extractApiErrorMessage,
  fetchApplicationEventsApi,
  searchApplicationsApi,
  updateApplicationApi,
  type ApplicationEvent,
  type ApplicationStatus,
  type JobApplication,
} from "@/lib/api-client";

const ALL_STATUSES: ApplicationStatus[] = [
  "interested",
  "applied",
  "assessment",
  "interview",
  "offer",
  "rejected",
  "withdrawn",
];

function ApplicationsContent({ token }: { token: string }) {
  const [applications, setApplications] = useState<JobApplication[]>([]);
  const [total, setTotal] = useState(0);
  const [companyFilter, setCompanyFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedEvents, setSelectedEvents] = useState<{
    company: string;
    events: ApplicationEvent[];
  } | null>(null);

  const loadApplications = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await searchApplicationsApi(token, {
        company_name: companyFilter || undefined,
        status: statusFilter || undefined,
        limit: 50,
      });
      setApplications(res.applications);
      setTotal(res.total);
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [token, companyFilter, statusFilter]);

  useEffect(() => {
    void loadApplications();
  }, [loadApplications]);

  const handleStatusChange = async (appId: string, newStatus: ApplicationStatus) => {
    try {
      await updateApplicationApi(token, appId, { status: newStatus });
      await loadApplications();
    } catch (err) {
      setError(extractApiErrorMessage(err));
    }
  };

  const handleViewHistory = async (app: JobApplication) => {
    try {
      const events = await fetchApplicationEventsApi(token, app.id);
      setSelectedEvents({ company: `${app.company_name} — ${app.role_title}`, events });
    } catch (err) {
      setError(extractApiErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Applications ({total})</h1>
          <p className="text-sm text-slate-600">
            Filter, review status history, and manage your saved applications.
          </p>
        </div>
      </div>

      <div className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <input
          type="text"
          value={companyFilter}
          onChange={(e) => setCompanyFilter(e.target.value)}
          placeholder="Search by company..."
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm sm:w-64"
        />

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="">All statuses</option>
          {ALL_STATUSES.map((st) => (
            <option key={st} value={st}>
              {st}
            </option>
          ))}
        </select>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-sm text-slate-600">Loading applications...</p>
      ) : applications.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          No matching job applications found.
        </div>
      ) : (
        <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
          <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Company</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Applied</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Source</th>
                <th className="px-4 py-3">Salary</th>
                <th className="px-4 py-3">History</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {applications.map((app) => (
                <tr key={app.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-slate-900">{app.company_name}</td>
                  <td className="px-4 py-3 text-slate-700">{app.role_title}</td>
                  <td className="px-4 py-3 text-slate-600">{app.application_date}</td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <ApplicationStatusBadge status={app.status} />
                      <select
                        aria-label={`Change status for ${app.company_name}`}
                        value={app.status}
                        onChange={(e) =>
                          handleStatusChange(app.id, e.target.value as ApplicationStatus)
                        }
                        className="rounded border border-slate-200 bg-white px-1.5 py-0.5 text-xs text-slate-600"
                      >
                        {ALL_STATUSES.map((st) => (
                          <option key={st} value={st}>
                            {st}
                          </option>
                        ))}
                      </select>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-600">{app.source ?? "—"}</td>
                  <td className="px-4 py-3 text-slate-600">
                    {app.salary_amount
                      ? `${app.salary_currency ?? ""} ${app.salary_amount}${
                          app.salary_period ? ` / ${app.salary_period}` : ""
                        }`
                      : "—"}
                  </td>
                  <td className="px-4 py-3">
                    <button
                      type="button"
                      onClick={() => handleViewHistory(app)}
                      className="text-xs font-medium text-indigo-600 hover:underline"
                    >
                      Events
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {selectedEvents && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">
              History: {selectedEvents.company}
            </h2>
            <button
              type="button"
              onClick={() => setSelectedEvents(null)}
              className="text-xs text-slate-500 hover:text-slate-800"
            >
              Close
            </button>
          </div>
          <ul className="mt-4 space-y-2 text-sm">
            {selectedEvents.events.map((ev) => (
              <li key={ev.id} className="rounded-lg bg-slate-50 px-3 py-2">
                <span className="font-medium capitalize text-slate-800">
                  {ev.event_type.replaceAll("_", " ")}
                </span>
                {ev.old_value && ev.new_value && (
                  <span className="text-slate-600">
                    {" "}
                    ({ev.old_value} → {ev.new_value})
                  </span>
                )}
                {ev.description && <p className="text-xs text-slate-500">{ev.description}</p>}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

export default function ApplicationsPage() {
  return <AppShell>{({ token }) => <ApplicationsContent token={token} />}</AppShell>;
}
