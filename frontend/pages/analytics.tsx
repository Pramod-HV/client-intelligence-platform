/**
 * Analytics Dashboard — CIP
 * Charts: Risk Distribution, Win Rate Trend, Budget by Industry,
 *         Project Volume, Top Industries, Summary Stats
 * Route: /analytics
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  PieChart, Pie, Cell, LineChart, Line, ResponsiveContainer,
  AreaChart, Area,
} from "recharts";
import {
  TrendingUp, BarChart2, PieChart as PieIcon,
  RefreshCw, Cpu, LayoutDashboard, AlertTriangle,
  CheckCircle, DollarSign, Clock, Users,
} from "lucide-react";

// ── Types ─────────────────────────────────────────────────────────────

interface ChartData {
  risk_distribution: Record<string, number>;
  status_distribution: Record<string, number>;
  budget_by_industry: { industry: string; avg_budget: number; count: number }[];
  projects_over_time: { date: string; count: number }[];
  win_rate_trend: { week: string; total: number; accepted: number; win_rate: number }[];
  top_industries: { industry: string; count: number; avg_risk: number }[];
  summary_stats: {
    avg_budget: number; avg_timeline: number; avg_team: number;
    max_budget: number; min_budget: number;
  };
}

interface RetrainResult {
  success: boolean;
  real_samples_used: number;
  total_training_samples: number;
  new_accuracy: number;
  old_accuracy: number | null;
  improvement_pct: number | null;
  message: string;
}

// ── Color Palettes ────────────────────────────────────────────────────

const RISK_COLORS   = { low: "#10B981", medium: "#F59E0B", high: "#EF4444", unknown: "#94A3B8" };
const STATUS_COLORS = { accepted: "#10B981", pending: "#F59E0B", review_required: "#EF4444", rejected: "#94A3B8" };
const CHART_COLORS  = ["#3B4FE4", "#8B5CF6", "#06B6D4", "#F59E0B", "#10B981", "#EF4444", "#EC4899", "#F97316"];

// ── Helpers ───────────────────────────────────────────────────────────

const fmt = (n: number) =>
  n >= 1000000 ? `$${(n / 1000000).toFixed(1)}M`
  : n >= 1000  ? `$${(n / 1000).toFixed(0)}K`
  : `$${n?.toLocaleString() ?? 0}`;

const CustomTooltip = ({ active, payload, label }: any) => {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-white border border-gray-200 rounded-xl shadow-lg p-3 text-sm">
      <p className="font-semibold text-gray-700 mb-1">{label}</p>
      {payload.map((p: any, i: number) => (
        <p key={i} style={{ color: p.color }} className="font-medium">
          {p.name}: {typeof p.value === "number" && p.name?.includes("budget")
            ? fmt(p.value) : p.value}
        </p>
      ))}
    </div>
  );
};

// ── Main Page ─────────────────────────────────────────────────────────

export default function Analytics() {
  const [data, setData]             = useState<ChartData | null>(null);
  const [loading, setLoading]       = useState(true);
  const [retraining, setRetraining] = useState(false);
  const [retrainResult, setRetrainResult] = useState<RetrainResult | null>(null);
  const [error, setError]           = useState("");

  const fetchCharts = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetch("/api/v1/dashboard/charts");
      if (!res.ok) throw new Error("Failed to fetch chart data");
      setData(await res.json());
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleRetrain = async () => {
    setRetraining(true);
    setRetrainResult(null);
    try {
      const res = await fetch("/api/v1/dashboard/retrain-risk-model", { method: "POST" });
      const result = await res.json();
      setRetrainResult(result);
    } catch (e: any) {
      setRetrainResult({ success: false, message: e.message } as any);
    } finally {
      setRetraining(false);
    }
  };

  useEffect(() => { fetchCharts(); }, []);

  // ── Derived chart data ──────────────────────────────────────────────

  const riskPieData = data ? Object.entries(data.risk_distribution).map(([k, v]) => ({
    name: k.charAt(0).toUpperCase() + k.slice(1), value: v,
    color: RISK_COLORS[k as keyof typeof RISK_COLORS] ?? "#94A3B8",
  })) : [];

  const statusPieData = data ? Object.entries(data.status_distribution).map(([k, v]) => ({
    name: k.replace("_", " ").replace(/\b\w/g, l => l.toUpperCase()), value: v,
    color: STATUS_COLORS[k as keyof typeof STATUS_COLORS] ?? "#94A3B8",
  })) : [];

  const totalProjects = riskPieData.reduce((s, d) => s + d.value, 0);
  const winRate = data?.win_rate_trend?.length
    ? data.win_rate_trend[data.win_rate_trend.length - 1]?.win_rate ?? 0 : 0;

  // ── Loading / Error ─────────────────────────────────────────────────

  if (loading) return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center">
      <div className="text-center">
        <div className="w-12 h-12 border-4 border-indigo-500 border-t-transparent rounded-full animate-spin mx-auto mb-4" />
        <p className="text-gray-500 font-medium">Loading analytics…</p>
      </div>
    </div>
  );

  if (error) return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center">
      <div className="text-center">
        <AlertTriangle className="w-12 h-12 text-red-400 mx-auto mb-4" />
        <p className="text-red-600 font-medium">{error}</p>
        <button onClick={fetchCharts} className="mt-4 px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm">
          Retry
        </button>
      </div>
    </div>
  );

  const s = data?.summary_stats;

  return (
    <div className="min-h-screen bg-gray-50">

      {/* ── Nav ── */}
      <nav className="bg-white border-b border-gray-200 px-6 py-4 flex items-center justify-between sticky top-0 z-10 shadow-sm">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-indigo-600 rounded-lg flex items-center justify-center">
            <BarChart2 className="w-5 h-5 text-white" />
          </div>
          <span className="font-bold text-gray-900 text-lg">CIP Analytics</span>
        </div>
        <div className="flex items-center gap-3">
          <Link href="/dashboard"
            className="flex items-center gap-2 text-sm text-gray-600 hover:text-indigo-600 transition-colors">
            <LayoutDashboard className="w-4 h-4" /> Dashboard
          </Link>
          <button onClick={fetchCharts}
            className="flex items-center gap-2 text-sm bg-gray-100 hover:bg-gray-200 text-gray-700 px-3 py-2 rounded-lg transition-colors">
            <RefreshCw className="w-4 h-4" /> Refresh
          </button>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-6 py-8">

        {/* ── Summary KPIs ── */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
          {[
            { label: "Total Projects",    value: totalProjects,                icon: BarChart2,    color: "bg-indigo-50 text-indigo-600",  fmt: (v: number) => v },
            { label: "Avg Budget",        value: s?.avg_budget ?? 0,           icon: DollarSign,   color: "bg-green-50 text-green-600",    fmt: fmt },
            { label: "Avg Timeline",      value: s?.avg_timeline ?? 0,         icon: Clock,        color: "bg-yellow-50 text-yellow-600",  fmt: (v: number) => `${v}w` },
            { label: "Win Rate (latest)", value: winRate,                      icon: TrendingUp,   color: "bg-purple-50 text-purple-600",  fmt: (v: number) => `${v}%` },
          ].map(({ label, value, icon: Icon, color, fmt: f }) => (
            <div key={label} className="bg-white rounded-2xl p-5 shadow-sm border border-gray-100">
              <div className={`w-10 h-10 rounded-xl flex items-center justify-center mb-3 ${color}`}>
                <Icon className="w-5 h-5" />
              </div>
              <p className="text-2xl font-bold text-gray-900">{f(value as number)}</p>
              <p className="text-sm text-gray-500 mt-1">{label}</p>
            </div>
          ))}
        </div>

        {/* ── Row 1: Risk Pie + Status Pie ── */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">

          {/* Risk Distribution */}
          <div className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
            <div className="flex items-center gap-2 mb-6">
              <PieIcon className="w-5 h-5 text-indigo-500" />
              <h3 className="font-semibold text-gray-800">Risk Distribution</h3>
            </div>
            {riskPieData.length === 0 ? (
              <div className="h-48 flex items-center justify-center text-gray-400 text-sm">No data yet</div>
            ) : (
              <div className="flex items-center gap-4">
                <ResponsiveContainer width="60%" height={200}>
                  <PieChart>
                    <Pie data={riskPieData} cx="50%" cy="50%" innerRadius={55} outerRadius={85}
                      paddingAngle={3} dataKey="value">
                      {riskPieData.map((entry, i) => (
                        <Cell key={i} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
                <div className="flex flex-col gap-3">
                  {riskPieData.map((d) => (
                    <div key={d.name} className="flex items-center gap-2">
                      <div className="w-3 h-3 rounded-full" style={{ backgroundColor: d.color }} />
                      <span className="text-sm text-gray-600">{d.name}</span>
                      <span className="text-sm font-bold text-gray-800 ml-auto pl-4">{d.value}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Status Distribution */}
          <div className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
            <div className="flex items-center gap-2 mb-6">
              <CheckCircle className="w-5 h-5 text-green-500" />
              <h3 className="font-semibold text-gray-800">Project Status</h3>
            </div>
            {statusPieData.length === 0 ? (
              <div className="h-48 flex items-center justify-center text-gray-400 text-sm">No data yet</div>
            ) : (
              <div className="flex items-center gap-4">
                <ResponsiveContainer width="60%" height={200}>
                  <PieChart>
                    <Pie data={statusPieData} cx="50%" cy="50%" innerRadius={55} outerRadius={85}
                      paddingAngle={3} dataKey="value">
                      {statusPieData.map((entry, i) => (
                        <Cell key={i} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
                <div className="flex flex-col gap-3">
                  {statusPieData.map((d) => (
                    <div key={d.name} className="flex items-center gap-2">
                      <div className="w-3 h-3 rounded-full" style={{ backgroundColor: d.color }} />
                      <span className="text-sm text-gray-600">{d.name}</span>
                      <span className="text-sm font-bold text-gray-800 ml-auto pl-4">{d.value}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* ── Row 2: Win Rate Trend ── */}
        <div className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 mb-6">
          <div className="flex items-center gap-2 mb-6">
            <TrendingUp className="w-5 h-5 text-indigo-500" />
            <h3 className="font-semibold text-gray-800">Win Rate Trend (last 8 weeks)</h3>
          </div>
          {!data?.win_rate_trend?.length ? (
            <div className="h-48 flex items-center justify-center text-gray-400 text-sm">
              Not enough data yet — win rate appears after first accepted project
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={220}>
              <AreaChart data={data.win_rate_trend} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
                <defs>
                  <linearGradient id="winGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#3B4FE4" stopOpacity={0.2} />
                    <stop offset="95%" stopColor="#3B4FE4" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" />
                <XAxis dataKey="week" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11 }} />
                <Tooltip content={<CustomTooltip />} />
                <Area type="monotone" dataKey="win_rate" name="Win Rate %"
                  stroke="#3B4FE4" fill="url(#winGrad)" strokeWidth={2.5} dot={{ r: 4 }} />
                <Line type="monotone" dataKey="total" name="Total Projects"
                  stroke="#94A3B8" strokeWidth={1.5} strokeDasharray="4 4" dot={false} />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* ── Row 3: Budget by Industry + Projects Over Time ── */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">

          {/* Avg Budget by Industry */}
          <div className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
            <div className="flex items-center gap-2 mb-6">
              <DollarSign className="w-5 h-5 text-green-500" />
              <h3 className="font-semibold text-gray-800">Avg Budget by Industry</h3>
            </div>
            {!data?.budget_by_industry?.length ? (
              <div className="h-48 flex items-center justify-center text-gray-400 text-sm">No data yet</div>
            ) : (
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={data.budget_by_industry} layout="vertical"
                  margin={{ top: 0, right: 20, left: 60, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" horizontal={false} />
                  <XAxis type="number" tickFormatter={(v) => fmt(v)} tick={{ fontSize: 10 }} />
                  <YAxis type="category" dataKey="industry" tick={{ fontSize: 11 }} width={80} />
                  <Tooltip formatter={(v: number) => [fmt(v), "Avg Budget"]} />
                  <Bar dataKey="avg_budget" name="Avg Budget" radius={[0, 6, 6, 0]}>
                    {data.budget_by_industry.map((_, i) => (
                      <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>

          {/* Projects Over Time */}
          <div className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
            <div className="flex items-center gap-2 mb-6">
              <BarChart2 className="w-5 h-5 text-purple-500" />
              <h3 className="font-semibold text-gray-800">Project Volume (last 30 days)</h3>
            </div>
            {!data?.projects_over_time?.length ? (
              <div className="h-48 flex items-center justify-center text-gray-400 text-sm">No data yet</div>
            ) : (
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={data.projects_over_time} margin={{ top: 0, right: 10, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }}
                    tickFormatter={(v) => v?.slice(5)} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip content={<CustomTooltip />} />
                  <Bar dataKey="count" name="Projects" fill="#8B5CF6" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* ── Row 4: Top Industries ── */}
        <div className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 mb-6">
          <div className="flex items-center gap-2 mb-6">
            <Users className="w-5 h-5 text-indigo-500" />
            <h3 className="font-semibold text-gray-800">Top Industries by Project Count</h3>
          </div>
          {!data?.top_industries?.length ? (
            <div className="h-32 flex items-center justify-center text-gray-400 text-sm">No data yet</div>
          ) : (
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              {data.top_industries.map((ind, i) => (
                <div key={ind.industry}
                  className="rounded-xl p-4 border border-gray-100 bg-gray-50 hover:bg-indigo-50 transition-colors">
                  <div className="flex items-center gap-2 mb-2">
                    <div className="w-3 h-3 rounded-full" style={{ backgroundColor: CHART_COLORS[i % CHART_COLORS.length] }} />
                    <span className="text-xs font-semibold text-gray-500 uppercase tracking-wide">
                      {ind.industry}
                    </span>
                  </div>
                  <p className="text-2xl font-bold text-gray-900">{ind.count}</p>
                  <p className="text-xs text-gray-500 mt-1">Avg risk: {ind.avg_risk}%</p>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* ── Row 5: AI Model Retraining ── */}
        <div className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-2">
              <Cpu className="w-5 h-5 text-indigo-500" />
              <h3 className="font-semibold text-gray-800">AI Risk Model — Retrain on Real Data</h3>
            </div>
            <button onClick={handleRetrain} disabled={retraining}
              className="flex items-center gap-2 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50
                         text-white text-sm font-medium px-4 py-2 rounded-xl transition-colors">
              {retraining
                ? <><div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" /> Training…</>
                : <><Cpu className="w-4 h-4" /> Retrain Model</>}
            </button>
          </div>

          <p className="text-sm text-gray-500 mb-4">
            Blend your real accepted/rejected project history with synthetic training data so the AI learns from your actual decisions.
            Run this periodically as your project database grows.
          </p>

          {retrainResult && (
            <div className={`rounded-xl p-4 mt-2 border ${retrainResult.success
              ? "bg-green-50 border-green-200" : "bg-red-50 border-red-200"}`}>
              <div className="flex items-center gap-2 mb-2">
                {retrainResult.success
                  ? <CheckCircle className="w-4 h-4 text-green-600" />
                  : <AlertTriangle className="w-4 h-4 text-red-600" />}
                <span className={`text-sm font-semibold ${retrainResult.success ? "text-green-700" : "text-red-700"}`}>
                  {retrainResult.success ? "Retrain Complete" : "Retrain Failed"}
                </span>
              </div>
              <p className="text-sm text-gray-700">{retrainResult.message}</p>
              {retrainResult.success && (
                <div className="grid grid-cols-3 gap-4 mt-3">
                  {[
                    { label: "Real Samples", value: retrainResult.real_samples_used },
                    { label: "New Accuracy",  value: `${retrainResult.new_accuracy}%` },
                    { label: "Improvement",   value: retrainResult.improvement_pct != null
                        ? `${retrainResult.improvement_pct > 0 ? "+" : ""}${retrainResult.improvement_pct}%`
                        : "—" },
                  ].map(({ label, value }) => (
                    <div key={label} className="bg-white rounded-lg p-3 text-center border border-gray-100">
                      <p className="text-lg font-bold text-gray-900">{value}</p>
                      <p className="text-xs text-gray-500">{label}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

      </div>
    </div>
  );
}