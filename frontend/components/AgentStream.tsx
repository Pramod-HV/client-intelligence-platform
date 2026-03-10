import { useEffect, useState } from "react";
import { CheckCircle, Loader, Zap, AlertTriangle } from "lucide-react";

const AGENT_META: Record<string, { label: string; emoji: string }> = {
  ScopeAnalyzerAgent:     { label: "Scope Analyzer",     emoji: "🔍" },
  RiskEvaluatorAgent:     { label: "Risk Evaluator",     emoji: "⚡" },
  ArchitectAgent:         { label: "Architect Planner",  emoji: "🏗️" },
  ProposalStrategistAgent:{ label: "Proposal Strategist",emoji: "📝" },
  BenchmarkAgent:         { label: "Market Benchmarking",emoji: "📊" },
  HighRiskReviewAgent:    { label: "Risk Review",        emoji: "⚠️" },
};

export default function AgentStream({ events }: { events: any[] }) {
  const agentStates: Record<string, "pending"|"running"|"done"|"blocked"> = {};

  const allAgents = Object.keys(AGENT_META);
  allAgents.forEach(a => { agentStates[a] = "pending"; });

  events.forEach(e => {
    if (e.event === "agent_start") agentStates[e.data.agent] = "running";
    if (e.event === "agent_done") {
      agentStates[e.data.agent] = e.data.data?.blocked ? "blocked" : "done";
    }
  });

  const runningAgent = events.findLast?.(e => e.event === "agent_start")?.data?.agent;
  const runningMessage = events.findLast?.(e => e.event === "agent_start")?.data?.message;

  return (
    <div className="bg-gray-950 rounded-2xl p-6 font-mono text-sm">
      <div className="flex items-center gap-2 mb-5">
        <Zap className="text-brand-400" size={16} />
        <span className="text-brand-400 font-bold tracking-wider text-xs uppercase">
          Agent Pipeline · Live
        </span>
      </div>

      <div className="space-y-3">
        {allAgents.map((agent) => {
          const meta = AGENT_META[agent];
          const status = agentStates[agent];
          const doneEvent = events.find(e => e.event === "agent_done" && e.data.agent === agent);
          const ms = doneEvent?.data?.duration_ms;

          return (
            <div key={agent} className={`flex items-center gap-3 transition-all duration-300 ${
              status === "pending" ? "opacity-30" : "opacity-100"
            }`}>
              <span className="w-6 text-center">{meta.emoji}</span>

              {status === "running" && (
                <Loader size={14} className="text-blue-400 animate-spin flex-shrink-0" />
              )}
              {status === "done" && (
                <CheckCircle size={14} className="text-green-400 flex-shrink-0" />
              )}
              {status === "blocked" && (
                <AlertTriangle size={14} className="text-red-400 flex-shrink-0" />
              )}
              {status === "pending" && (
                <div className="w-3.5 h-3.5 rounded-full border border-gray-600 flex-shrink-0" />
              )}

              <span className={`flex-1 ${
                status === "running" ? "text-blue-300" :
                status === "done"    ? "text-green-300" :
                status === "blocked" ? "text-red-300"   : "text-gray-500"
              }`}>
                {meta.label}
              </span>

              {ms && (
                <span className="text-gray-500 text-xs">{ms}ms</span>
              )}
              {status === "running" && (
                <span className="text-blue-400 text-xs animate-pulse">running...</span>
              )}
            </div>
          );
        })}
      </div>

      {runningMessage && (
        <div className="mt-4 pt-4 border-t border-gray-800 text-gray-400 text-xs">
          <span className="text-blue-400">▌</span> {runningMessage}
        </div>
      )}
    </div>
  );
}