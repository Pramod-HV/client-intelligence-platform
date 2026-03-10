import { useEffect, useState } from "react";
import Link from "next/link";
import {
  CheckCircle, AlertTriangle, Clock, XCircle,
  Mail, BarChart2, Zap, RefreshCw, ChevronRight,
  Send, LayoutDashboard, TrendingUp
} from "lucide-react";

interface Project {
  id: string; created_at: string; project_title: string;
  client_name: string; client_email: string; client_industry: string;
  budget_usd: number; timeline_weeks: number; risk_score: number;
  risk_label: string; complexity: string; status: string;
  proposal_sent: number; proposal_sent_at: string; notes: string;
}

interface Stats {
  total: number; accepted: number; review_required: number;
  pending: number; proposals_sent: number; avg_risk_score: number;
}

const STATUS_META: Record<string, { label: string; color: string; icon: any }> = {
  accepted:        { label: "Accepted",     color: "bg-green-100 text-green-700",  icon: CheckCircle   },
  review_required: { label: "Needs Review", color: "bg-red-100 text-red-700",      icon: AlertTriangle },
  pending:         { label: "Pending",      color: "bg-yellow-100 text-yellow-700", icon: Clock        },
  rejected:        { label: "Rejected",     color: "bg-gray-100 text-gray-500",    icon: XCircle       },
};

const RISK_COLOR: Record<string, string> = {
  low:    "text-green-600 bg-green-50",
  medium: "text-yellow-600 bg-yellow-50",
  high:   "text-red-600 bg-red-50",
};

function formatDate(iso: string) {
  if (!iso) return "—";
  // Append Z so browser treats stored UTC string correctly
  const utcStr = iso.endsWith("Z") || iso.includes("+") ? iso : iso + "Z";
  return new Date(utcStr).toLocaleString("en-IN", {
    month: "short", day: "numeric", year: "numeric",
    hour: "2-digit", minute: "2-digit", hour12: true,
    timeZone: "Asia/Kolkata",
  });
}

