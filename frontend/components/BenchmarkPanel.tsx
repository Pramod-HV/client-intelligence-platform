import { TrendingUp, TrendingDown, Minus } from "lucide-react";

export default function BenchmarkPanel({ benchmark }: { benchmark: any }) {
  if (!benchmark) return null;

  const { market_min, market_max, our_budget, variance_pct,
          positioning_label, competitors, insight, our_daily_rate, market_daily_rate } = benchmark;

  const barMin = market_min * 0.5;
  const barMax = market_max * 1.5;
  const range = barMax - barMin;
  const ourPct  = ((our_budget  - barMin) / range) * 100;
  const minPct  = ((market_min  - barMin) / range) * 100;
  const maxPct  = ((market_max  - barMin) / range) * 100;

  const TrendIcon = variance_pct < -5 ? TrendingDown : variance_pct > 5 ? TrendingUp : Minus;
  const trendColor = variance_pct < -5 ? "text-green-500" : variance_pct > 10 ? "text-red-500" : "text-yellow-500";

  return (
    <div className="bg-white rounded-2xl border border-gray-100 p-6">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="font-bold text-gray-900">Market Benchmarking</h3>
          <p className="text-sm text-gray-500">vs. industry rate cards</p>
        </div>
        <span className={`flex items-center gap-1 font-bold text-sm ${trendColor}`}>
          <TrendIcon size={16} />
          {variance_pct > 0 ? "+" : ""}{variance_pct}% vs market
        </span>
      </div>

      {/* Positioning bar */}
      <div className="mb-6">
        <div className="relative h-6 bg-gray-100 rounded-full overflow-visible mb-1">
          {/* Market range band */}
          <div
            className="absolute top-0 h-full bg-blue-100 rounded-full"
            style={{ left: `${minPct}%`, width: `${maxPct - minPct}%` }}
          />
          {/* Our budget marker */}
          <div
            className="absolute top-[-4px] w-3 h-8 bg-brand-600 rounded-full shadow-lg transition-all"
            style={{ left: `${Math.min(95, Math.max(2, ourPct))}%` }}
          />
        </div>
        <div className="flex justify-between text-xs text-gray-400 mt-1">
          <span>${(market_min/1000).toFixed(0)}k floor</span>
          <span className="text-brand-600 font-bold">Our: ${(our_budget/1000).toFixed(0)}k</span>
          <span>${(market_max/1000).toFixed(0)}k ceiling</span>
        </div>
      </div>

      {/* Competitor table */}
      <div className="space-y-2 mb-4">
        {competitors?.map((c: any, i: number) => (
          <div key={i} className="flex items-center gap-3">
            <span className="text-xs text-gray-500 w-36 truncate">{c.name}</span>
            <div className="flex-1 h-1.5 bg-gray-100 rounded-full overflow-hidden">
              <div
                className="h-full bg-gray-300 rounded-full"
                style={{ width: `${(c.estimate / (market_max * 1.4)) * 100}%` }}
              />
            </div>
            <span className="text-xs font-medium text-gray-700 w-16 text-right">
              ${(c.estimate/1000).toFixed(0)}k
            </span>
            <span className={`text-xs w-12 text-right font-bold ${c.vs_ours > 0 ? "text-red-400" : "text-green-500"}`}>
              {c.vs_ours > 0 ? "+" : ""}{c.vs_ours}%
            </span>
          </div>
        ))}
        {/* Our proposal row */}
        <div className="flex items-center gap-3 pt-1 border-t border-gray-100">
          <span className="text-xs font-bold text-brand-600 w-36">Our Proposal</span>
          <div className="flex-1 h-1.5 bg-gray-100 rounded-full overflow-hidden">
            <div
              className="h-full bg-brand-500 rounded-full"
              style={{ width: `${(our_budget / (market_max * 1.4)) * 100}%` }}
            />
          </div>
          <span className="text-xs font-bold text-brand-600 w-16 text-right">
            ${(our_budget/1000).toFixed(0)}k
          </span>
          <span className="text-xs w-12 text-right text-gray-400">—</span>
        </div>
      </div>

      <div className="bg-blue-50 rounded-xl p-3 text-xs text-blue-700">
        💡 {insight}
      </div>
    </div>
  );
}