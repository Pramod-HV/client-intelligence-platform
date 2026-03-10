"""
Competitor rate benchmarking service.
Rate cards based on industry consulting benchmarks (Gartner / Forrester ranges).
"""

RATE_CARDS = {
    "healthcare": {
        "low":    {"min": 60000,  "max": 120000, "daily_rate": 1200},
        "medium": {"min": 120000, "max": 220000, "daily_rate": 1400},
        "high":   {"min": 200000, "max": 400000, "daily_rate": 1600},
    },
    "finance": {
        "low":    {"min": 80000,  "max": 150000, "daily_rate": 1400},
        "medium": {"min": 150000, "max": 280000, "daily_rate": 1600},
        "high":   {"min": 250000, "max": 500000, "daily_rate": 1900},
    },
    "retail": {
        "low":    {"min": 50000,  "max": 100000, "daily_rate": 1000},
        "medium": {"min": 100000, "max": 180000, "daily_rate": 1200},
        "high":   {"min": 160000, "max": 300000, "daily_rate": 1400},
    },
    "technology": {
        "low":    {"min": 60000,  "max": 120000, "daily_rate": 1100},
        "medium": {"min": 110000, "max": 200000, "daily_rate": 1300},
        "high":   {"min": 180000, "max": 350000, "daily_rate": 1500},
    },
    "education": {
        "low":    {"min": 40000,  "max": 80000,  "daily_rate": 900},
        "medium": {"min": 80000,  "max": 150000, "daily_rate": 1100},
        "high":   {"min": 130000, "max": 250000, "daily_rate": 1300},
    },
    "telecom": {
        "low":    {"min": 70000,  "max": 130000, "daily_rate": 1200},
        "medium": {"min": 130000, "max": 240000, "daily_rate": 1400},
        "high":   {"min": 220000, "max": 420000, "daily_rate": 1700},
    },
}

DEFAULT_RATES = {
    "low":    {"min": 55000,  "max": 110000, "daily_rate": 1100},
    "medium": {"min": 110000, "max": 200000, "daily_rate": 1300},
    "high":   {"min": 180000, "max": 350000, "daily_rate": 1500},
}

COMPETITOR_NAMES = ["Big 4 Consulting", "Boutique Digital Agency", "Offshore Dev Shop", "Regional SI Partner"]
COMPETITOR_MULTIPLIERS = [1.35, 1.05, 0.65, 0.90]

def get_benchmark(industry: str, complexity: str, budget: float, timeline_weeks: int, team_size: int) -> dict:
    industry_key = industry.lower()
    rates = RATE_CARDS.get(industry_key, DEFAULT_RATES).get(complexity, DEFAULT_RATES["medium"])

    market_mid = (rates["min"] + rates["max"]) / 2
    our_rate = budget / (timeline_weeks * 5)  # daily rate
    variance_pct = ((budget - market_mid) / market_mid) * 100
    
    position = "below market" if variance_pct < -10 else "above market" if variance_pct > 10 else "at market rate"
    positioning_label = "competitive" if variance_pct < -5 else "premium" if variance_pct > 10 else "market-aligned"

    competitors = []
    for name, multiplier in zip(COMPETITOR_NAMES, COMPETITOR_MULTIPLIERS):
        est = round(market_mid * multiplier / 1000) * 1000
        competitors.append({
            "name": name,
            "estimate": est,
            "daily_rate": round(rates["daily_rate"] * multiplier),
            "vs_ours": round(((est - budget) / budget) * 100, 1),
        })

    return {
        "market_min": rates["min"],
        "market_max": rates["max"],
        "market_mid": round(market_mid),
        "our_budget": budget,
        "variance_pct": round(variance_pct, 1),
        "position": position,
        "positioning_label": positioning_label,
        "our_daily_rate": round(our_rate),
        "market_daily_rate": rates["daily_rate"],
        "competitors": competitors,
        "insight": _generate_insight(variance_pct, complexity, industry, budget, rates),
    }

def _generate_insight(variance_pct, complexity, industry, budget, rates):
    if variance_pct < -15:
        return f"Your proposal is significantly below the {industry} market range (${rates['min']:,}–${rates['max']:,}). Consider whether this leaves adequate margin for a {complexity}-complexity engagement."
    elif variance_pct > 15:
        return f"Your proposal is priced above market for {industry}. Ensure the value proposition is clearly communicated to justify the premium."
    else:
        return f"Your proposal is well-positioned within the {industry} market range. This balances competitiveness with healthy project margins."