export default function Dashboard() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [stats, setStats]       = useState<Stats | null>(null);
  const [loading, setLoading]   = useState(true);
  const [filter, setFilter]     = useState("all");
  const [actionLoading, setActionLoading] = useState<string | null>(null);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [sRes, pRes] = await Promise.all([
        fetch("/api/v1/dashboard/stats"),
        fetch(`/api/v1/dashboard/projects${filter !== "all" ? `?status=${filter}` : ""}`),
      ]);
      setStats(await sRes.json());
      const { projects: p } = await pRes.json();
      setProjects(p || []);
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  };

  useEffect(() => { fetchData(); }, [filter]);

  const handleAccept = async (project: Project) => {
    const email = project.client_email ||
      prompt(`Enter client email to send proposal for "${project.project_title}":`);
    if (!email) return;
    setActionLoading(project.id);
    try {
      const res = await fetch(
        `/api/v1/dashboard/projects/${project.id}/accept?client_email=${encodeURIComponent(email)}`,
        { method: "POST" }
      );
      const data = await res.json();
      alert(data.email_sent
        ? `Proposal sent to ${email}`
        : `Project accepted. Email not sent (Gmail not configured in .env).`
      );
      fetchData();
    } finally { setActionLoading(null); }
  };

  const handleReject = async (project: Project) => {
    if (!confirm(`Reject "${project.project_title}"?`)) return;
    setActionLoading(project.id);
    try {
      await fetch(`/api/v1/dashboard/projects/${project.id}/reject`, { method: "POST" });
      fetchData();
    } finally { setActionLoading(null); }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="bg-white border-b border-gray-200 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Link href="/" className="flex items-center gap-2">
              <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center">
                <Zap size={16} className="text-white" />
              </div>
              <span className="font-bold text-gray-900 text-sm">Client Intelligence Platform</span>
            </Link>
            <span className="text-gray-300">|</span>
            <div className="flex items-center gap-1.5 text-gray-600 text-sm font-medium">
              <LayoutDashboard size={14} /> Dashboard
            </div>
            <span className="text-gray-300">|</span>
            <Link href="/analytics"
              className="flex items-center gap-1.5 text-gray-500 hover:text-indigo-600 text-sm font-medium transition-colors">
              <BarChart2 size={14} /> Analytics
            </Link>
          </div>
          <div className="flex items-center gap-3">
            <button onClick={fetchData}
              className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700 px-3 py-1.5 rounded-lg hover:bg-gray-100 transition-colors">
              <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Refresh
            </button>
            <Link href="/"
              className="bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium px-4 py-2 rounded-lg transition-colors flex items-center gap-1.5">
              <Zap size={14} /> New Analysis
            </Link>
          </div>
        </div>
      </nav>

      <main className="max-w-7xl mx-auto px-6 py-8 space-y-6">

        {/* Stats */}
        {stats && (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
            {[
              { label: "Total",          value: stats.total,            icon: BarChart2,    color: "text-gray-600"  },
              { label: "Auto-Accepted",  value: stats.accepted,         icon: CheckCircle,  color: "text-green-600" },
              { label: "Needs Review",   value: stats.review_required,  icon: AlertTriangle,color: "text-red-600"   },
              { label: "Pending",        value: stats.pending,          icon: Clock,        color: "text-yellow-600"},
              { label: "Proposals Sent", value: stats.proposals_sent,   icon: Send,         color: "text-brand-600" },
              { label: "Avg Risk",       value: `${stats.avg_risk_score}%`, icon: TrendingUp, color: "text-purple-600"},
            ].map(s => (
              <div key={s.label} className="bg-white rounded-xl border border-gray-100 p-4 text-center shadow-sm">
                <s.icon className={`w-5 h-5 ${s.color} mx-auto mb-2`} />
                <p className="text-xl font-bold text-gray-900">{s.value}</p>
                <p className="text-xs text-gray-400 mt-0.5">{s.label}</p>
              </div>
            ))}
          </div>
        )}

        {/* Gmail notice if not configured */}
        <div className="bg-blue-50 border border-blue-200 rounded-xl p-4 flex items-start gap-3">
          <Mail size={16} className="text-blue-500 mt-0.5 flex-shrink-0" />
          <p className="text-blue-700 text-xs leading-relaxed">
            <strong>Gmail Auto-Send:</strong> To automatically email proposals to clients, add{" "}
            <code className="bg-blue-100 px-1 rounded text-blue-800">GMAIL_ADDRESS</code> and{" "}
            <code className="bg-blue-100 px-1 rounded text-blue-800">GMAIL_APP_PASSWORD</code> to{" "}
            <code className="bg-blue-100 px-1 rounded text-blue-800">backend/.env</code>.
            LOW/MEDIUM risk projects auto-send. HIGH risk projects appear here for manual review.
          </p>
        </div>

        {/* Filter tabs */}
        <div className="bg-white rounded-xl border border-gray-100 p-1 flex gap-1 w-fit shadow-sm flex-wrap">
          {[
            { key: "all", label: "All Projects" },
            { key: "review_required", label: "⚠️ Needs Review" },
            { key: "pending", label: "⏳ Pending" },
            { key: "accepted", label: "✅ Accepted" },
            { key: "rejected", label: "❌ Rejected" },
          ].map(f => (
            <button key={f.key} onClick={() => setFilter(f.key)}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                filter === f.key ? "bg-brand-600 text-white shadow-sm" : "text-gray-500 hover:text-gray-800 hover:bg-gray-50"
              }`}>
              {f.label}
            </button>
          ))}
        </div>

        {/* Table */}
        <div className="bg-white rounded-xl border border-gray-100 shadow-sm overflow-hidden">
          {loading ? (
            <div className="flex items-center justify-center py-16 gap-3 text-gray-400">
              <RefreshCw size={18} className="animate-spin" /> Loading projects...
            </div>
          ) : projects.length === 0 ? (
            <div className="text-center py-16">
              <BarChart2 className="w-10 h-10 text-gray-200 mx-auto mb-3" />
              <p className="text-gray-500 font-medium">No projects yet</p>
              <p className="text-gray-400 text-sm mt-1">Run an analysis to see projects here</p>
              <Link href="/" className="mt-4 inline-flex items-center gap-2 bg-brand-600 text-white text-sm font-medium px-4 py-2 rounded-lg hover:bg-brand-700 transition-colors">
                <Zap size={14} /> New Analysis
              </Link>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-gray-100 bg-gray-50">
                    {["Project", "Client", "Budget", "Risk", "Status", "Submitted", "Actions"].map(h => (
                      <th key={h} className="text-left text-xs font-semibold text-gray-500 px-4 py-3 uppercase tracking-wider whitespace-nowrap">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-50">
                  {projects.map(p => {
                    const sm = STATUS_META[p.status] || STATUS_META.pending;
                    const SI = sm.icon;
                    const isActioning = actionLoading === p.id;
                    return (
                      <tr key={p.id} className="hover:bg-gray-50 transition-colors">
                        <td className="px-4 py-3">
                          <p className="font-semibold text-sm text-gray-900 max-w-[180px] truncate">{p.project_title}</p>
                          <p className="text-xs text-gray-400 font-mono">{p.id}</p>
                        </td>
                        <td className="px-4 py-3">
                          <p className="text-sm text-gray-700">{p.client_name || "—"}</p>
                          {p.client_email && <p className="text-xs text-gray-400 truncate max-w-[140px]">{p.client_email}</p>}
                        </td>
                        <td className="px-4 py-3">
                          <p className="text-sm font-medium text-gray-900">${Number(p.budget_usd || 0).toLocaleString("en-US")}</p>
                          <p className="text-xs text-gray-400">{p.timeline_weeks}w</p>
                        </td>
                        <td className="px-4 py-3">
                          <span className={`inline-flex items-center gap-1 text-xs font-bold px-2 py-1 rounded-full ${RISK_COLOR[p.risk_label] || "text-gray-600 bg-gray-100"}`}>
                            {Math.round((p.risk_score || 0) * 100)}% {(p.risk_label || "").toUpperCase()}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <span className={`inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-1 rounded-full ${sm.color}`}>
                            <SI size={11} /> {sm.label}
                          </span>
                          {p.proposal_sent === 1 && (
                            <p className="text-xs text-green-500 mt-0.5 flex items-center gap-1"><Mail size={10} /> Proposal sent</p>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <p className="text-xs text-gray-500 whitespace-nowrap">{formatDate(p.created_at)}</p>
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex items-center gap-2">
                            {["pending", "review_required"].includes(p.status) && (
                              <button onClick={() => handleAccept(p)} disabled={isActioning}
                                className="flex items-center gap-1 bg-green-600 hover:bg-green-700 disabled:opacity-50 text-white text-xs font-semibold px-2.5 py-1.5 rounded-lg transition-colors whitespace-nowrap">
                                {isActioning ? <RefreshCw size={11} className="animate-spin" /> : <Send size={11} />}
                                Accept & Send
                              </button>
                            )}
                            {["pending", "review_required"].includes(p.status) && (
                              <button onClick={() => handleReject(p)} disabled={isActioning}
                                className="flex items-center gap-1 border border-gray-200 hover:border-red-300 hover:text-red-600 text-gray-500 text-xs font-medium px-2 py-1.5 rounded-lg transition-colors">
                                <XCircle size={11} /> Reject
                              </button>
                            )}
                            {p.status === "accepted" && p.proposal_sent === 1 && (
                              <span className="text-xs text-gray-400 flex items-center gap-1">
                                <CheckCircle size={11} className="text-green-500" /> Done
                              </span>
                            )}
                            {p.status === "accepted" && !p.proposal_sent && (
                              <button onClick={() => handleAccept(p)}
                                className="text-xs text-brand-600 hover:text-brand-700 flex items-center gap-1">
                                <Send size={11} /> Send proposal
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <p className="text-xs text-gray-400 text-center pb-4">
          LOW/MEDIUM risk → auto-accepted & emailed when Gmail is configured ·
          HIGH risk → appears here for manual review
        </p>
      </main>
    </div>
  );
}