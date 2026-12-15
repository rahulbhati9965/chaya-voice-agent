import { tool } from "@openai/agents";
import type { RunContext } from "@openai/agents";
import type { RealtimeContextData } from "@openai/agents/realtime";
import { z } from "zod";

import { extractApiErrorMessage, listFollowUpsApi } from "@/lib/api-client";
import { type ApplyMateToolContext, extractToolContext } from "@/src/agent/context";

export const listFollowUpsTool = tool({
  name: "list_follow_ups",
  description:
    "Retrieve upcoming, overdue, or completed follow-up tasks for the authenticated user.",
  parameters: z.object({
    status: z
      .enum(["pending", "completed", "cancelled"])
      .nullable()
      .describe("Filter by follow-up status, or null for all."),
    due_before: z
      .string()
      .nullable()
      .describe("Optional YYYY-MM-DD upper due date bound, or null."),
    limit: z.number().int().min(1).max(20).default(10),
  }),
  async execute(
    args,
    runContext?: RunContext<RealtimeContextData<ApplyMateToolContext>>
  ) {
    try {
      const ctx = extractToolContext(runContext);
      const data = await listFollowUpsApi(ctx.token, {
        status: args.status ?? undefined,
        due_before: args.due_before ?? undefined,
        limit: args.limit,
      });

      return {
        success: true,
        total: data.total,
        follow_ups: data.follow_ups.map((item) => ({
          id: item.id,
          application_id: item.application_id,
          company_name: item.company_name,
          role_title: item.role_title,
          title: item.title,
          due_date: item.due_date,
          status: item.status,
        })),
      };
    } catch (error) {
      return {
        success: false,
        message: extractApiErrorMessage(error),
      };
    }
  },
});
