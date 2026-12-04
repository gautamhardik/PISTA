"use client";

import { useEffect, useState } from "react";
import { api, errorMessage, isDemoData, type AnalyticsSummaryResponse, type LiveAnalyticsResponse } from "@/lib/api";
import { BackendError, NoticeBanner } from "@/components/ui/primitives";
import { ParticleField } from "@/components/visuals/ParticleField";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Cell,
  PieChart,
  Pie,
  AreaChart,
  Area,
  CartesianGrid,
} from "recharts";
import { Database, Activity, RefreshCw, Info, Download, ArrowUpRight, TrendingUp } from "lucide-react";
import { cn } from "@/lib/utils";

const RISK_TIER_COLORS: Record<string, string> = {
  LOW: "#10b981",
  MEDIUM: "#f59e0b",
  HIGH: "#f97316",
  CRITICAL: "#f43f5e",
};

const PIE_TIER_COLORS = ["#f43f5e", "#f97316", "#10b981", "#f59e0b"];

export default function AnalyticsPage() {
  const [activeTab, setActiveTab] = useState<"benchmark" | "live">("benchmark");
  const [summary, setSummary] = useState<AnalyticsSummaryResponse | null>(null);
  const [live, setLive] = useState<LiveAnalyticsResponse | null>(null);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [liveError, setLiveError] = useState<string | null>(null);
  const [timeframe, setTimeframe] = useState<"today" | "7d" | "30d">("today");
  const [loading, setLoading] = useState(true);
  const [lastRefreshed, setLastRefreshed] = useState<Date>(new Date());

  const [reloadKey, setReloadKey] = useState(0);

  const loadData = (silent = false) => {
    if (!silent) setLoading(true);
    setReloadKey((k) => k + 1);
  };

  const handleExportCSV = () => {
    if (barChartData.length === 0) return;
    const rows = barChartData
      .map((r) => `${r.tier},${r.fraudRate.toFixed(2)},${r.txVolume},${r.share.toFixed(2)}`)
      .join("\n");
    const csvContent =
      "data:text/csv;charset=utf-8," +
      "Risk_Tier,Empirical_Fraud_Rate_Pct,Volume,Traffic_Share_Pct\n" +
      rows +
      "\n";
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", `PISTA_Analytics_Benchmark_${lastRefreshed.getTime()}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  // Loads on mount, when the timeframe changes, on manual reload, and every 15 seconds.
  useEffect(() => {
    let cancelled = false;
    const run = () =>
      Promise.allSettled([api.analytics(), api.liveAnalytics(timeframe)]).then(([sumRes, liveRes]) => {
        if (cancelled) return;
        if (sumRes.status === "fulfilled") {
          setSummary(sumRes.value);
          setSummaryError(null);
        } else {
          console.error("Failed to load analytics summary", sumRes.reason);
          setSummary(null);
          setSummaryError(errorMessage(sumRes.reason));
        }
        if (liveRes.status === "fulfilled") {
          setLive(liveRes.value);
          setLiveError(null);
        } else {
          console.error("Failed to load live analytics", liveRes.reason);
          setLive(null);
          setLiveError(errorMessage(liveRes.reason));
        }
        setLastRefreshed(new Date());
        setLoading(false);
      });
    run();
    const interval = setInterval(run, 15000);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [timeframe, reloadKey]);

  // Benchmark queues as returned by the API (no invented defaults).
  type QueueRow = NonNullable<AnalyticsSummaryResponse["queues"]>[number];
  const queues: QueueRow[] = summary?.queues ?? [];
  const totalQueueVolume = queues.reduce((acc, q) => acc + (Number(q.tx_volume) || 0), 0);
  const barChartData = queues.map((q) => {
    const band = String(q.risk_band).toUpperCase();
    const tier = band.includes("CRITICAL") ? "CRITICAL" : band.includes("HIGH") ? "HIGH" : band.includes("MEDIUM") || band.includes("REVIEW") ? "MEDIUM" : "LOW";
    const rate =
      typeof q.fraud_rate === "number"
        ? q.fraud_rate * 100
        : typeof q.empirical_fraud_rate_pct === "number"
        ? q.empirical_fraud_rate_pct
        : 0;
    const volume = Number(q.tx_volume) || 0;
    return {
      tier,
      fraudRate: rate,
      txVolume: volume,
      fraudCount: Number(q.fraud_count) || 0,
      share: typeof q.traffic_share_pct === "number" ? q.traffic_share_pct : totalQueueVolume > 0 ? (volume / totalQueueVolume) * 100 : 0,
    };
  });
  const totalFrauds = barChartData.reduce((acc, r) => acc + r.fraudCount, 0);
  const lowRow = barChartData.find((r) => r.tier === "LOW");
  const criticalRow = barChartData.find((r) => r.tier === "CRITICAL");
  const fmtInt = (n: number) => n.toLocaleString();
  const fmtMs = (v: number | null | undefined) => (typeof v === "number" ? `${Math.round(v)}` : "—");

  const donutData = barChartData.map((r) => ({ name: r.tier, value: r.share, color: RISK_TIER_COLORS[r.tier] || "#10b981" }));

  const liveDistributionData = [
    { name: "Auto-Approved", value: live?.today_approved ?? 0, color: "#10b981" },
    { name: "Under Review", value: live?.today_review ?? 0, color: "#f59e0b" },
    { name: "Blocked", value: live?.today_blocked ?? 0, color: "#f43f5e" },
  ];
  const liveTotal = live?.today_transactions ?? 0;

  const liveHourlyTrend = (live?.hourly_distribution ?? []).map((item) => ({
    hour: item.hour,
    volume: item.volume ?? item.count ?? 0,
    p95: item.p95 ?? null,
  }));
  const hasLatencyTrend = liveHourlyTrend.some((r) => r.p95 !== null);

  return (
    <div className="relative min-h-screen px-8 lg:px-20 py-10 max-w-6xl mx-auto overflow-hidden bg-[#07080a] text-white">
      {/* Background Spatial Particle Canvas */}
      <ParticleField mode="telemetry" className="opacity-45" />

      {/* Subtle Ambient Radial Glows */}
      <div className="absolute top-[-80px] right-1/4 w-[600px] h-[350px] bg-gradient-to-bl from-[#3395ff]/15 via-[#6366f1]/10 to-transparent rounded-full blur-[160px] pointer-events-none" />

      <div className="relative z-10">
        {/* Top Header with Scientific Toggle Button Group */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
          <div>
            <div className="flex items-center gap-2 mb-1.5">
              <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-[#3395ff]/15 text-[#3395ff] border border-[#3395ff]/30 font-bold uppercase tracking-wider">
                Telemetry Analytics
              </span>
              <span className="text-xs font-mono text-zinc-500">• Empirical Cohort</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white font-display">
              Risk Analytics & Operational Intelligence
            </h1>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={handleExportCSV}
              className="px-3.5 py-2 rounded-xl bg-white/[0.04] border border-white/[0.08] hover:border-[#3395ff]/40 text-xs font-mono text-zinc-300 hover:text-white transition-all backdrop-blur-md shadow-sm cursor-pointer hover:bg-white/[0.08] flex items-center gap-2"
            >
              <Download className="w-3.5 h-3.5 text-[#3395ff]" />
              <span>Export CSV</span>
            </button>

            {/* Toggle Button Switcher */}
            <div className="flex items-center p-1 rounded-xl bg-[#0e131b] border border-white/[0.08] shadow-lg self-start">
              <button
                onClick={() => setActiveTab("benchmark")}
                className={cn(
                  "px-4 py-2 rounded-lg text-xs font-mono font-bold transition-all flex items-center gap-2 cursor-pointer",
                  activeTab === "benchmark"
                    ? "bg-[#18325a] text-[#529dff] border border-[#3395ff]/40 shadow-[0_0_16px_rgba(51,149,255,0.25)]"
                    : "text-zinc-400 hover:text-white"
                )}
              >
                <Database className="w-3.5 h-3.5" />
                <span>MODEL BENCHMARK</span>
              </button>
              <button
                onClick={() => setActiveTab("live")}
                className={cn(
                  "px-4 py-2 rounded-lg text-xs font-mono font-bold transition-all flex items-center gap-2 cursor-pointer",
                  activeTab === "live"
                    ? "bg-[#18325a] text-[#529dff] border border-[#3395ff]/40 shadow-[0_0_16px_rgba(51,149,255,0.25)]"
                    : "text-zinc-400 hover:text-white"
                )}
              >
                <Activity className="w-3.5 h-3.5 text-emerald-400 animate-pulse" />
                <span>LIVE OPERATIONS</span>
              </button>
            </div>
          </div>
        </div>

        {activeTab === "benchmark" ? (
          /* TAB 1: MODEL BENCHMARK */
          <div className="space-y-6">
            {summaryError && <BackendError reason={summaryError} onRetry={() => loadData(false)} />}
            {isDemoData(summary) && <NoticeBanner>Demo mode: benchmark figures below are sample data.</NoticeBanner>}
            {summary?.note && <NoticeBanner>{summary.note}</NoticeBanner>}
            {!summaryError && !loading && queues.length === 0 && (
              <NoticeBanner>No benchmark queue data returned.</NoticeBanner>
            )}
            {/* Cohort Info Pill */}
            <div className="flex items-center justify-between px-4 py-2.5 rounded-xl bg-[#0c1017] border border-white/[0.06] text-xs font-mono">
              <div className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-[#3395ff] shadow-[0_0_8px_#3395ff]" />
                <span className="text-zinc-400">Cohort:</span>
                <span className="font-bold text-white">{summary?.dataset?.name ?? summary?.source ?? "—"}</span>
              </div>
              <span className="text-zinc-400 text-[11px]">Volume: {totalQueueVolume > 0 ? `${fmtInt(totalQueueVolume)} transactions` : "—"}</span>
            </div>

            {/* 4 Benchmark Metric Cards */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 font-mono">
              <div className="p-5 rounded-2xl bg-[#0c1017] border border-white/[0.08] shadow-xl">
                <span className="text-[10px] text-zinc-500 uppercase font-semibold">TOTAL COHORT TRAFFIC</span>
                <p className="text-2xl sm:text-3xl font-extrabold text-white my-1.5">{totalQueueVolume > 0 ? fmtInt(totalQueueVolume) : "—"}</p>
                <span className="text-[11px] text-zinc-500">Sum of queue volumes</span>
              </div>

              <div className="p-5 rounded-2xl bg-[#0c1017] border border-white/[0.08] shadow-xl">
                <span className="text-[10px] text-zinc-500 uppercase font-semibold">CONFIRMED FRAUDS</span>
                <p className="text-2xl sm:text-3xl font-extrabold text-white my-1.5">{queues.length > 0 ? fmtInt(totalFrauds) : "—"}</p>
                <span className="text-[11px] text-zinc-500">{totalQueueVolume > 0 ? `${((totalFrauds / totalQueueVolume) * 100).toFixed(2)}% incidence` : "—"}</span>
              </div>

              <div className="p-5 rounded-2xl bg-[#0c1017] border border-white/[0.08] shadow-xl">
                <span className="text-[10px] text-zinc-500 uppercase font-semibold">CRITICAL BLOCK PRECISION</span>
                <p className="text-2xl sm:text-3xl font-extrabold text-white my-1.5">{criticalRow ? `${criticalRow.fraudRate.toFixed(2)}%` : "—"}</p>
                <span className="text-[11px] text-zinc-500">Tau &gt;= 0.75</span>
              </div>

              <div className="p-5 rounded-2xl bg-[#0c1017] border border-white/[0.08] shadow-xl">
                <span className="text-[10px] text-zinc-500 uppercase font-semibold">AUTO-APPROVE RATE</span>
                <p className="text-2xl sm:text-3xl font-extrabold text-white my-1.5">{lowRow ? `${lowRow.share.toFixed(2)}%` : "—"}</p>
                <span className="text-[11px] text-zinc-500">Tau &lt; 0.25</span>
              </div>
            </div>

            {/* 2 Main Visual Charts Matching Exact Reference */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Left Chart: Empirical Fraud Rate by Risk Tier */}
              <div className="p-6 rounded-2xl bg-[#0c1017] border border-white/[0.08] shadow-2xl">
                <div className="mb-6">
                  <h3 className="text-base font-bold text-white font-sans">
                    Empirical Fraud Rate by Risk Tier (%)
                  </h3>
                  <p className="text-xs text-zinc-400 font-sans mt-0.5">
                    Percentage of actual fraudulent transactions per score bracket
                  </p>
                </div>

                <div className="h-[240px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={barChartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.03)" vertical={false} />
                      <XAxis dataKey="tier" stroke="#64748b" fontSize={11} font-family="monospace" />
                      <YAxis stroke="#64748b" fontSize={11} font-family="monospace" unit="%" domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#07080a",
                          borderColor: "rgba(255, 255, 255, 0.15)",
                          borderRadius: "10px",
                          fontFamily: "monospace",
                          fontSize: "11px",
                        }}
                      />
                      <Bar dataKey="fraudRate" radius={[6, 6, 0, 0]}>
                        {barChartData.map((entry, index) => (
                          <Cell key={`cell-${index}`} fill={RISK_TIER_COLORS[entry.tier] || "#10b981"} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Right Chart: Queue Traffic Routing Allocation Donut */}
              <div className="p-6 rounded-2xl bg-[#0c1017] border border-white/[0.08] shadow-2xl flex flex-col justify-between">
                <div>
                  <h3 className="text-base font-bold text-white font-sans">
                    Queue Traffic Routing Allocation
                  </h3>
                  <p className="text-xs text-zinc-400 font-sans mt-0.5">
                    Proportion of transactions routed to Auto-Approve, Review, & Auto-Block
                  </p>
                </div>

                <div className="h-[210px] w-full relative flex items-center justify-center my-2">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={donutData}
                        dataKey="value"
                        nameKey="name"
                        cx="50%"
                        cy="50%"
                        innerRadius={55}
                        outerRadius={85}
                        paddingAngle={3}
                      >
                        {donutData.map((entry, index) => (
                          <Cell key={`donut-${index}`} fill={entry.color} />
                        ))}
                      </Pie>
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#07080a",
                          borderColor: "rgba(255, 255, 255, 0.15)",
                          borderRadius: "10px",
                          fontFamily: "monospace",
                          fontSize: "11px",
                        }}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                </div>

                {/* Donut Legend below matching original screenshot */}
                <div className="flex items-center justify-center gap-4 text-xs font-mono pt-2">
                  <div className="flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#f43f5e]" />
                    <span className="text-zinc-400">CRITICAL</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#f97316]" />
                    <span className="text-zinc-400">HIGH</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#10b981]" />
                    <span className="text-zinc-400">LOW</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#f59e0b]" />
                    <span className="text-zinc-400">MEDIUM</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        ) : (
          /* TAB 2: LIVE OPERATIONS */
          <div className="space-y-6">
            {liveError && <BackendError reason={liveError} onRetry={() => loadData(false)} />}
            {isDemoData(live) && <NoticeBanner>Demo mode: live figures below are sample data.</NoticeBanner>}
            {!liveError && live && liveTotal === 0 && (
              <NoticeBanner>No data yet: the backend reports zero transactions for this window.</NoticeBanner>
            )}
            <div className="flex items-center justify-between p-4 rounded-xl bg-[#0c1017] border border-white/[0.08] font-mono text-xs">
              <div className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse shadow-[0_0_8px_#10b981]" />
                <span className="text-white font-bold">● LIVE TELEMETRY</span>
                <span className="text-zinc-500">Updated {Math.round((new Date().getTime() - lastRefreshed.getTime()) / 1000)}s ago</span>
              </div>

              {/* Time Window Switcher */}
              <div className="flex items-center gap-1.5">
                {(["today", "7d", "30d"] as const).map((tw) => (
                  <button
                    key={tw}
                    onClick={() => {
                      if (tw !== timeframe) {
                        setLoading(true);
                        setTimeframe(tw);
                      }
                    }}
                    className={cn(
                      "px-3 py-1 rounded-lg text-xs font-mono uppercase transition-all cursor-pointer",
                      timeframe === tw
                        ? "bg-[#C7F36B] text-[#07080a] font-bold shadow-[0_0_10px_rgba(199,243,107,0.4)]"
                        : "bg-white/[0.04] text-zinc-400 hover:text-white border border-white/[0.06]"
                    )}
                  >
                    {tw}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 font-mono">
              <div className="p-5 rounded-2xl bg-[#0c1017] border border-white/[0.08] shadow-xl">
                <span className="text-[10px] text-zinc-500 uppercase font-semibold">Live Transactions</span>
                <p className="text-2xl sm:text-3xl font-bold text-white my-1">{live?.today_transactions ?? 0}</p>
                <span className="text-[11px] text-zinc-400">n = {live?.today_transactions ?? 0} ({timeframe})</span>
              </div>
              <div className="p-5 rounded-2xl bg-[#0c1017] border border-white/[0.08] shadow-xl">
                <span className="text-[10px] text-zinc-500 uppercase font-semibold">Auto-Approved</span>
                <p className="text-2xl sm:text-3xl font-bold text-emerald-400 my-1">{live?.today_approved ?? 0}</p>
                <span className="text-[11px] text-zinc-400">Frictionless pass</span>
              </div>
              <div className="p-5 rounded-2xl bg-[#0c1017] border border-white/[0.08] shadow-xl">
                <span className="text-[10px] text-zinc-500 uppercase font-semibold">Under Review / Cases</span>
                <p className="text-2xl sm:text-3xl font-bold text-amber-400 my-1">{live?.today_review ?? 0}</p>
                <span className="text-[11px] text-zinc-400">Triage escalated</span>
              </div>
              <div className="p-5 rounded-2xl bg-[#0c1017] border border-white/[0.08] shadow-xl">
                <span className="text-[10px] text-zinc-500 uppercase font-semibold">Mean / P95 Latency</span>
                <p className="text-2xl sm:text-3xl font-bold text-[#C7F36B] my-1">
                  {fmtMs(live?.mean_latency_ms)} / {fmtMs(live?.p95_latency_ms)} ms
                </p>
                <span className="text-[11px] text-zinc-400">End-to-end (n = {live?.today_transactions ?? 0})</span>
              </div>
            </div>

            {/* Live Visual Charts Row */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* Live Area Latency Trend */}
              <div className="lg:col-span-8 p-6 rounded-2xl bg-[#0c1017] border border-white/[0.08] shadow-2xl">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h3 className="text-sm font-bold text-white font-sans">Live Pipeline Latency Trend (ms)</h3>
                    <p className="text-xs text-zinc-400 font-mono">End-to-end processing times across recent transactions</p>
                  </div>
                  <span className="text-xs font-mono px-2.5 py-1 rounded bg-white/[0.04] border border-white/[0.08] text-[#C7F36B]">
                    Live Telemetry
                  </span>
                </div>

                <div className="h-[200px] w-full">
                  {!hasLatencyTrend ? (
                    <div className="h-full flex items-center justify-center text-xs font-mono text-zinc-500">No data yet</div>
                  ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={liveHourlyTrend} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                      <defs>
                        <linearGradient id="liveLatencyGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#3395ff" stopOpacity={0.4} />
                          <stop offset="95%" stopColor="#3395ff" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.03)" />
                      <XAxis dataKey="hour" stroke="#64748b" fontSize={10} font-family="monospace" />
                      <YAxis stroke="#64748b" fontSize={10} font-family="monospace" unit="ms" />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#07080a",
                          borderColor: "rgba(51, 149, 255, 0.4)",
                          borderRadius: "10px",
                          fontFamily: "monospace",
                          fontSize: "11px",
                        }}
                      />
                      <Area type="monotone" dataKey="p95" name="Latency (ms)" stroke="#3395ff" strokeWidth={2} fillOpacity={1} fill="url(#liveLatencyGrad)" />
                    </AreaChart>
                  </ResponsiveContainer>
                  )}
                </div>
              </div>

              {/* Live Decision Routing Breakdown */}
              <div className="lg:col-span-4 p-6 rounded-2xl bg-[#0c1017] border border-white/[0.08] shadow-2xl flex flex-col justify-between">
                <div>
                  <h3 className="text-sm font-bold text-white font-sans mb-1">Decision Routing</h3>
                  <p className="text-xs text-zinc-400 font-mono mb-2">Live transaction triage</p>
                </div>

                <div className="h-[170px] w-full relative flex items-center justify-center">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={liveDistributionData}
                        dataKey="value"
                        nameKey="name"
                        cx="50%"
                        cy="50%"
                        innerRadius={45}
                        outerRadius={70}
                        paddingAngle={5}
                      >
                        {liveDistributionData.map((entry, index) => (
                          <Cell key={`live-pie-${index}`} fill={entry.color} />
                        ))}
                      </Pie>
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#07080a",
                          borderColor: "rgba(199, 243, 107, 0.4)",
                          borderRadius: "10px",
                          fontFamily: "monospace",
                          fontSize: "11px",
                        }}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                  <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                    <span className="text-lg font-bold font-mono text-white">{liveTotal}</span>
                    <span className="text-[9px] font-mono text-zinc-500 uppercase">Live Cases</span>
                  </div>
                </div>

                <div className="space-y-1.5 text-[10px] font-mono text-zinc-400 pt-2 border-t border-white/[0.06]">
                  {liveDistributionData.map((d, i) => (
                    <div key={i} className="flex items-center justify-between">
                      <div className="flex items-center gap-1.5">
                        <span className="w-2 h-2 rounded-full" style={{ backgroundColor: d.color }} />
                        <span>{d.name}</span>
                      </div>
                      <span className="font-bold text-white">{d.value}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="p-6 rounded-2xl bg-[#0c1017] border border-white/[0.08] shadow-xl flex items-start gap-3 text-xs text-zinc-400 font-mono">
              <Info className="w-4 h-4 text-[#3395ff] flex-shrink-0 mt-0.5" />
              <div>
                <span className="text-white font-bold block mb-0.5 uppercase">Model Inference vs. End-to-End Pipeline</span>
                <p className="font-sans text-zinc-300 leading-relaxed">
                  LightGBM model booster execution is <strong>&lt; 1.0 ms</strong>. Observed end-to-end latency reflects single-pass 492-feature preprocessing, TreeSHAP local attribution, PostgreSQL persistence, and API serialization under current live workloads.
                </p>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
