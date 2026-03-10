import { useState, useRef } from "react";
import { useRouter } from "next/router";
import {
  Zap, CheckCircle, Loader, AlertTriangle, ChevronRight,
  BarChart2, Shield, GitBranch, FileText, Info, LayoutDashboard
} from "lucide-react";
import Link from "next/link";
import PDFUpload from "../components/PDFUpload";

interface AgentEvent { event: string; data: any; ts: number; }

interface FormData {
  title: string; client_name: string; client_email: string; description: string;
  client_industry: string; budget_usd: number; timeline_weeks: number;
  team_size: number; technologies: string[]; additional_notes: string;
}

const INDUSTRIES = [
  "Technology","Healthcare","Finance","Retail",
  "Education","Telecom","Manufacturing","Government","Other"
];

const TECHNOLOGIES = [
  "React","Next.js","Node.js","Python","FastAPI","PostgreSQL",
  "MySQL","MongoDB","Redis","Docker","Kubernetes","AWS",
  "Azure","GCP","GraphQL","REST API","Microservices","Machine Learning"
];

const AGENT_META: Record<string, { label: string; emoji: string; description: string }> = {
  ScopeAnalyzerAgent:      { label: "Scope Analyzer",      emoji: "🔍", description: "Extracting deliverables & complexity" },
  RiskEvaluatorAgent:      { label: "Risk Evaluator",      emoji: "⚡", description: "ML model scoring 10+ risk dimensions" },
  HighRiskReviewAgent:     { label: "Risk Review",         emoji: "⚠️", description: "Generating risk block report" },
  ArchitectAgent:          { label: "Architect Planner",   emoji: "🏗️", description: "RAG retrieval + architecture design" },
  ProposalStrategistAgent: { label: "Proposal Strategist", emoji: "📝", description: "Generating proposal with Mistral LLM" },
  BenchmarkAgent:          { label: "Market Benchmarking", emoji: "📊", description: "Comparing against industry rate cards" },
};

const AGENT_ORDER = [
  "ScopeAnalyzerAgent","RiskEvaluatorAgent","HighRiskReviewAgent",
  "ArchitectAgent","ProposalStrategistAgent","BenchmarkAgent",
];

const SAMPLE_DATA: FormData = {
  title: "E-Commerce Platform Modernization",
  client_name: "RetailCorp Inc.",
  client_email: "client@retailcorp.com",
  description: "Modernize our legacy PHP monolith e-commerce platform serving 50,000 daily users into a scalable React + Node.js microservices architecture. The system handles $2M in daily transactions and must support zero-downtime migration. Key integrations include Stripe payments, SendGrid, and 3 legacy warehouse systems.",
  client_industry: "Retail",
  budget_usd: 150000, timeline_weeks: 26, team_size: 8,
  technologies: ["React","Node.js","PostgreSQL","Redis","Docker","Kubernetes"],
  additional_notes: "SEO preservation is critical. Existing product catalog has 200,000 SKUs.",
};

