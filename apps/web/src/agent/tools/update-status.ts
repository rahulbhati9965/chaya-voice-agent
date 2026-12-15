import { tool } from "@openai/agents";
import type { RunContext } from "@openai/agents";
import type { RealtimeContextData } from "@openai/agents/realtime";
import { z } from "zod";

import { extractApiErrorMessage, updateApplicationApi } from "@/lib/api-client";
import {
  type ApplyMateToolContext,
  buildIdempotencyKey,
  extractToolContext,
} from "@/src/agent/context";

export const updateApplicationStatusTool = tool({
  name: "update_application_status",
  description:
    "Update the status of an existing job application and record an audit history entry. Call ONLY after finding the application ID and getting explicit user confirmation.",
  parameters: z.object({
    application_id: z.string().uuid().describe("UUID of the application to update."),
    new_status: z.enum([
      "interested",
      "applied",
      "assessment",
      "interview",
      "offer",
      "rejected",
      "withdrawn",
    ]),
    status_note: z
      .string()
      .nullable()
      .describe("Short reason or context for the status change, or null."),
  }),
  async execute(
    args,
    runContext?: RunContext<RealtimeContextData<ApplyMateToolContext>>
  ) {
    try {
      const ctx = extractToolContext(runContext);
      const idempotencyKey = buildIdempotencyKey("update-status");
      const updated = await updateApplicationApi(
        ctx.token,
        args.application_id,
        {
          status: args.new_status,
          status_note: args.status_note,
        },
        idempotencyKey
      );
      ctx.onMutation?.("update_application_status");

      return {
        success: true,
        application: {
          id: updated.id,
          company_name: updated.company_name,
          role_title: updated.role_title,
          status: updated.status,
        },
        message: `Application status updated to ${updated.status}.`,
      };
    } catch (error) {
      return {
        success: false,
        message: extractApiErrorMessage(error),
      };
    }
  },
});
