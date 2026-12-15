import { tool } from "@openai/agents";
import type { RunContext } from "@openai/agents";
import type { RealtimeContextData } from "@openai/agents/realtime";
import { z } from "zod";

import { createFollowUpApi, extractApiErrorMessage } from "@/lib/api-client";
import {
  type ApplyMateToolContext,
  buildIdempotencyKey,
  extractToolContext,
} from "@/src/agent/context";

export const createFollowUpTool = tool({
  name: "create_follow_up",
  description:
    "Create a persistent follow-up task linked to an existing job application. Call ONLY after verifying the application ID and getting explicit user confirmation.",
  parameters: z.object({
    application_id: z.string().uuid().describe("UUID of the related application."),
    title: z.string().min(1).describe("Short action title for the follow-up task."),
    due_date: z.string().describe("Due date in YYYY-MM-DD format."),
    notes: z.string().nullable().describe("Optional follow-up notes, or null."),
  }),
  async execute(
    args,
    runContext?: RunContext<RealtimeContextData<ApplyMateToolContext>>
  ) {
    try {
      const ctx = extractToolContext(runContext);
      const idempotencyKey = buildIdempotencyKey("create-followup");
      const created = await createFollowUpApi(ctx.token, args, idempotencyKey);
      ctx.onMutation?.("create_follow_up");

      return {
        success: true,
        follow_up: {
          id: created.id,
          application_id: created.application_id,
          company_name: created.company_name,
          title: created.title,
          due_date: created.due_date,
          status: created.status,
        },
        message: "Follow-up task created successfully.",
      };
    } catch (error) {
      return {
        success: false,
        message: extractApiErrorMessage(error),
      };
    }
  },
});
