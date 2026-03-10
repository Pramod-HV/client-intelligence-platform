import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';
import Link from 'next/link';
import {
  Brain, Shield, Code2, FileText, ArrowLeft, CheckCircle,
  AlertTriangle, TrendingUp, TrendingDown, Clock, Users,
  DollarSign, ChevronRight, BookOpen, Zap, Download, BarChart2,
  Minus, Info, Target, Award
} from 'lucide-react';
import {
  RadialBarChart, RadialBar, ResponsiveContainer,
  BarChart, Bar, XAxis, YAxis, Tooltip, Cell,
  LineChart, Line, CartesianGrid, Legend
} from 'recharts';

type AnalysisResult = any;

// ─────────────────────────────────────────────
// Helpers
// ─────────────────────────────────────────────

const riskColor = (label: string) => ({
  low:    'text-green-700 bg-green-50 border-green-200',
  medium: 'text-yellow-700 bg-yellow-50 border-yellow-200',
  high:   'text-red-700 bg-red-50 border-red-200',
}[label] ?? 'text-gray-700 bg-gray-50 border-gray-200');

const riskBarColor = (label: string) => ({
  low:    '#22c55e',
  medium: '#f59e0b',
  high:   '#ef4444',
}[label] ?? '#94a3b8');

const complexityBadge = (level: string) => ({
  low:    'badge-low',
  medium: 'badge-medium',
  high:   'badge-high',
}[level] ?? 'badge-medium');

// ─────────────────────────────────────────────
// Risk Explainer (SHAP-style feature bars)
// ─────────────────────────────────────────────

