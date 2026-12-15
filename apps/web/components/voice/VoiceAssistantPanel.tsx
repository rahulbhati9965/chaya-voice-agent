"use client";

import { Mic, MicOff, PhoneOff, Hand, Loader2, AlertCircle } from "lucide-react";

import { useVoiceSession } from "@/hooks/use-voice-session";
import { cn } from "@/lib/utils";

export function VoiceAssistantPanel({
  onDataMutated,
}: {
  onDataMutated?: (toolName: string) => void;
}) {
  const {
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
  } = useVoiceSession({ onDataMutated });

  const isConnected = status === "connected";
  const isConnecting = status === "connecting";

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 text-center shadow-sm sm:p-8">
        <p className="text-xs font-semibold uppercase tracking-widest text-indigo-600">
          ApplyMate Voice Coordinator
        </p>
        <h1 className="mt-1 text-2xl font-bold text-slate-900">
          Speak in English, Hindi, or Hinglish
        </h1>

        <div className="mt-5 flex items-center justify-center gap-2 text-sm font-medium">
          <span
            className={cn(
              "h-2.5 w-2.5 rounded-full",
              isConnected && "bg-emerald-500",
              isConnecting && "animate-pulse bg-amber-500",
              status === "idle" && "bg-slate-300",
              status === "error" && "bg-rose-500"
            )}
          />
          <span className="text-slate-700">
            {isConnected
              ? isMuted
                ? "Connected · Microphone Muted"
                : isSpeaking
                ? "ApplyMate Speaking..."
                : activeTool
                ? `Running ${activeTool}...`
                : "Connected · Listening..."
              : isConnecting
              ? "Connecting Voice Session..."
              : status === "error"
              ? "Session Error"
              : "Ready to Start"}
          </span>
        </div>

        {/* Minimal visual waveform */}
        <div className="my-6 flex h-12 items-center justify-center gap-1.5">
          {[0.4, 0.75, 1, 0.65, 0.9, 0.5, 0.8].map((heightRatio, idx) => (
            <span
              key={idx}
              className={cn(
                "w-1.5 rounded-full transition-all duration-300",
                isConnected && !isMuted
                  ? isSpeaking
                    ? "animate-pulse bg-indigo-600"
                    : "animate-pulse bg-emerald-500"
                  : "bg-slate-200"
              )}
              style={{
                height: isConnected && !isMuted ? `${Math.round(heightRatio * 40)}px` : "10px",
              }}
            />
          ))}
        </div>

        {sessionMeta && isConnected && (
          <p className="mb-4 text-xs text-slate-500">
            Provider: {sessionMeta.provider.toUpperCase()} · Model: {sessionMeta.model} · Date:{" "}
            {sessionMeta.current_date} ({sessionMeta.timezone})
          </p>
        )}

        <div className="flex flex-wrap items-center justify-center gap-3">
          {!isConnected ? (
            <button
              type="button"
              disabled={isConnecting}
              onClick={startSession}
              className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-slate-800 disabled:opacity-60"
            >
              {isConnecting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Mic className="h-4 w-4" />
              )}
              <span>{isConnecting ? "Starting..." : "Start Conversation"}</span>
            </button>
          ) : (
            <>
              <button
                type="button"
                onClick={toggleMute}
                className={cn(
                  "inline-flex items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-medium",
                  isMuted
                    ? "border-amber-300 bg-amber-50 text-amber-800"
                    : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                )}
              >
                {isMuted ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                <span>{isMuted ? "Unmute" : "Mute"}</span>
              </button>

              {isSpeaking && (
                <button
                  type="button"
                  onClick={interruptAgent}
                  className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  <Hand className="h-4 w-4" />
                  <span>Interrupt</span>
                </button>
              )}

              <button
                type="button"
                onClick={stopSession}
                className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-rose-700"
              >
                <PhoneOff className="h-4 w-4" />
                <span>End Conversation</span>
              </button>
            </>
          )}
        </div>

        {error && (
          <div className="mt-5 flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-left text-sm text-rose-700">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900">Conversation Transcript</h2>
          <span className="text-xs text-slate-500">
            {transcript.length} {transcript.length === 1 ? "turn" : "turns"}
          </span>
        </div>

        {transcript.length === 0 ? (
          <p className="mt-4 text-sm text-slate-500">
            Try saying: &ldquo;I applied to Monkware yesterday for a Python Developer
            position.&rdquo; or &ldquo;Bhai, maine kal TechNova mein backend developer ke liye
            apply kiya tha.&rdquo;
          </p>
        ) : (
          <div className="mt-4 max-h-80 space-y-3 overflow-y-auto pr-1">
            {transcript.map((entry) => (
              <div
                key={entry.id}
                className={cn(
                  "rounded-xl p-3 text-sm",
                  entry.role === "user"
                    ? "ml-8 bg-slate-900 text-white"
                    : "mr-8 border border-slate-200 bg-slate-50 text-slate-800"
                )}
              >
                <p className="text-xs font-semibold opacity-70">
                  {entry.role === "user" ? "You" : "ApplyMate"}
                </p>
                <p className="mt-1 whitespace-pre-wrap">{entry.text}</p>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
