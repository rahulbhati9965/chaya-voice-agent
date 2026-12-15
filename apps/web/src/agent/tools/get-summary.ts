import { tool } from "@openai/agents";
import type { RunContext } from "@openai/agents";
import type { RealtimeContextData } from "@openai/agents/realtime";
import { z } from "zod";

import { extractApiErrorMessage, fetchDashboardSummary } from "@/lib/api-client";
import { type ApplyMateToolContext, extractToolContext } from "@/src/agent/context";

export const getApplicationSummaryTool = tool({
  name: "get_application_summary",
  description:
    "Retrieve database-calculated counts of the user's job applications across all statuses and upcoming/overdue follow-up tasks.",
  parameters: z.object({}),
  async execute(
    _args,
    runContext?: RunContext<RealtimeContextData<ApplyMateToolContext>>
  ) {
    try {
      const ctx = extractToolContext(runContext);
      const summary = await fetchDashboardSummary(ctx.token);
      return {
        success: true,
        ...summary,
      };
    } catch (error) {
      return {
        success: false,
        message: extractApiErrorMessage(error),
      };
    }
  },
});
