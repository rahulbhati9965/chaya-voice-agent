"use client";

import { useCallback, useEffect, useState } from "react";

import { SummaryCards } from "@/components/dashboard/SummaryCards";
import { AppShell } from "@/components/layout/AppShell";
import { VoiceAssistantPanel } from "@/components/voice/VoiceAssistantPanel";
import {
  fetchDashboardSummary,
  type DashboardSummary,
} from "@/lib/api-client";

function VoiceWorkspace({ token }: { token: string }) {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [lastSyncedTool, setLastSyncedTool] = useState<string | null>(null);

  const loadSummary = useCallback(async () => {
    try {
      const data = await fetchDashboardSummary(token);
      setSummary(data);
    } catch {
      // Non-fatal in side summary
    }
  }, [token]);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  const handleMutation = useCallback(
    (toolName: string) => {
      setLastSyncedTool(toolName);
      void loadSummary();
    },
    [loadSummary]
  );

  return (
    <div className="space-y-8">
      <VoiceAssistantPanel onDataMutated={handleMutation} />

      {summary && (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-800">
              Live Database Snapshot
            </h2>
            {lastSyncedTool && (
              <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700">
                Synced after {lastSyncedTool}
              </span>
            )}
          </div>
          <SummaryCards summary={summary} compact />
        </section>
      )}
    </div>
  );
}

export default function VoicePage() {
  return <AppShell>{({ token }) => <VoiceWorkspace token={token} />}</AppShell>;
}
