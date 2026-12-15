import Link from "next/link";
import { checkBackendHealth } from "@/lib/api-client";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  let healthText = "Checking backend...";
  let isHealthy = false;

  try {
    const health = await checkBackendHealth();
    isHealthy = health.status === "ok";
    healthText = `API ${health.status} · Database ${health.database} (${health.environment})`;
  } catch {
    healthText = "Backend API unreachable — start FastAPI on port 8000";
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col justify-center px-6 py-16">
      <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <span className="inline-flex items-center rounded-full bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700">
          Phase 1 Foundation
        </span>
        <h1 className="mt-4 text-3xl font-bold tracking-tight text-slate-900">
          ApplyMate
        </h1>
        <p className="mt-2 text-slate-600">
          Voice-first multilingual AI assistant for managing job applications,
          interview stages, and follow-up tasks.
        </p>

        <div className="mt-6 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm">
          <div className="flex items-center gap-2 font-medium text-slate-800">
            <span
              className={`h-2.5 w-2.5 rounded-full ${
                isHealthy ? "bg-emerald-500" : "bg-amber-500"
              }`}
            />
            <span>System Health</span>
          </div>
          <p className="mt-1 text-slate-600">{healthText}</p>
        </div>

        <nav className="mt-8 flex flex-wrap gap-3 text-sm font-medium">
          <Link
            href="/voice"
            className="rounded-lg bg-slate-900 px-4 py-2 text-white hover:bg-slate-800"
          >
            Voice Assistant
          </Link>
          <Link
            href="/dashboard"
            className="rounded-lg border border-slate-300 px-4 py-2 text-slate-700 hover:bg-slate-50"
          >
            Dashboard
          </Link>
          <Link
            href="/applications"
            className="rounded-lg border border-slate-300 px-4 py-2 text-slate-700 hover:bg-slate-50"
          >
            Applications
          </Link>
          <Link
            href="/follow-ups"
            className="rounded-lg border border-slate-300 px-4 py-2 text-slate-700 hover:bg-slate-50"
          >
            Follow-ups
          </Link>
          <Link
            href="/login"
            className="rounded-lg border border-slate-300 px-4 py-2 text-slate-700 hover:bg-slate-50"
          >
            Sign In
          </Link>
        </nav>
      </div>
    </main>
  );
}
