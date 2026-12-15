import { tool } from "@openai/agents";
import type { RunContext } from "@openai/agents";
import type { RealtimeContextData } from "@openai/agents/realtime";
import { z } from "zod";

import { extractApiErrorMessage, searchApplicationsApi } from "@/lib/api-client";
import { type ApplyMateToolContext, extractToolContext } from "@/src/agent/context";

export const searchApplicationsTool = tool({
  name: "search_applications",
  description:
    "Search the authenticated user's job applications by company name, role title, status, or date range. Use this for lookups and duplicate checks before creating a new application.",
  parameters: z.object({
    company_name: z.string().nullable().describe("Company name filter, or null."),
    role_title: z.string().nullable().describe("Job role filter, or null."),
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
      .nullable()
      .describe("Application status filter, or null."),
    from_date: z
      .string()
      .nullable()
      .describe("Inclusive start date (YYYY-MM-DD), or null."),
    to_date: z
      .string()
      .nullable()
      .describe("Inclusive end date (YYYY-MM-DD), or null."),
    limit: z.number().int().min(1).max(20).default(10),
  }),
  async execute(
    args,
    runContext?: RunContext<RealtimeContextData<ApplyMateToolContext>>
  ) {
    try {
      const ctx = extractToolContext(runContext);
      const data = await searchApplicationsApi(ctx.token, {
        company_name: args.company_name ?? undefined,
        role_title: args.role_title ?? undefined,
        status: args.status ?? undefined,
        from_date: args.from_date ?? undefined,
        to_date: args.to_date ?? undefined,
        limit: args.limit,
      });

      return {
        success: true,
        total: data.total,
        applications: data.applications.map((item) => ({
          id: item.id,
          company_name: item.company_name,
          role_title: item.role_title,
          status: item.status,
          application_date: item.application_date,
          source: item.source,
          salary_amount: item.salary_amount,
          salary_currency: item.salary_currency,
          salary_period: item.salary_period,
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