function RiskExplainer({ explanation }: { explanation: any[] }) {
  if (!explanation?.length) return null;

  const max = Math.max(...explanation.map((f) => Math.abs(f.contribution)));

  return (
    <div className="bg-white rounded-2xl border border-gray-100 p-6 mt-6">
      <div className="flex items-center gap-2 mb-1">
        <Info className="w-4 h-4 text-brand-500" />
        <h3 className="font-bold text-gray-900">Why this risk score?</h3>
      </div>
      <p className="text-xs text-gray-400 mb-5">
        Feature contributions to the ML prediction — wider bar = stronger influence
      </p>

      <div className="space-y-3">
        {explanation.map((f: any, i: number) => {
          const pct = Math.round((Math.abs(f.contribution) / max) * 100);
          const isRisk = f.direction === 'risk';
          return (
            <div key={i}>
              <div className="flex justify-between items-center text-sm mb-1">
                <span className="text-gray-700 font-medium">{f.feature}</span>
                <span className={`font-bold tabular-nums ${isRisk ? 'text-red-500' : 'text-green-500'}`}>
                  {isRisk ? '+' : ''}{(f.contribution * 100).toFixed(1)}%
                </span>
              </div>
              <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-700 ease-out ${
                    isRisk
                      ? 'bg-gradient-to-r from-orange-400 to-red-500'
                      : 'bg-gradient-to-r from-green-400 to-emerald-500'
                  }`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>

      <div className="flex items-center gap-4 mt-4 pt-4 border-t border-gray-100">
        <div className="flex items-center gap-1.5">
          <div className="w-3 h-2 rounded-sm bg-gradient-to-r from-orange-400 to-red-500" />
          <span className="text-xs text-gray-400">Increases risk</span>
        </div>
        <div className="flex items-center gap-1.5">
          <div className="w-3 h-2 rounded-sm bg-gradient-to-r from-green-400 to-emerald-500" />
          <span className="text-xs text-gray-400">Reduces risk</span>
        </div>
      </div>
    </div>
  );
}

// ─────────────────────────────────────────────
// Benchmark Panel
// ─────────────────────────────────────────────

function BenchmarkPanel({ benchmark }: { benchmark: any }) {
  if (!benchmark) return null;

  const {
    market_min, market_max, our_budget, variance_pct,
    positioning_label, competitors, insight,
    our_daily_rate, market_daily_rate,
  } = benchmark;

  const barMin  = market_min * 0.45;
  const barMax  = market_max * 1.55;
  const range   = barMax - barMin;
  const ourPct  = Math.min(95, Math.max(3, ((our_budget  - barMin) / range) * 100));
  const minPct  = Math.min(90, Math.max(3, ((market_min  - barMin) / range) * 100));
  const maxPct  = Math.min(95, Math.max(3, ((market_max  - barMin) / range) * 100));

  const isBelow  = variance_pct < -5;
  const isAbove  = variance_pct >  5;
  const TrendIcon = isBelow ? TrendingDown : isAbove ? TrendingUp : Minus;
  const trendCls  = isBelow ? 'text-green-600' : isAbove ? 'text-red-500' : 'text-yellow-500';

  // Bar chart data for recharts
  const chartData = [
    ...(competitors || []).map((c: any) => ({
      name: c.name.split(' ').slice(0, 2).join(' '),
      estimate: c.estimate,
      isOurs: false,
    })),
    { name: 'Our Proposal', estimate: our_budget, isOurs: true },
  ];

  return (
    <section id="benchmark" className="scroll-mt-32">
      <div className="card">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-8 h-8 bg-indigo-50 rounded-lg flex items-center justify-center">
            <BarChart2 className="w-4 h-4 text-indigo-600" />
          </div>
          <div>
            <h2 className="section-title mb-0">Market Benchmarking</h2>
            <p className="text-xs text-gray-400">vs. industry rate cards</p>
          </div>
          <div className={`ml-auto flex items-center gap-1 font-bold text-sm ${trendCls}`}>
            <TrendIcon className="w-4 h-4" />
            {variance_pct > 0 ? '+' : ''}{variance_pct}% vs market
          </div>
        </div>

        {/* Positioning bar */}
        <div className="mb-6">
          <p className="text-xs text-gray-500 font-medium mb-2 uppercase tracking-wider">Price Positioning</p>
          <div className="relative h-7 bg-gray-100 rounded-full overflow-visible mb-2">
            {/* Market range band */}
            <div
              className="absolute top-0 h-full bg-indigo-100 rounded-full border border-indigo-200"
              style={{ left: `${minPct}%`, width: `${maxPct - minPct}%` }}
            />
            {/* Market midpoint line */}
            <div
              className="absolute top-0 h-full w-0.5 bg-indigo-300"
              style={{ left: `${(minPct + maxPct) / 2}%` }}
            />
            {/* Our budget marker */}
            <div
              className="absolute -top-1 w-3 h-9 bg-brand-600 rounded-full shadow-lg z-10 transition-all duration-500"
              style={{ left: `calc(${ourPct}% - 6px)` }}
            />
          </div>
          <div className="flex justify-between text-xs text-gray-400">
            <span>${(market_min / 1000).toFixed(0)}k floor</span>
            <span className="text-brand-600 font-bold">Our: ${(our_budget / 1000).toFixed(0)}k</span>
            <span>${(market_max / 1000).toFixed(0)}k ceiling</span>
          </div>
        </div>

        {/* Competitor bar chart */}
        <div className="mb-6">
          <p className="text-xs text-gray-500 font-medium mb-3 uppercase tracking-wider">Competitor Comparison</p>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={chartData} margin={{ top: 4, right: 8, left: 0, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
              <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
              <YAxis
                tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`}
                tick={{ fontSize: 11, fill: '#94a3b8' }}
                axisLine={false} tickLine={false}
              />
              <Tooltip
                formatter={(value: any) => [`$${Number(value).toLocaleString()}`, 'Estimate']}
                contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 12 }}
              />
              <Bar dataKey="estimate" radius={[6, 6, 0, 0]}>
                {chartData.map((entry, index) => (
                  <Cell
                    key={index}
                    fill={entry.isOurs ? '#3B4FE4' : '#e2e8f0'}
                    stroke={entry.isOurs ? '#2d3fcc' : '#cbd5e1'}
                    strokeWidth={1}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Daily rate comparison */}
        <div className="grid grid-cols-2 gap-4 mb-5">
          <div className="bg-gray-50 rounded-xl p-4 text-center">
            <p className="text-xs text-gray-400 mb-1">Our Daily Rate</p>
            <p className="text-xl font-bold text-brand-600">${our_daily_rate?.toLocaleString()}</p>
            <p className="text-xs text-gray-400">per day</p>
          </div>
          <div className="bg-gray-50 rounded-xl p-4 text-center">
            <p className="text-xs text-gray-400 mb-1">Market Daily Rate</p>
            <p className="text-xl font-bold text-gray-700">${market_daily_rate?.toLocaleString()}</p>
            <p className="text-xs text-gray-400">per day</p>
          </div>
        </div>

        {/* Insight */}
        <div className="bg-indigo-50 border border-indigo-100 rounded-xl p-4 flex items-start gap-3">
          <Info className="w-4 h-4 text-indigo-500 mt-0.5 flex-shrink-0" />
          <p className="text-xs text-indigo-700 leading-relaxed">{insight}</p>
        </div>

        {/* Positioning label badge */}
        <div className="mt-4 flex items-center gap-2">
          <Award className="w-4 h-4 text-gray-400" />
          <span className="text-xs text-gray-500">Positioning:</span>
          <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${
            positioning_label === 'competitive' ? 'bg-green-100 text-green-700' :
            positioning_label === 'premium'     ? 'bg-red-100 text-red-700' :
                                                  'bg-blue-100 text-blue-700'
          }`}>
            {positioning_label?.toUpperCase()}
          </span>
        </div>
      </div>
    </section>
  );
}

// ─────────────────────────────────────────────
// PDF Export
// ─────────────────────────────────────────────

async function handleExportPDF(result: any, benchmark: any) {
  try {
    const payload = {
      project_title:  result.state?.project_title  || result.title || 'Project',
      client_name:    result.state?.client_name    || '',
      client_industry:result.state?.client_industry|| '',
      budget_usd:     result.state?.budget_usd     || 0,
      timeline_weeks: result.state?.timeline_weeks || 0,
      team_size:      result.state?.team_size      || 0,
      scope:          result.state?.scope          || result.scope,
      risk:           result.state?.risk           || result.risk,
      architecture:   result.state?.architecture   || result.architecture,
      proposal:       result.state?.proposal       || result.proposal,
      benchmark,
    };

    const res = await fetch('/api/v1/export-pdf', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    if (!res.ok) throw new Error('PDF generation failed');

    const blob = await res.blob();
    const url  = URL.createObjectURL(blob);
    const a    = document.createElement('a');
    a.href     = url;
    a.download = `${(payload.project_title).replace(/\s+/g, '_')}_proposal.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  } catch (e) {
    console.error('PDF export error:', e);
    // Fallback to print
    window.print();
  }
}

// ─────────────────────────────────────────────
// Main Results Page
// ─────────────────────────────────────────────

export default function Results() {
  const router = useRouter();
  const [result, setResult]       = useState<AnalysisResult | null>(null);
  const [activeSection, setActiveSection] = useState('scope');
  const [benchmark, setBenchmark] = useState<any>(null);
  const [explanation, setExplanation] = useState<any[]>([]);
  const [pdfLoading, setPdfLoading] = useState(false);

  useEffect(() => {
    // Support both old key (analysisResult) and new key (cip_analysis_result)
    const stored =
      sessionStorage.getItem('cip_analysis_result') ||
      sessionStorage.getItem('analysisResult');

    if (!stored) {
      router.push('/');
      return;
    }

    const parsed = JSON.parse(stored);
    setResult(parsed);

    // New streaming format wraps data in { state, benchmark, explanation }
    if (parsed.state) {
      setBenchmark(parsed.benchmark || null);
      setExplanation(parsed.explanation || []);
    }
  }, [router]);

  if (!result) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <div className="flex items-center gap-3 text-gray-500">
          <div className="w-5 h-5 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
          Loading analysis...
        </div>
      </div>
    );
  }

  // Normalise data shape — support both old API format and new stream format
  const data = result.state || result;
  const scope        = data.scope        || {};
  const risk         = data.risk         || {};
  const architecture = data.architecture || {};
  const proposal     = data.proposal     || {};
  const similarProjects = data.similar_projects || [];
  const agentTrace   = data.agent_trace  || result.agent_trace || [];
  const projectTitle = data.project_title || result.title || 'Project';
  const projectId    = result.project_id  || data.project_id || '—';
  const processingTime = result.total_ms
    ? `${(result.total_ms / 1000).toFixed(1)}s`
    : result.processing_time_seconds
    ? `${result.processing_time_seconds}s`
    : '—';

  const riskPercent  = Math.round((risk.risk_score || 0) * 100);
  const radialData   = [{ name: 'Risk', value: riskPercent, fill: riskBarColor(risk.risk_label) }];

  const milestones   = proposal.milestones || [];
  const deliverables = scope.key_deliverables || [];

  // Timeline chart data from milestones
  const timelineData = milestones.map((m: any, i: number) => ({
    name: m.phase?.split(' ').slice(0, 2).join(' ') || `Phase ${i + 1}`,
    weeks: m.duration_weeks || 0,
    fill: ['#3B4FE4', '#6366f1', '#8b5cf6', '#a78bfa', '#c4b5fd'][i % 5],
  }));

  const navItems = [
    { id: 'scope',       label: 'Scope',            icon: Brain     },
    { id: 'risk',        label: 'Risk',             icon: Shield    },
    { id: 'architecture',label: 'Architecture',     icon: Code2     },
    { id: 'similar',     label: 'Similar Projects', icon: BookOpen  },
    { id: 'benchmark',   label: 'Benchmarking',     icon: BarChart2 },
    { id: 'proposal',    label: 'Proposal',         icon: FileText  },
  ];

  const scrollTo = (id: string) => {
    setActiveSection(id);
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  const onExportPDF = async () => {
    setPdfLoading(true);
    await handleExportPDF(result, benchmark);
    setPdfLoading(false);
  };

  return (
    <div className="min-h-screen bg-slate-50">

      {/* ── Sticky Header ── */}
      <header className="bg-white border-b border-gray-100 sticky top-0 z-10 shadow-sm">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Link href="/" className="flex items-center gap-2 text-gray-500 hover:text-gray-900 transition-colors">
              <ArrowLeft className="w-4 h-4" />
              <span className="text-sm font-medium">New Analysis</span>
            </Link>
            <div className="w-px h-5 bg-gray-200" />
            <div>
              <h1 className="font-bold text-gray-900 text-base leading-tight">{projectTitle}</h1>
              <p className="text-xs text-gray-400">
                ID: {projectId} · Analyzed in {processingTime}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="hidden sm:flex items-center gap-1.5 text-xs text-gray-500 bg-gray-50 rounded-lg px-3 py-1.5">
              <Zap className="w-3 h-3 text-brand-500" />
              <span className="truncate max-w-xs">
                {agentTrace.join(' → ')}
              </span>
            </div>
            <button
              onClick={onExportPDF}
              disabled={pdfLoading}
              className="flex items-center gap-2 bg-brand-600 hover:bg-brand-700 disabled:opacity-60 text-white text-sm font-medium px-4 py-2 rounded-lg transition-colors"
            >
              {pdfLoading ? (
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
              ) : (
                <Download className="w-4 h-4" />
              )}
              Export PDF
            </button>
          </div>
        </div>

        {/* Tab nav */}
        <div className="max-w-7xl mx-auto px-6 flex gap-0.5 border-t border-gray-50 overflow-x-auto scrollbar-hide">
          {navItems.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => scrollTo(id)}
              className={`flex items-center gap-1.5 px-4 py-3 text-sm font-medium border-b-2 transition-all whitespace-nowrap ${
                activeSection === id
                  ? 'border-brand-600 text-brand-700'
                  : 'border-transparent text-gray-500 hover:text-gray-800'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {label}
            </button>
          ))}
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-8 space-y-8">

        {/* ── Quick Stats ── */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[
            {
              icon: DollarSign,
              label: 'Budget',
              value: data.budget_usd
                ? `$${Number(data.budget_usd).toLocaleString()}`
                : '—',
              color: 'text-green-600',
              bg: 'bg-green-50',
            },
            {
              icon: Clock,
              label: 'Timeline',
              value: data.timeline_weeks ? `${data.timeline_weeks} weeks` : '—',
              color: 'text-blue-600',
              bg: 'bg-blue-50',
            },
            {
              icon: TrendingUp,
              label: 'Complexity',
              value: (scope.complexity_level || '—').toUpperCase(),
              color: 'text-purple-600',
              bg: 'bg-purple-50',
            },
            {
              icon: Users,
              label: 'Phases',
              value: scope.estimated_phases ? `${scope.estimated_phases} phases` : '—',
              color: 'text-orange-600',
              bg: 'bg-orange-50',
            },
          ].map((stat) => (
            <div key={stat.label} className="card flex items-center gap-4">
              <div className={`${stat.color} ${stat.bg} rounded-xl p-2.5 flex-shrink-0`}>
                <stat.icon className="w-5 h-5" />
              </div>
              <div>
                <p className="text-xs text-gray-400">{stat.label}</p>
                <p className="font-bold text-gray-900">{stat.value}</p>
              </div>
            </div>
          ))}
        </div>

        {/* ── Scope Analysis ── */}
        <section id="scope" className="scroll-mt-32">
          <div className="card">
            <div className="flex items-center gap-3 mb-6">
              <div className="w-8 h-8 bg-blue-100 rounded-lg flex items-center justify-center">
                <Brain className="w-4 h-4 text-blue-700" />
              </div>
              <h2 className="section-title mb-0">Scope Analysis</h2>
              <span className={`${complexityBadge(scope.complexity_level)} ml-auto`}>
                {(scope.complexity_level || '—').toUpperCase()} COMPLEXITY
              </span>
            </div>

            <p className="text-gray-700 text-sm leading-relaxed mb-6">
              {scope.scope_summary || scope.summary}
            </p>

            <div>
              <h4 className="text-sm font-semibold text-gray-700 mb-3">Key Deliverables</h4>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {deliverables.map((d: string, i: number) => (
                  <div key={i} className="flex items-start gap-2 text-sm">
                    <CheckCircle className="w-4 h-4 text-green-500 mt-0.5 shrink-0" />
                    <span className="text-gray-700">{d}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Phases visual */}
            {scope.estimated_phases > 0 && (
              <div className="mt-6 flex items-center gap-2">
                {Array.from({ length: scope.estimated_phases }).map((_: any, i: number) => (
                  <div key={i} className="flex items-center gap-2 flex-1">
                    <div className="flex-1 bg-brand-100 text-brand-700 text-xs font-semibold text-center py-1.5 rounded-lg">
                      Phase {i + 1}
                    </div>
                    {i < scope.estimated_phases - 1 && (
                      <ChevronRight className="w-3 h-3 text-gray-300 flex-shrink-0" />
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        {/* ── Risk Assessment ── */}
        <section id="risk" className="scroll-mt-32">
          <div className="card">
            <div className="flex items-center gap-3 mb-6">
              <div className="w-8 h-8 bg-red-50 rounded-lg flex items-center justify-center">
                <Shield className="w-4 h-4 text-red-600" />
              </div>
              <h2 className="section-title mb-0">Risk Assessment</h2>
              <span className={`border px-2.5 py-1 rounded-full text-xs font-bold ml-auto ${riskColor(risk.risk_label)}`}>
                {(risk.risk_label || '—').toUpperCase()} RISK
              </span>
            </div>

            {/* Blocked message */}
            {risk.risk_label === 'high' && proposal.executive_summary?.startsWith('⚠️') && (
              <div className="bg-red-50 border border-red-200 rounded-xl p-5 mb-6">
                <div className="flex items-center gap-2 mb-2">
                  <AlertTriangle className="w-5 h-5 text-red-600" />
                  <h3 className="font-bold text-red-800">Proposal Blocked</h3>
                </div>
                <pre className="text-xs text-red-700 whitespace-pre-wrap leading-relaxed font-sans">
                  {proposal.executive_summary}
                </pre>
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {/* Radial gauge */}
              <div className="flex flex-col items-center justify-center">
                <ResponsiveContainer width="100%" height={160}>
                  <RadialBarChart
                    cx="50%" cy="50%"
                    innerRadius="60%" outerRadius="90%"
                    data={radialData}
                    startAngle={90}
                    endAngle={90 - 360 * (riskPercent / 100)}
                  >
                    <RadialBar dataKey="value" cornerRadius={8} />
                  </RadialBarChart>
                </ResponsiveContainer>
                <div className="text-center -mt-4">
                  <p className="text-3xl font-extrabold text-gray-900">{riskPercent}%</p>
                  <p className="text-xs text-gray-400">Risk Score</p>
                  <p className="text-xs text-gray-400 mt-1">
                    Confidence: {Math.round((risk.risk_confidence || risk.confidence || 0) * 100)}%
                  </p>
                </div>
              </div>

              {/* Risk factors */}
              <div className="md:col-span-2">
                <h4 className="text-sm font-semibold text-gray-700 mb-4">Top Risk Factors & Mitigations</h4>
                <div className="space-y-3">
                  {(risk.top_risk_factors || []).map((rf: any, i: number) => (
                    <div key={i} className="bg-gray-50 rounded-xl p-4 border border-gray-100">
                      <div className="flex items-center gap-2 mb-1">
                        <AlertTriangle className={`w-4 h-4 ${
                          rf.impact === 'high'   ? 'text-red-500' :
                          rf.impact === 'medium' ? 'text-yellow-500' :
                                                   'text-green-500'
                        }`} />
                        <span className="font-semibold text-sm text-gray-900">{rf.factor}</span>
                        <span className={`ml-auto text-xs font-bold px-2 py-0.5 rounded-full ${
                          rf.impact === 'high'   ? 'bg-red-100 text-red-700' :
                          rf.impact === 'medium' ? 'bg-yellow-100 text-yellow-700' :
                                                   'bg-green-100 text-green-700'
                        }`}>
                          {(rf.impact || '').toUpperCase()}
                        </span>
                      </div>
                      <p className="text-xs text-gray-500 pl-6">↳ {rf.mitigation}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>

          {/* SHAP-style explainer */}
          {explanation.length > 0 && <RiskExplainer explanation={explanation} />}
        </section>

        {/* ── Architecture ── */}
        <section id="architecture" className="scroll-mt-32">
          <div className="card">
            <div className="flex items-center gap-3 mb-6">
              <div className="w-8 h-8 bg-purple-50 rounded-lg flex items-center justify-center">
                <Code2 className="w-4 h-4 text-purple-700" />
              </div>
              <h2 className="section-title mb-0">Architecture Recommendation</h2>
              <span className="ml-auto text-xs font-bold bg-purple-100 text-purple-700 px-3 py-1 rounded-full">
                {architecture.architecture_pattern || architecture.pattern}
              </span>
            </div>

            <p className="text-sm text-gray-700 leading-relaxed mb-6">
              {architecture.architecture_rationale || architecture.rationale}
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
              <div>
                <h4 className="text-sm font-semibold text-gray-700 mb-3">System Components</h4>
                <div className="space-y-2">
                  {(architecture.architecture_components || architecture.components || []).map((c: string, i: number) => (
                    <div key={i} className="flex items-center gap-2 text-sm bg-gray-50 rounded-lg px-3 py-2">
                      <div className="w-1.5 h-1.5 rounded-full bg-purple-500 flex-shrink-0" />
                      <span className="text-gray-700">{c}</span>
                    </div>
                  ))}
                </div>
              </div>
              <div>
                <h4 className="text-sm font-semibold text-gray-700 mb-3">Recommended Tech Stack</h4>
                <div className="flex flex-wrap gap-2">
                  {(architecture.tech_stack || []).map((t: string) => (
                    <span key={t} className="text-xs bg-indigo-50 text-indigo-700 font-semibold px-3 py-1 rounded-lg border border-indigo-100">
                      {t}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ── Similar Projects (RAG) ── */}
        <section id="similar" className="scroll-mt-32">
          <div className="card">
            <div className="flex items-center gap-3 mb-6">
              <div className="w-8 h-8 bg-teal-50 rounded-lg flex items-center justify-center">
                <BookOpen className="w-4 h-4 text-teal-700" />
              </div>
              <h2 className="section-title mb-0">Similar Past Projects (RAG)</h2>
              <span className="ml-auto text-xs text-gray-400 bg-gray-50 px-2 py-1 rounded-lg">
                {similarProjects.length} matches found
              </span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {similarProjects.map((sp: any, i: number) => {
                const matchPct = Math.round((sp.similarity_score || 0) * 100);
                return (
                  <div key={i} className="bg-gradient-to-br from-teal-50 to-cyan-50 rounded-xl p-4 border border-teal-100 hover:shadow-md transition-shadow">
                    <div className="flex items-center justify-between mb-3">
                      <div className="flex items-center gap-1.5">
                        <div className="h-1.5 w-16 bg-teal-100 rounded-full overflow-hidden">
                          <div className="h-full bg-teal-500 rounded-full" style={{ width: `${matchPct}%` }} />
                        </div>
                        <span className="text-xs font-bold text-teal-700">{matchPct}% match</span>
                      </div>
                    </div>
                    <h4 className="font-semibold text-sm text-gray-900 mb-2">{sp.title}</h4>
                    <p className="text-xs text-gray-600 line-clamp-3 leading-relaxed">{sp.excerpt}</p>
                    <p className="text-xs text-gray-400 mt-3 font-mono truncate">{sp.source}</p>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* ── Benchmark Panel ── */}
        <BenchmarkPanel benchmark={benchmark} />

        {/* ── Proposal ── */}
        <section id="proposal" className="scroll-mt-32">
          <div className="card">
            <div className="flex items-center gap-3 mb-6">
              <div className="w-8 h-8 bg-orange-50 rounded-lg flex items-center justify-center">
                <FileText className="w-4 h-4 text-orange-700" />
              </div>
              <h2 className="section-title mb-0">Generated Proposal</h2>
              <span className="ml-auto text-xs text-gray-400">Ollama/Mistral via LangGraph</span>
            </div>

            {/* Executive Summary */}
            {proposal.executive_summary && !proposal.executive_summary.startsWith('⚠️') && (
              <div className="bg-gradient-to-r from-brand-50 to-indigo-50 rounded-xl p-5 mb-6 border border-brand-100">
                <h3 className="font-bold text-brand-900 mb-2 flex items-center gap-2">
                  <Target className="w-4 h-4" />
                  Executive Summary
                </h3>
                <p className="text-sm text-gray-800 leading-relaxed">{proposal.executive_summary}</p>
              </div>
            )}

            {/* Proposal sections */}
            {(proposal.sections || []).map((section: any, i: number) => (
              <div key={i} className="mb-5">
                <h3 className="font-bold text-gray-900 mb-2">{section.title}</h3>
                <p className="text-sm text-gray-700 leading-relaxed">{section.content}</p>
              </div>
            ))}

            {/* Timeline chart */}
            {timelineData.length > 0 && (
              <div className="mb-8">
                <h3 className="font-bold text-gray-900 mb-4">Phase Duration Breakdown</h3>
                <ResponsiveContainer width="100%" height={160}>
                  <BarChart data={timelineData} margin={{ top: 4, right: 8, left: 0, bottom: 4 }} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#f1f5f9" />
                    <XAxis type="number" unit="w" tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                    <YAxis type="category" dataKey="name" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} width={90} />
                    <Tooltip formatter={(v: any) => [`${v} weeks`, 'Duration']} contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                    <Bar dataKey="weeks" radius={[0, 6, 6, 0]}>
                      {timelineData.map((_: any, idx: number) => (
                        <Cell key={idx} fill={timelineData[idx].fill} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}

            {/* Milestones */}
            {milestones.length > 0 && (
              <div className="mt-4">
                <h3 className="font-bold text-gray-900 mb-4">Project Milestones</h3>
                <div className="space-y-3">
                  {milestones.map((m: any, i: number) => (
                    <div key={i} className="flex gap-4">
                      <div className="flex flex-col items-center">
                        <div className="w-8 h-8 bg-brand-600 text-white rounded-full flex items-center justify-center text-xs font-bold shrink-0">
                          {i + 1}
                        </div>
                        {i < milestones.length - 1 && (
                          <div className="w-px bg-brand-200 flex-1 mt-2" style={{ minHeight: 20 }} />
                        )}
                      </div>
                      <div className="bg-gray-50 rounded-xl p-4 flex-1 mb-1 border border-gray-100">
                        <div className="flex items-center justify-between mb-2">
                          <h4 className="font-semibold text-sm text-gray-900">{m.phase}</h4>
                          <span className="text-xs text-gray-500 flex items-center gap-1">
                            <Clock className="w-3 h-3" /> {m.duration_weeks} weeks
                          </span>
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          {(m.deliverables || []).map((d: string, j: number) => (
                            <span key={j} className="text-xs bg-white border border-gray-200 text-gray-700 px-2 py-0.5 rounded-lg">
                              {d}
                            </span>
                          ))}
                        </div>
                        {(m.dependencies || []).length > 0 && (
                          <p className="text-xs text-gray-400 mt-2">
                            Depends on: {m.dependencies.join(', ')}
                          </p>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Investment Summary */}
            <div className="mt-8 bg-gray-900 rounded-xl p-5 text-white">
              <h3 className="font-bold mb-3 flex items-center gap-2">
                <DollarSign className="w-4 h-4 text-brand-400" />
                Investment Summary
              </h3>
              <div className="grid grid-cols-3 gap-4 text-center">
                <div>
                  <p className="text-brand-400 text-xl font-bold">
                    ${Number(data.budget_usd || 0).toLocaleString()}
                  </p>
                  <p className="text-gray-400 text-xs mt-0.5">Total Investment</p>
                </div>
                <div>
                  <p className="text-brand-400 text-xl font-bold">
                    {data.timeline_weeks || '—'} weeks
                  </p>
                  <p className="text-gray-400 text-xs mt-0.5">Total Timeline</p>
                </div>
                <div>
                  <p className="text-brand-400 text-xl font-bold">
                    {milestones.length} phases
                  </p>
                  <p className="text-gray-400 text-xs mt-0.5">Milestones</p>
                </div>
              </div>
              {proposal.investment_summary && (
                <p className="text-gray-400 text-xs mt-4 border-t border-gray-800 pt-3">
                  {proposal.investment_summary}
                </p>
              )}
            </div>
          </div>
        </section>

        {/* ── Actions ── */}
        <div className="flex gap-3 justify-end pb-8">
          <Link href="/" className="btn-secondary">
            New Analysis
          </Link>
          <button
            onClick={onExportPDF}
            disabled={pdfLoading}
            className="btn-primary flex items-center gap-2 disabled:opacity-60"
          >
            {pdfLoading ? (
              <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
            ) : (
              <Download className="w-4 h-4" />
            )}
            Export PDF
          </button>
        </div>

      </main>
    </div>
  );
}