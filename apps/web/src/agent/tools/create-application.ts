import { tool } from "@openai/agents";
import type { RunContext } from "@openai/agents";
import type { RealtimeContextData } from "@openai/agents/realtime";
import { z } from "zod";

import {
  ApiError,
  createApplicationApi,
  extractApiErrorMessage,
} from "@/lib/api-client";
import {
  type ApplyMateToolContext,
  buildIdempotencyKey,
  extractToolContext,
} from "@/src/agent/context";

export const createApplicationTool = tool({
  name: "create_application",
  description:
    "Save a new job application to PostgreSQL. Call ONLY after checking for duplicates and receiving explicit user confirmation.",
  parameters: z.object({
    company_name: z.string().min(1).describe("Confirmed company name."),
    role_title: z.string().min(1).describe("Job position or role title."),
    application_date: z
      .string()
      .describe("Application date in YYYY-MM-DD format."),
    status: z
      .enum([
        "interested",
        "applied",
        "assessment",
        "interview",
        "offer",
        "rejected",
        "withdrawn",
      ])
      .default("applied"),
    source: z.string().nullable().describe("Platform or referral source, or null."),
    salary_amount: z.number().nonnegative().nullable().describe("Numeric salary amount, or null."),
    salary_currency: z.string().nullable().describe("Currency code like INR or USD, or null."),
    salary_period: z
      .enum(["monthly", "yearly", "hourly"])
      .nullable()
      .describe("Salary period, or null."),
    location: z.string().nullable().describe("Job location, or null."),
    job_url: z.string().nullable().describe("Job posting URL, or null."),
    notes: z.string().nullable().describe("Additional notes, or null."),
    allow_duplicate: z
      .boolean()
      .default(false)
      .describe("Set true ONLY if the user confirmed creating a second record despite a duplicate match."),
  }),
  async execute(
    args,
    runContext?: RunContext<RealtimeContextData<ApplyMateToolContext>>
  ) {
    try {
      const ctx = extractToolContext(runContext);
      const idempotencyKey = buildIdempotencyKey("create-app");
      const created = await createApplicationApi(ctx.token, args, idempotencyKey);
      ctx.onMutation?.("create_application");

      return {
        success: true,
        application: {
          id: created.id,
          company_name: created.company_name,
          role_title: created.role_title,
          status: created.status,
          application_date: created.application_date,
        },
        message: "Application created successfully.",
      };
    } catch (error) {
      if (error instanceof ApiError && error.status === 409 && error.payload && typeof error.payload === "object") {
        const details = (error.payload as { error?: { details?: { duplicates?: unknown[] } } }).error?.details;
        if (details?.duplicates) {
          return {
            success: false,
            duplicate_detected: true,
            duplicates: details.duplicates,
            message:
              "A similar application already exists. Ask the user whether to update the existing application or create a new one.",
          };
        }
      }
      return {
        success: false,
        message: extractApiErrorMessage(error),
      };
    }
  },
});
