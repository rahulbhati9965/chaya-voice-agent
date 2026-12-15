"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { RealtimeSession, type RealtimeItem } from "@openai/agents/realtime";

import {
  buildVoiceWebSocketUrl,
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

function extractOpenAITranscriptEntries(history: RealtimeItem[]): TranscriptEntry[] {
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

function downsampleToInt16Pcm(
  input: Float32Array,
  inputSampleRate: number,
  targetSampleRate = 16000
): Int16Array {
  if (inputSampleRate === targetSampleRate) {
    const out = new Int16Array(input.length);
    for (let i = 0; i < input.length; i++) {
      const clamped = Math.max(-1, Math.min(1, input[i]));
      out[i] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;
    }
    return out;
  }

  const ratio = inputSampleRate / targetSampleRate;
  const newLength = Math.round(input.length / ratio);
  const result = new Int16Array(newLength);
  let offsetResult = 0;
  let offsetBuffer = 0;

  while (offsetResult < result.length) {
    const nextOffsetBuffer = Math.round((offsetResult + 1) * ratio);
    let accum = 0;
    let count = 0;
    for (let i = offsetBuffer; i < nextOffsetBuffer && i < input.length; i++) {
      accum += input[i];
      count++;
    }
    const sample = count > 0 ? accum / count : 0;
    const clamped = Math.max(-1, Math.min(1, sample));
    result[offsetResult] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;
    offsetResult++;
    offsetBuffer = nextOffsetBuffer;
  }

  return result;
}

function bytesToBase64(bytes: Uint8Array): string {
  let binary = "";
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    const sub = bytes.subarray(i, i + chunkSize);
    binary += String.fromCharCode(...sub);
  }
  return btoa(binary);
}

function base64ToInt16Array(base64: string): Int16Array {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return new Int16Array(bytes.buffer);
}

const CAPTURE_WORKLET_SOURCE = `
class ApplyMatePcmProcessor extends AudioWorkletProcessor {
  process(inputs) {
    const input = inputs[0];
    if (input && input[0] && input[0].length > 0) {
      this.port.postMessage(new Float32Array(input[0]));
    }
    return true;
  }
}
registerProcessor('applymate-pcm-processor', ApplyMatePcmProcessor);
`;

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
    "client_secret" | "ws_path"
  > | null>(null);

  const openAISessionRef = useRef<RealtimeSession<ApplyMateToolContext> | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const captureCtxRef = useRef<AudioContext | null>(null);
  const playbackCtxRef = useRef<AudioContext | null>(null);
  const activeSourcesRef = useRef<Set<AudioBufferSourceNode>>(new Set());
  const nextPlayTimeRef = useRef<number>(0);
  const mutedRef = useRef<boolean>(false);

  const onDataMutatedRef = useRef(options?.onDataMutated);
  onDataMutatedRef.current = options?.onDataMutated;

  const stopPlaybackQueue = useCallback(() => {
    for (const src of activeSourcesRef.current) {
      try {
        src.stop();
      } catch {
        // Ignore already-stopped nodes
      }
    }
    activeSourcesRef.current.clear();
    if (playbackCtxRef.current) {
      nextPlayTimeRef.current = playbackCtxRef.current.currentTime;
    } else {
      nextPlayTimeRef.current = 0;
    }
    setIsSpeaking(false);
  }, []);

  const stopSession = useCallback(() => {
    if (openAISessionRef.current) {
      try {
        openAISessionRef.current.close();
      } catch {
        // Ignore teardown errors
      }
      openAISessionRef.current = null;
    }

    if (wsRef.current) {
      try {
        if (wsRef.current.readyState === WebSocket.OPEN) {
          wsRef.current.send(JSON.stringify({ type: "end" }));
        }
        wsRef.current.close();
      } catch {
        // Ignore teardown errors
      }
      wsRef.current = null;
    }

    if (micStreamRef.current) {
      micStreamRef.current.getTracks().forEach((track) => track.stop());
      micStreamRef.current = null;
    }

    if (captureCtxRef.current) {
      captureCtxRef.current.close().catch(() => undefined);
      captureCtxRef.current = null;
    }

    stopPlaybackQueue();

    if (playbackCtxRef.current) {
      playbackCtxRef.current.close().catch(() => undefined);
      playbackCtxRef.current = null;
    }

    mutedRef.current = false;
    setIsMuted(false);
    setIsSpeaking(false);
    setActiveTool(null);
    setStatus("idle");
  }, [stopPlaybackQueue]);

  const appendTranscriptDelta = useCallback(
    (role: "user" | "assistant", textDelta: string, finished: boolean) => {
      setTranscript((prev) => {
        const last = prev[prev.length - 1];
        if (last && last.role === role && last.status !== "completed") {
          const updated = [...prev];
          updated[updated.length - 1] = {
            ...last,
            text: `${last.text}${textDelta}`,
            status: finished ? "completed" : "in_progress",
          };
          return updated;
        }
        return [
          ...prev,
          {
            id: `${role}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
            role,
            text: textDelta,
            status: finished ? "completed" : "in_progress",
          },
        ];
      });
    },
    []
  );

  const enqueuePcm24kAudio = useCallback((base64Audio: string) => {
    const ctx = playbackCtxRef.current;
    if (!ctx) {
      return;
    }

    const int16 = base64ToInt16Array(base64Audio);
    const float32 = new Float32Array(int16.length);
    for (let i = 0; i < int16.length; i++) {
      float32[i] = int16[i] / 0x8000;
    }

    const buffer = ctx.createBuffer(1, float32.length, 24000);
    buffer.copyToChannel(float32, 0);

    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(ctx.destination);

    const now = ctx.currentTime;
    const startAt = Math.max(now, nextPlayTimeRef.current);
    nextPlayTimeRef.current = startAt + buffer.duration;

    activeSourcesRef.current.add(source);
    setIsSpeaking(true);

    source.onended = () => {
      activeSourcesRef.current.delete(source);
      if (activeSourcesRef.current.size === 0) {
        setIsSpeaking(false);
      }
    };

    source.start(startAt);
  }, []);

  const startGeminiSession = useCallback(
    async (token: string, credentials: VoiceSessionCredentials) => {
      if (!credentials.ws_path) {
        throw new Error("Voice WebSocket path missing from server response.");
      }

      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      micStreamRef.current = stream;

      const playbackCtx = new AudioContext({ sampleRate: 24000 });
      playbackCtxRef.current = playbackCtx;
      nextPlayTimeRef.current = playbackCtx.currentTime;

      const captureCtx = new AudioContext();
      captureCtxRef.current = captureCtx;

      const wsUrl = buildVoiceWebSocketUrl(credentials.ws_path, token);
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      await new Promise<void>((resolve, reject) => {
        const timeout = setTimeout(() => {
          reject(new Error("Timed out connecting to ApplyMate Gemini Live bridge."));
        }, 15000);

        ws.onerror = () => {
          clearTimeout(timeout);
          reject(new Error("Voice WebSocket connection failed."));
        };

        ws.onmessage = async (event) => {
          let payload: Record<string, unknown>;
          try {
            payload = JSON.parse(String(event.data));
          } catch {
            return;
          }

          const type = payload.type;
          if (type === "ready") {
            clearTimeout(timeout);
            setStatus("connected");
            resolve();
          } else if (type === "audio" && typeof payload.data === "string") {
            enqueuePcm24kAudio(payload.data);
          } else if (type === "interrupted") {
            stopPlaybackQueue();
          } else if (type === "transcript" && typeof payload.text === "string") {
            const role = payload.role === "user" ? "user" : "assistant";
            appendTranscriptDelta(role, payload.text, Boolean(payload.finished));
          } else if (type === "tool_start" && typeof payload.tool === "string") {
            setActiveTool(payload.tool);
          } else if (type === "tool_end") {
            setActiveTool(null);
          } else if (type === "mutation" && typeof payload.tool === "string") {
            onDataMutatedRef.current?.(payload.tool);
          } else if (type === "error" && typeof payload.message === "string") {
            clearTimeout(timeout);
            setError(payload.message);
            setStatus("error");
            reject(new Error(payload.message));
          }
        };

        ws.onclose = () => {
          clearTimeout(timeout);
          if (wsRef.current === ws) {
            stopSession();
          }
        };
      });

      const workletBlob = new Blob([CAPTURE_WORKLET_SOURCE], {
        type: "application/javascript",
      });
      const workletUrl = URL.createObjectURL(workletBlob);

      try {
        await captureCtx.audioWorklet.addModule(workletUrl);
      } finally {
        URL.revokeObjectURL(workletUrl);
      }

      const sourceNode = captureCtx.createMediaStreamSource(stream);
      const workletNode = new AudioWorkletNode(captureCtx, "applymate-pcm-processor");
      const silentGain = captureCtx.createGain();
      silentGain.gain.value = 0;

      workletNode.port.onmessage = (msgEvent: MessageEvent<Float32Array>) => {
        if (mutedRef.current || ws.readyState !== WebSocket.OPEN) {
          return;
        }
        const pcm16 = downsampleToInt16Pcm(msgEvent.data, captureCtx.sampleRate, 16000);
        const bytes = new Uint8Array(pcm16.buffer);
        ws.send(JSON.stringify({ type: "audio", data: bytesToBase64(bytes) }));
      };

      sourceNode.connect(workletNode);
      workletNode.connect(silentGain);
      silentGain.connect(captureCtx.destination);
    },
    [appendTranscriptDelta, enqueuePcm24kAudio, stopPlaybackQueue, stopSession]
  );

  const startOpenAISession = useCallback(
    async (token: string, credentials: VoiceSessionCredentials) => {
      if (!credentials.client_secret) {
        throw new Error("Missing ephemeral OpenAI Realtime client secret.");
      }

      const probeStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      probeStream.getTracks().forEach((track) => track.stop());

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
        setTranscript(extractOpenAITranscriptEntries(history));
      });
      session.on("audio_start", () => setIsSpeaking(true));
      session.on("audio_stopped", () => setIsSpeaking(false));
      session.on("audio_interrupted", () => setIsSpeaking(false));
      session.on("agent_tool_start", (_ctx, _agent, tool) => setActiveTool(tool.name));
      session.on("agent_tool_end", () => setActiveTool(null));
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

      openAISessionRef.current = session;
      setStatus("connected");
    },
    []
  );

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
      const credentials = await createVoiceSessionApi(token);
      setSessionMeta({
        provider: credentials.provider,
        expires_at: credentials.expires_at,
        model: credentials.model,
        timezone: credentials.timezone,
        current_date: credentials.current_date,
        current_datetime_iso: credentials.current_datetime_iso,
        weekday: credentials.weekday,
      });

      if (credentials.provider === "gemini") {
        await startGeminiSession(token, credentials);
      } else {
        await startOpenAISession(token, credentials);
      }
    } catch (err) {
      stopSession();
      setError(extractApiErrorMessage(err));
      setStatus("error");
    }
  }, [startGeminiSession, startOpenAISession, status, stopSession]);

  const toggleMute = useCallback(() => {
    const nextMuted = !isMuted;
    mutedRef.current = nextMuted;
    openAISessionRef.current?.mute(nextMuted);
    setIsMuted(nextMuted);
  }, [isMuted]);

  const interruptAgent = useCallback(() => {
    openAISessionRef.current?.interrupt();
    stopPlaybackQueue();
  }, [stopPlaybackQueue]);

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