function AgentStreamPanel({ events, isLoading }: { events: AgentEvent[]; isLoading: boolean }) {
  const agentStatus: Record<string, "pending"|"running"|"done"|"blocked"> = {};
  AGENT_ORDER.forEach(a => { agentStatus[a] = "pending"; });
  events.forEach(e => {
    if (e.event === "agent_start") agentStatus[e.data.agent] = "running";
    if (e.event === "agent_done") agentStatus[e.data.agent] = e.data.data?.blocked ? "blocked" : "done";
  });
  const lastStart = [...events].reverse().find(e => e.event === "agent_start");
  const doneCount = Object.values(agentStatus).filter(s => s === "done").length;

  return (
    <div className="bg-gray-950 rounded-2xl p-6 border border-gray-800">
      <div className="flex items-center justify-between mb-5">
        <div className="flex items-center gap-2">
          <div className="w-2 h-2 rounded-full bg-green-400 animate-pulse" />
          <span className="text-green-400 font-mono font-bold text-xs uppercase tracking-widest">Agent Pipeline · Live</span>
        </div>
        {isLoading && <span className="text-gray-500 font-mono text-xs">{doneCount}/{AGENT_ORDER.length} agents complete</span>}
      </div>
      {isLoading && (
        <div className="h-1 bg-gray-800 rounded-full mb-5 overflow-hidden">
          <div className="h-full bg-gradient-to-r from-brand-500 to-blue-400 rounded-full transition-all duration-500"
            style={{ width: `${(doneCount / AGENT_ORDER.length) * 100}%` }} />
        </div>
      )}
      <div className="space-y-3 font-mono">
        {AGENT_ORDER.map(agent => {
          const meta = AGENT_META[agent];
          const status = agentStatus[agent];
          const doneEvent = events.find(e => e.event === "agent_done" && e.data.agent === agent);
          const ms = doneEvent?.data?.duration_ms;
          return (
            <div key={agent} className={`flex items-center gap-3 transition-all duration-300 ${status === "pending" ? "opacity-25" : "opacity-100"}`}>
              <span className="w-6 text-center text-base">{meta.emoji}</span>
              {status === "running" && <Loader size={13} className="text-blue-400 animate-spin flex-shrink-0" />}
              {status === "done" && <CheckCircle size={13} className="text-green-400 flex-shrink-0" />}
              {status === "blocked" && <AlertTriangle size={13} className="text-red-400 flex-shrink-0" />}
              {status === "pending" && <div className="w-3.5 h-3.5 rounded-full border border-gray-700 flex-shrink-0" />}
              <div className="flex-1 min-w-0">
                <span className={`text-sm ${status === "running" ? "text-blue-300" : status === "done" ? "text-green-300" : status === "blocked" ? "text-red-300" : "text-gray-600"}`}>
                  {meta.label}
                </span>
                {status === "running" && <p className="text-xs text-gray-600 truncate">{meta.description}</p>}
              </div>
              {ms && <span className="text-gray-600 text-xs">{ms}ms</span>}
              {status === "running" && <span className="text-blue-500 text-xs animate-pulse">●</span>}
            </div>
          );
        })}
      </div>
      {lastStart?.data?.message && isLoading && (
        <div className="mt-5 pt-4 border-t border-gray-800">
          <p className="text-gray-400 text-xs font-mono"><span className="text-blue-400 mr-1">▌</span>{lastStart.data.message}</p>
        </div>
      )}
      {!isLoading && events.length > 0 && (
        <div className="mt-5 pt-4 border-t border-gray-800 flex items-center gap-2">
          <CheckCircle size={14} className="text-green-400" />
          <span className="text-green-400 text-xs font-mono">Pipeline complete</span>
        </div>
      )}
    </div>
  );
}

