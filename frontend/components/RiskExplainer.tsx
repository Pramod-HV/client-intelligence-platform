export default function RiskExplainer({ explanation }: { explanation: any[] }) {
  if (!explanation?.length) return null;

  const max = Math.max(...explanation.map(f => Math.abs(f.contribution)));

  return (
    <div className="bg-white rounded-2xl border border-gray-100 p-6">
      <h3 className="font-bold text-gray-900 mb-1">Why this risk score?</h3>
      <p className="text-sm text-gray-500 mb-5">
        Feature contributions to the ML risk prediction
      </p>

      <div className="space-y-3">
        {explanation.map((f, i) => {
          const pct = Math.round((f.contribution / max) * 100);
          const isRisk = f.direction === "risk";

          return (
            <div key={i}>
              <div className="flex justify-between text-sm mb-1">
                <span className="text-gray-700 font-medium">{f.feature}</span>
                <span className={`font-bold ${isRisk ? "text-red-500" : "text-green-500"}`}>
                  {isRisk ? "+" : ""}{(f.contribution * 100).toFixed(1)}%
                </span>
              </div>
              <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-700 ${
                    isRisk ? "bg-gradient-to-r from-orange-400 to-red-500"
                           : "bg-gradient-to-r from-green-400 to-emerald-500"
                  }`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>

      <p className="text-xs text-gray-400 mt-4">
        Based on RandomForest feature importances · Larger bars = stronger influence on risk score
      </p>
    </div>
  );
}