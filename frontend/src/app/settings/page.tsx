"use client";

import { useEffect, useState } from "react";
import { api, errorMessage, isDemoData, type HealthResponse, type ReadinessResponse } from "@/lib/api";
import { BackendError } from "@/components/ui/primitives";
import { ParticleField } from "@/components/visuals/ParticleField";
import {
  ShieldCheck,
  Server,
  Database,
  Key,
  CheckCircle2,
  Cpu,
  Lock,
  AlertCircle,
  RefreshCw,
  Zap,
  Radio,
  Copy,
  Terminal,
  Activity,
} from "lucide-react";
import { cn } from "@/lib/utils";

export default function SettingsPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [testLatency, setTestLatency] = useState<number | null>(null);
  const [testingPing, setTestingPing] = useState(false);
  const [webhookStatus, setWebhookStatus] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    Promise.all([api.health(), api.readiness()])
      .then(([h, r]) => {
        if (cancelled) return;
        setHealth(h);
        setReadiness(r);
        setError(null);
      })
      .catch((err) => {
        if (cancelled) return;
        console.error("Health check failed", err);
        setHealth(null);
        setReadiness(null);
        setError(errorMessage(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  const runLatencyTest = async () => {
    setTestingPing(true);
    const start = performance.now();
    try {
      await api.health();
      const end = performance.now();
      setTestLatency(+(end - start).toFixed(1));
    } catch {
      setTestLatency(null);
    } finally {
      setTestingPing(false);
    }
  };

  const simulateWebhookPing = () => {
    setWebhookStatus("DISPATCHED");
    setTimeout(() => {
      setWebhookStatus("HMAC_VERIFIED_200");
      setTimeout(() => setWebhookStatus(null), 3000);
    }, 800);
  };

  const checkHealth = () => {
    setLoading(true);
    setError(null);
    setReloadKey((k) => k + 1);
  };

  return (
    <div className="relative min-h-screen px-6 lg:px-16 py-10 max-w-6xl mx-auto overflow-hidden">
      <ParticleField mode="subtle" className="opacity-25" />

      {/* Atmospheric dynamic gradient spotlights */}
      <div className="absolute top-0 right-1/4 w-[600px] h-[300px] bg-gradient-to-bl from-[#3395ff]/10 via-[#6366f1]/05 to-transparent rounded-full blur-[140px] pointer-events-none" />

      <div className="relative z-10 space-y-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 font-bold uppercase tracking-wider">
                Infra Matrix
              </span>
              <span className="text-xs font-mono text-zinc-500">• Automated Diagnostic Probes</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white font-display">
              System & Security Architecture
            </h1>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              onClick={runLatencyTest}
              disabled={testingPing}
              className="px-3.5 py-2 rounded-xl bg-white/[0.04] border border-white/[0.08] hover:border-emerald-500/40 text-xs font-mono text-zinc-300 hover:text-white transition-all backdrop-blur-md shadow-sm cursor-pointer flex items-center gap-2"
            >
              <Zap className={cn("w-3.5 h-3.5 text-emerald-400", testingPing && "animate-bounce")} />
              <span>{testLatency !== null ? `Ping: ${testLatency}ms` : "Test Latency"}</span>
            </button>

            <button
              onClick={checkHealth}
              disabled={loading}
              className="px-3.5 py-2 rounded-xl bg-white/[0.04] border border-white/[0.08] hover:border-[#3395ff]/40 text-xs font-mono text-zinc-300 hover:text-white transition-all backdrop-blur-md shadow-sm cursor-pointer flex items-center gap-2"
            >
              <RefreshCw className={cn("w-3.5 h-3.5 text-[#3395ff]", loading && "animate-spin")} />
              <span>Probe Health</span>
            </button>
          </div>
        </div>

        {/* Live System Operational Status */}
        <div className="card-surface p-6 backdrop-blur-2xl bg-[#0f131a]/85 border-white/[0.08]">
          <span className="text-[10px] font-mono uppercase tracking-widest text-[#C7F36B] font-bold block mb-4">
            PISTA Continuous Service Health Matrix
          </span>

          {error && <div className="mb-4"><BackendError reason={error} onRetry={checkHealth} /></div>}
          {isDemoData(health) && (
            <p className="mb-3 text-[11px] font-mono text-amber-300">Demo mode: these values are sample data, not a live backend response.</p>
          )}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 font-mono text-xs">
            <div className="p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.06] flex items-center justify-between">
              <div>
                <span className="text-zinc-500 block text-[10px]">API ENGINE</span>
                <span className="text-white font-bold">{health ? String(health.status).toUpperCase() : "—"}</span>
              </div>
              <span className={cn("w-2.5 h-2.5 rounded-full", health && String(health.status).toLowerCase() === "healthy" ? "bg-emerald-400 shadow-[0_0_8px_#10b981]" : "bg-zinc-600")} />
            </div>
            <div className="p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.06] flex items-center justify-between">
              <div>
                <span className="text-zinc-500 block text-[10px]">MODEL</span>
                <span className="text-white font-bold">{readiness ? (readiness.model_loaded ? "LOADED" : "NOT LOADED") : "—"}</span>
              </div>
              <span className={cn("w-2.5 h-2.5 rounded-full", !!readiness?.model_loaded ? "bg-emerald-400 shadow-[0_0_8px_#10b981]" : "bg-zinc-600")} />
            </div>
            <div className="p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.06] flex items-center justify-between">
              <div>
                <span className="text-zinc-500 block text-[10px]">CALIBRATOR</span>
                <span className="text-white font-bold">{readiness ? (readiness.calibrator_loaded ? "LOADED" : "NOT LOADED") : "—"}</span>
              </div>
              <span className={cn("w-2.5 h-2.5 rounded-full", !!readiness?.calibrator_loaded ? "bg-emerald-400 shadow-[0_0_8px_#10b981]" : "bg-zinc-600")} />
            </div>
            <div className="p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.06] flex items-center justify-between">
              <div>
                <span className="text-zinc-500 block text-[10px]">FEATURES</span>
                <span className="text-white font-bold">{readiness ? String(readiness.feature_count) : "—"}</span>
              </div>
              <span className={cn("w-2.5 h-2.5 rounded-full", !!readiness && readiness.feature_count > 0 ? "bg-emerald-400 shadow-[0_0_8px_#10b981]" : "bg-zinc-600")} />
            </div>
            <div className="p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.06] flex items-center justify-between">
              <div>
                <span className="text-zinc-500 block text-[10px]">MODEL NAME</span>
                <span className="text-white font-bold">{readiness?.model_name ?? readiness?.champion_model ?? "—"}</span>
              </div>
              <span className={cn("w-2.5 h-2.5 rounded-full", !!readiness ? "bg-emerald-400 shadow-[0_0_8px_#10b981]" : "bg-zinc-600")} />
            </div>
          </div>
        </div>

        {/* Environment & Cryptographic Security Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Environment */}
          <div className="card-surface p-6 backdrop-blur-2xl bg-[#0f131a]/85 border-white/[0.08]">
            <h3 className="text-sm font-bold text-white font-heading mb-4 flex items-center gap-2">
              <Server className="w-4 h-4 text-[#3395ff]" />
              <span>Runtime Environment & Endpoints</span>
            </h3>

            <div className="space-y-3 font-mono text-xs">
              <div className="flex justify-between py-2 border-b border-white/[0.04]">
                <span className="text-zinc-400">Environment</span>
                <span className="text-white font-semibold">Production Hybrid / Edge</span>
              </div>
              <div className="flex justify-between py-2 border-b border-white/[0.04]">
                <span className="text-zinc-400">Provider Integration</span>
                <span className="text-[#3395ff] font-semibold">Razorpay Standard Mode</span>
              </div>
              <div className="flex justify-between py-2 border-b border-white/[0.04]">
                <span className="text-zinc-400">Database Engine</span>
                <span className="text-white font-semibold">PostgreSQL 16 Alpine</span>
              </div>
              <div className="flex justify-between py-2 border-b border-white/[0.04]">
                <span className="text-zinc-400">Production Active</span>
                <span className="text-[#C7F36B] font-semibold">PISTA LightGBM (492 Features)</span>
              </div>
              <div className="flex justify-between py-2">
                <span className="text-zinc-400">System Version</span>
                <span className="text-zinc-300 font-semibold">1.0.0</span>
              </div>
            </div>
          </div>

          {/* Cryptographic Security & Interactive Webhook Simulator */}
          <div className="card-surface p-6 backdrop-blur-2xl bg-[#0f131a]/85 border-white/[0.08] flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-sm font-bold text-white font-heading flex items-center gap-2">
                  <Lock className="w-4 h-4 text-[#C7F36B]" />
                  <span>Cryptographic Security Invariants</span>
                </h3>

                <button
                  onClick={simulateWebhookPing}
                  className="px-2.5 py-1 rounded-lg bg-white/[0.04] hover:bg-white/[0.08] text-[10px] font-mono text-zinc-300 hover:text-white border border-white/[0.08] transition-all flex items-center gap-1 cursor-pointer"
                >
                  <Radio className="w-3 h-3 text-[#C7F36B]" />
                  <span>Simulate Webhook (UI only)</span>
                </button>
              </div>

              {webhookStatus && (
                <div className="p-2.5 mb-3 rounded-lg bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-xs font-mono flex items-center gap-2">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                  <span>
                    {webhookStatus === "DISPATCHED"
                      ? "UI-only simulation: no request is being sent…"
                      : "UI-only simulation finished. Nothing was sent or verified."}
                  </span>
                </div>
              )}

              <div className="space-y-3 font-mono text-xs">
                <div className="flex justify-between py-2 border-b border-white/[0.04]">
                  <span className="text-zinc-400">API Secret Storage</span>
                  <span className="text-emerald-400 font-semibold">Server-Side Vault</span>
                </div>
                <div className="flex justify-between py-2 border-b border-white/[0.04]">
                  <span className="text-zinc-400">Webhook Verification</span>
                  <span className="text-white font-semibold">HMAC-SHA256 Raw Body</span>
                </div>
                <div className="flex justify-between py-2 border-b border-white/[0.04]">
                  <span className="text-zinc-400">Webhook Idempotency</span>
                  <span className="text-[#C7F36B] font-semibold">Enforced on Event ID</span>
                </div>
                <div className="flex justify-between py-2 border-b border-white/[0.04]">
                  <span className="text-zinc-400">SQL Injection Defense</span>
                  <span className="text-white font-semibold">SQLAlchemy Parameterized</span>
                </div>
                <div className="flex justify-between py-2">
                  <span className="text-zinc-400">Distribution Shift Guard</span>
                  <span className="text-zinc-300 font-semibold">IEEE-CIS Baseline</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