export default function HomePage() {
  const router = useRouter();
  const [formData, setFormData] = useState<FormData>({
    title: "", client_name: "", client_email: "", description: "",
    client_industry: "Technology", budget_usd: 150000,
    timeline_weeks: 26, team_size: 8, technologies: [], additional_notes: "",
  });
  const [isLoading, setIsLoading] = useState(false);
  const [agentEvents, setAgentEvents] = useState<AgentEvent[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [currentStep, setCurrentStep] = useState<"form"|"streaming">("form");
  const abortRef = useRef<AbortController | null>(null);

  const toggleTech = (tech: string) => {
    setFormData(prev => ({
      ...prev,
      technologies: prev.technologies.includes(tech)
        ? prev.technologies.filter(t => t !== tech)
        : [...prev.technologies, tech],
    }));
  };

  const handlePDFFields = (fields: Partial<FormData>) => {
    setFormData(prev => ({
      ...prev,
      ...fields,
      technologies: fields.technologies
        ? [...new Set([...prev.technologies, ...(fields.technologies as string[])])]
        : prev.technologies,
    }));
  };

  const handleSubmit = async () => {
    if (!formData.title.trim() || !formData.description.trim()) {
      setError("Project title and description are required."); return;
    }
    setIsLoading(true); setAgentEvents([]); setError(null);
    setCurrentStep("streaming");
    abortRef.current = new AbortController();

    try {
      const response = await fetch("/api/v1/stream-analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(formData),
        signal: abortRef.current.signal,
      });
      if (!response.ok) throw new Error(`Server error: ${response.status}`);

      const reader = response.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const chunks = buffer.split("\n\n");
        buffer = chunks.pop() || "";

        for (const chunk of chunks) {
          const lines = chunk.split("\n");
          const eventLine = lines.find(l => l.startsWith("event:"));
          const dataLine  = lines.find(l => l.startsWith("data:"));
          if (!eventLine || !dataLine) continue;
          const eventName = eventLine.replace("event:", "").trim();
          let data: any;
          try { data = JSON.parse(dataLine.replace("data:", "").trim()); } catch { continue; }

          const evt: AgentEvent = { event: eventName, data, ts: Date.now() };
          setAgentEvents(prev => [...prev, evt]);

          if (eventName === "complete") {
            sessionStorage.setItem("cip_analysis_result", JSON.stringify(data));
            // Save to dashboard + auto-send if client_email provided
            fetch("/api/v1/projects/save", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                analysis_result: data,
                client_email: formData.client_email || "",
                auto_send: !!formData.client_email,
              }),
            }).catch(() => {});
            setIsLoading(false);
            setTimeout(() => router.push("/results"), 600);
          }
        }
      }
    } catch (err: any) {
      if (err.name === "AbortError") return;
      setError(err.message || "Something went wrong. Please try again.");
      setIsLoading(false); setCurrentStep("form");
    }
  };

  const handleCancel = () => {
    abortRef.current?.abort();
    setIsLoading(false); setCurrentStep("form"); setAgentEvents([]);
  };

  if (currentStep === "streaming") {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center px-4">
        <div className="w-full max-w-lg">
          <div className="text-center mb-8">
            <div className="inline-flex items-center gap-2 bg-brand-50 text-brand-700 px-4 py-1.5 rounded-full text-sm font-medium mb-4">
              <Zap size={14} /> Multi-Agent AI Pipeline
            </div>
            <h2 className="text-2xl font-bold text-gray-900 mb-1">Analyzing Your Project</h2>
            <p className="text-gray-500 text-sm">{formData.title || "Project"} · {formData.client_industry}</p>
          </div>
          <AgentStreamPanel events={agentEvents} isLoading={isLoading} />
          {error && (
            <div className="mt-4 bg-red-50 border border-red-200 rounded-xl p-4 flex items-start gap-3">
              <AlertTriangle size={16} className="text-red-500 mt-0.5 flex-shrink-0" />
              <div>
                <p className="text-red-800 font-medium text-sm">Analysis failed</p>
                <p className="text-red-600 text-xs mt-0.5">{error}</p>
              </div>
            </div>
          )}
          {isLoading && (
            <button onClick={handleCancel} className="mt-4 w-full text-gray-500 text-sm hover:text-gray-700 transition-colors py-2">
              Cancel
            </button>
          )}
          <p className="text-center text-gray-400 text-xs mt-6">Scope & risk run instantly · LLM generates proposal in ~20s</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="bg-white border-b border-gray-200 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center">
              <Zap size={16} className="text-white" />
            </div>
            <div>
              <p className="font-bold text-gray-900 text-sm leading-tight">Client Intelligence Platform</p>
              <p className="text-gray-500 text-xs">AI-Powered Proposal Automation</p>
            </div>
          </div>
          <div className="flex items-center gap-4">
            <div className="hidden md:flex items-center gap-5 text-sm text-gray-500">
              <span className="flex items-center gap-1.5"><Zap size={13} className="text-brand-500" /> LangGraph Agents</span>
              <span className="flex items-center gap-1.5"><Shield size={13} className="text-brand-500" /> ML Risk Scoring</span>
              <span className="flex items-center gap-1.5"><GitBranch size={13} className="text-brand-500" /> RAG Retrieval</span>
            </div>
            <Link href="/dashboard"
              className="flex items-center gap-1.5 bg-gray-100 hover:bg-gray-200 text-gray-700 text-sm font-medium px-3 py-2 rounded-lg transition-colors">
              <LayoutDashboard size={14} /> Dashboard
            </Link>
          </div>
        </div>
      </nav>

      <div className="bg-white border-b border-gray-100">
        <div className="max-w-7xl mx-auto px-6 py-14 text-center">
          <span className="inline-flex items-center gap-1.5 bg-brand-50 text-brand-700 px-3 py-1 rounded-full text-xs font-semibold mb-4 uppercase tracking-wider">
            <Zap size={11} /> Multi-Agent AI System
          </span>
          <h1 className="text-4xl md:text-5xl font-extrabold text-gray-900 mb-3 leading-tight">
            From Project Brief to{" "}
            <span className="text-brand-600">Winning Proposal</span>{" "}
            in Minutes
          </h1>
          <p className="text-gray-500 text-lg max-w-2xl mx-auto">
            Describe your client&apos;s project. Our AI agents analyze scope, evaluate risk,
            design architecture, and generate a structured proposal — automatically.
          </p>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-6 py-10 grid grid-cols-1 lg:grid-cols-3 gap-8">
        <div className="lg:col-span-2 space-y-6">

          {/* PDF Upload */}
          <div className="bg-white rounded-2xl border border-gray-100 p-6 shadow-sm">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="text-base font-bold text-gray-900">Upload Requirements PDF</h2>
                <p className="text-xs text-gray-400 mt-0.5">Auto-fills the form below from client PDF</p>
              </div>
              <span className="text-xs bg-brand-50 text-brand-700 font-semibold px-2 py-1 rounded-full">NEW</span>
            </div>
            <PDFUpload onFieldsExtracted={handlePDFFields} />
          </div>

          {/* Project Details */}
          <div className="bg-white rounded-2xl border border-gray-100 p-6 shadow-sm">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-lg font-bold text-gray-900">Project Details</h2>
              <button onClick={() => setFormData(SAMPLE_DATA)}
                className="text-brand-600 text-sm font-medium hover:text-brand-700 transition-colors">
                Fill with sample data →
              </button>
            </div>
            <div className="space-y-5">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1.5">Project Title <span className="text-red-500">*</span></label>
                <input type="text" value={formData.title}
                  onChange={e => setFormData(p => ({ ...p, title: e.target.value }))}
                  placeholder="E.g. E-Commerce Platform Rebuild" className="input w-full" />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1.5">Client / Company Name</label>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1.5">Client / Company Name</label>
                  <input type="text" value={formData.client_name}
                    onChange={e => setFormData(p => ({ ...p, client_name: e.target.value }))}
                    placeholder="E.g. RetailCorp Inc." className="input w-full" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1.5">
                    Client Email
                    <span className="ml-1.5 text-xs text-green-600 font-normal">→ auto-sends proposal</span>
                  </label>
                  <input type="email" value={formData.client_email}
                    onChange={e => setFormData(p => ({ ...p, client_email: e.target.value }))}
                    placeholder="client@company.com" className="input w-full" />
                </div>
              </div>
              {formData.client_email && (
                <div className="flex items-start gap-2 bg-green-50 border border-green-200 rounded-lg px-3 py-2.5">
                  <CheckCircle size={14} className="text-green-500 mt-0.5 flex-shrink-0" />
                  <p className="text-xs text-green-700 leading-relaxed">
                    <strong>Auto-send enabled</strong> — proposal PDF will be emailed to <strong>{formData.client_email}</strong> automatically if risk is LOW or MEDIUM. HIGH risk goes to dashboard for manual review.
                  </p>
                </div>
              )}
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1.5">Project Description <span className="text-red-500">*</span></label>
                <textarea value={formData.description}
                  onChange={e => setFormData(p => ({ ...p, description: e.target.value }))}
                  placeholder="Describe the project in detail: goals, current state, key requirements, integrations, constraints..."
                  rows={5} className="input w-full resize-none" />
                <p className="text-xs text-gray-400 mt-1">{formData.description.length} chars · More detail = better analysis</p>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1.5">Industry <span className="text-red-500">*</span></label>
                  <select value={formData.client_industry}
                    onChange={e => setFormData(p => ({ ...p, client_industry: e.target.value }))}
                    className="input w-full">
                    {INDUSTRIES.map(i => <option key={i}>{i}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1.5">Budget (USD) <span className="text-red-500">*</span></label>
                  <input type="number" value={formData.budget_usd}
                    onChange={e => setFormData(p => ({ ...p, budget_usd: Number(e.target.value) }))}
                    step={5000} min={0} className="input w-full" />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1.5">Timeline (weeks) <span className="text-red-500">*</span></label>
                  <input type="number" value={formData.timeline_weeks}
                    onChange={e => setFormData(p => ({ ...p, timeline_weeks: Number(e.target.value) }))}
                    min={1} max={104} className="input w-full" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1.5">Team Size <span className="text-red-500">*</span></label>
                  <input type="number" value={formData.team_size}
                    onChange={e => setFormData(p => ({ ...p, team_size: Number(e.target.value) }))}
                    min={1} max={50} className="input w-full" />
                </div>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1.5">Additional Notes</label>
                <textarea value={formData.additional_notes}
                  onChange={e => setFormData(p => ({ ...p, additional_notes: e.target.value }))}
                  placeholder="Any special constraints, requirements or context..."
                  rows={2} className="input w-full resize-none" />
              </div>
            </div>
          </div>

          {/* Technology Stack */}
          <div className="bg-white rounded-2xl border border-gray-100 p-6 shadow-sm">
            <h3 className="font-bold text-gray-900 mb-1">Technology Stack</h3>
            <p className="text-sm text-gray-500 mb-4">Select technologies mentioned in the project</p>
            <div className="flex flex-wrap gap-2">
              {TECHNOLOGIES.map(tech => {
                const selected = formData.technologies.includes(tech);
                return (
                  <button key={tech} onClick={() => toggleTech(tech)}
                    className={`px-3 py-1.5 rounded-lg text-sm font-medium border transition-all ${
                      selected ? "bg-brand-600 text-white border-brand-600 shadow-sm"
                               : "bg-white text-gray-600 border-gray-200 hover:border-brand-300 hover:text-brand-600"
                    }`}>
                    {tech}
                  </button>
                );
              })}
            </div>
            {formData.technologies.length > 0 && (
              <p className="text-xs text-gray-400 mt-3">
                {formData.technologies.length} selected: {formData.technologies.join(", ")}
              </p>
            )}
          </div>

          {error && (
            <div className="bg-red-50 border border-red-200 rounded-xl p-4 flex items-start gap-3">
              <AlertTriangle size={16} className="text-red-500 mt-0.5 flex-shrink-0" />
              <p className="text-red-700 text-sm">{error}</p>
            </div>
          )}

          <button onClick={handleSubmit}
            disabled={isLoading || !formData.title || !formData.description}
            className="w-full bg-brand-600 hover:bg-brand-700 disabled:opacity-50 disabled:cursor-not-allowed text-white font-bold py-4 px-6 rounded-xl transition-colors flex items-center justify-center gap-2 text-base shadow-md">
            {isLoading ? (
              <><Loader size={18} className="animate-spin" /> Analyzing…</>
            ) : (
              <><Zap size={18} /> Analyze Project &amp; Generate Proposal <ChevronRight size={18} /></>
            )}
          </button>
        </div>

        {/* Sidebar */}
        <div className="space-y-5">
          <div className="bg-brand-600 rounded-2xl p-6 text-white">
            <h3 className="font-bold text-lg mb-4">How It Works</h3>
            <div className="space-y-4">
              {[
                { n: "01", title: "Upload PDF or Type",   desc: "Upload a client requirements PDF or fill the form manually." },
                { n: "02", title: "Scope Analysis",       desc: "AI extracts deliverables, complexity & phases." },
                { n: "03", title: "Risk Evaluation",      desc: "ML model scores risk across 10+ dimensions instantly." },
                { n: "04", title: "Architecture Design",  desc: "Recommends optimal tech patterns for the project." },
                { n: "05", title: "Proposal Draft",       desc: "Generates structured proposal with milestones." },
                { n: "06", title: "Benchmarking",         desc: "Compares your proposal against industry rate cards." },
              ].map(s => (
                <div key={s.n} className="flex gap-3">
                  <div className="w-7 h-7 rounded-lg bg-white/20 flex items-center justify-center text-xs font-bold flex-shrink-0">{s.n}</div>
                  <div>
                    <p className="font-semibold text-sm">{s.title}</p>
                    <p className="text-white/70 text-xs leading-relaxed">{s.desc}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-gray-100 p-5">
            <h3 className="font-bold text-gray-900 mb-4">AI Stack</h3>
            <div className="space-y-3">
              {[
                { name: "LangGraph",         role: "Multi-agent orchestration" },
                { name: "ChromaDB + RAG",    role: "Knowledge retrieval" },
                { name: "RandomForest ML",   role: "Risk prediction" },
                { name: "Ollama / Mistral",  role: "Local LLM inference" },
                { name: "PDF Parser",        role: "Auto intake from brief" },
                { name: "Gmail SMTP",        role: "Auto-send proposals" },
              ].map(s => (
                <div key={s.name} className="flex items-center justify-between text-sm">
                  <span className="font-medium text-gray-800">{s.name}</span>
                  <span className="text-gray-400 text-xs">{s.role}</span>
                </div>
              ))}
            </div>
          </div>

          <Link href="/dashboard"
            className="block bg-gray-900 hover:bg-gray-800 rounded-xl p-4 transition-colors">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 bg-brand-600 rounded-lg flex items-center justify-center flex-shrink-0">
                <LayoutDashboard size={16} className="text-white" />
              </div>
              <div>
                <p className="font-semibold text-white text-sm">Project Dashboard</p>
                <p className="text-gray-400 text-xs">View all analyses, accept/reject proposals</p>
              </div>
              <ChevronRight size={14} className="text-gray-500 ml-auto" />
            </div>
          </Link>

          <div className="bg-green-50 border border-green-200 rounded-xl p-4 flex items-start gap-3">
            <Shield size={16} className="text-green-600 mt-0.5 flex-shrink-0" />
            <p className="text-green-700 text-xs leading-relaxed">
              <strong>Local LLM</strong> — No data sent to OpenAI or external APIs. All inference runs on your machine via Ollama.
            </p>
          </div>

          <div className="bg-blue-50 border border-blue-200 rounded-xl p-4 flex items-start gap-3">
            <Info size={16} className="text-blue-600 mt-0.5 flex-shrink-0" />
            <p className="text-blue-700 text-xs leading-relaxed">
              <strong>Performance:</strong> Scope + Risk run instantly via ML. Only the proposal uses Ollama (~20s on CPU).
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
