import type { RunContext } from "@openai/agents";
import type { RealtimeContextData } from "@openai/agents/realtime";

export interface ApplyMateToolContext {
  token: string;
  timezone: string;
  currentDate: string;
  onMutation?: (toolName: string) => void;
}

export function extractToolContext(
  runContext?: RunContext<RealtimeContextData<ApplyMateToolContext>>
): ApplyMateToolContext {
  const ctx = runContext?.context;
  if (!ctx?.token) {
    throw new Error("Authenticated session context is unavailable.");
  }
  return ctx;
}

export function buildIdempotencyKey(prefix: string): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `${prefix}-${crypto.randomUUID()}`;
  }
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}
