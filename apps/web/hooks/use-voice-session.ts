"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { RealtimeSession, type RealtimeItem } from "@openai/agents/realtime";

import {
  createVoiceSessionApi,
  extractApiErrorMessage,
  type VoiceSessionCredentials,
} from "@/lib/api-client";
import { getStoredToken } from "@/lib/auth";
import { createApplyMateAgent } from "@/src/agent/applymate.agent";
import type { ApplyMateToolContext } from "@/src/agent/context";

export type VoiceConnectionStatus = "idle" | "connecting" | "connected" | "error";

export interface TranscriptEntry {
  id: string;
  role: "user" | "assistant" | "system";
  text: string;
  status?: string;
}

function extractTranscriptEntries(history: RealtimeItem[]): TranscriptEntry[] {
  const entries: TranscriptEntry[] = [];

  for (const item of history) {
    if (item.type !== "message") {
      continue;
    }
    if (item.role !== "user" && item.role !== "assistant") {
      continue;
    }

    const textParts: string[] = [];
    for (const content of item.content) {
      if (content.type === "input_text" || content.type === "output_text") {
        if (content.text) {
          textParts.push(content.text);
        }
      } else if (content.type === "input_audio" || content.type === "output_audio") {
        if (content.transcript) {
          textParts.push(content.transcript);
        }
      }
    }

    const joined = textParts.join(" ").trim();
    if (joined) {
      entries.push({
        id: item.itemId,
        role: item.role,
        text: joined,
        status: item.status,
      });
    }
  }

  return entries;
}

export function useVoiceSession(options?: {
  onDataMutated?: (toolName: string) => void;
}) {
  const [status, setStatus] = useState<VoiceConnectionStatus>("idle");
  const [isMuted, setIsMuted] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [activeTool, setActiveTool] = useState<string | null>(null);
  const [transcript, setTranscript] = useState<TranscriptEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [sessionMeta, setSessionMeta] = useState<Omit<
    VoiceSessionCredentials,
    "client_secret"
  > | null>(null);

  const sessionRef = useRef<RealtimeSession<ApplyMateToolContext> | null>(null);
  const onDataMutatedRef = useRef(options?.onDataMutated);
  onDataMutatedRef.current = options?.onDataMutated;

  const stopSession = useCallback(() => {
    if (sessionRef.current) {
      try {
        sessionRef.current.close();
      } catch {
        // Ignore teardown errors during cleanup
      }
      sessionRef.current = null;
    }
    setIsSpeaking(false);
    setIsMuted(false);
    setActiveTool(null);
    setStatus("idle");
  }, []);

  const startSession = useCallback(async () => {
    if (status === "connecting" || status === "connected") {
      return;
    }

    const token = getStoredToken();
    if (!token) {
      setError("Please sign in before starting a voice conversation.");
      setStatus("error");
      return;
    }

    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices ||
      typeof navigator.mediaDevices.getUserMedia !== "function"
    ) {
      setError("Microphone access requires a supported browser over HTTPS or localhost.");
      setStatus("error");
      return;
    }

    setError(null);
    setStatus("connecting");
    setTranscript([]);

    try {
      // Request mic permission early so errors surface clearly before session connect
      const probeStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      probeStream.getTracks().forEach((track) => track.stop());

      const credentials = await createVoiceSessionApi(token);
      setSessionMeta({
        expires_at: credentials.expires_at,
        model: credentials.model,
        timezone: credentials.timezone,
        current_date: credentials.current_date,
        current_datetime_iso: credentials.current_datetime_iso,
        weekday: credentials.weekday,
      });

      const agent = createApplyMateAgent({
        timezone: credentials.timezone,
        currentDate: credentials.current_date,
        weekday: credentials.weekday,
        currentDatetimeIso: credentials.current_datetime_iso,
      });

      const session = new RealtimeSession<ApplyMateToolContext>(agent, {
        transport: "webrtc",
        model: credentials.model,
        context: {
          token,
          timezone: credentials.timezone,
          currentDate: credentials.current_date,
          onMutation: (toolName) => {
            onDataMutatedRef.current?.(toolName);
          },
        },
      });

      session.on("history_updated", (history) => {
        setTranscript(extractTranscriptEntries(history));
      });

      session.on("audio_start", () => {
        setIsSpeaking(true);
      });

      session.on("audio_stopped", () => {
        setIsSpeaking(false);
      });

      session.on("audio_interrupted", () => {
        setIsSpeaking(false);
      });

      session.on("agent_tool_start", (_ctx, _agent, tool) => {
        setActiveTool(tool.name);
      });

      session.on("agent_tool_end", () => {
        setActiveTool(null);
      });

      session.on("error", (event) => {
        const msg =
          event.error instanceof Error
            ? event.error.message
            : "Voice session encountered an unexpected error.";
        setError(msg);
      });

      await session.connect({
        apiKey: credentials.client_secret,
        model: credentials.model,
      });

      sessionRef.current = session;
      setStatus("connected");
    } catch (err) {
      stopSession();
      setError(extractApiErrorMessage(err));
      setStatus("error");
    }
  }, [status, stopSession]);

  const toggleMute = useCallback(() => {
    const session = sessionRef.current;
    if (!session) {
      return;
    }
    const nextMuted = !isMuted;
    session.mute(nextMuted);
    setIsMuted(nextMuted);
  }, [isMuted]);

  const interruptAgent = useCallback(() => {
    sessionRef.current?.interrupt();
    setIsSpeaking(false);
  }, []);

  useEffect(() => {
    const handleUnload = () => {
      stopSession();
    };
    window.addEventListener("beforeunload", handleUnload);
    return () => {
      window.removeEventListener("beforeunload", handleUnload);
      stopSession();
    };
  }, [stopSession]);

  return {
    status,
    isMuted,
    isSpeaking,
    activeTool,
    transcript,
    error,
    sessionMeta,
    startSession,
    stopSession,
    toggleMute,
    interruptAgent,
  };
}
