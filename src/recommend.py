"""Marketing Budget Recommendation Engine.

Usage:  python src/recommend.py                          # Rs. 1,000,000
        python src/recommend.py --budget 2000000 --max-share 0.5

Method
  1. Add up spend and revenue for every platform and week.
  2. Learn each platform's response curve:  revenue = a * spend ** b
     A b below 1 means diminishing returns. A separate effect for every week
     removes seasons such as Eid, which lift all platforms together.
  3. Give each extra rupee to the platform where it earns most, until all
     platforms earn the same on their last rupee. Every platform stays between
     the minimum (5%) and the maximum (40%).
  4. Repeat with resampled weeks to see how certain the split is.
  5. Back-test: learn from January-September, then check on October-December.

Scale: Rs. 1,000,000 stands for one average week of the company's spending, so
the answer does not depend on how many rows were simulated.
"""
import argparse
import json
import os

import numpy as np
import pandas as pd

from analysis import kpis, load
from generate_data import HERE, PLATFORMS

REFERENCE = 1_000_000
NAMES = list(PLATFORMS)


def weekly(df):
    """Weekly spend and revenue per platform, scaled so an average week = Rs. 1m."""
    day = (pd.to_datetime(df.date) - pd.Timestamp("2025-01-01")).dt.days
    t = df.assign(week=day // 7).groupby(["week", "platform"])[["spend", "revenue"]].sum()
    t = t.unstack()
    t = t[t.index < 52]                                   # week 53 has only one day
    k = REFERENCE / t.spend.sum(axis=1).mean()
    return t.spend[NAMES] * k, t.revenue[NAMES] * k


def fit_curves(spend, revenue):
    """Least squares: log(revenue) = platform + b * log(spend) + week effect."""
    x, y = np.log(spend.to_numpy()), np.log(revenue.to_numpy())
    # subtracting the week's mean needs care because every platform has its own b,
    # so build the full design matrix instead
    w, p = x.shape
    rows, cols = np.repeat(np.arange(w), p), np.tile(np.arange(p), w)
    X = np.zeros((w * p, 2 * p + w - 1))
    i = np.arange(w * p)
    X[i, cols] = 1
    X[i, p + cols] = x.ravel()
    late = rows > 0
    X[i[late], 2 * p + rows[late] - 1] = 1
    beta, *_ = np.linalg.lstsq(X, y.ravel(), rcond=None)
    week = np.r_[0, beta[2 * p:]]
    a = np.exp(beta[:p]) * np.exp(week).mean()            # an average week
    return pd.DataFrame({"a": a, "b": beta[p:2 * p].clip(0.2, 0.95)}, index=spend.columns)


def revenue_of(curves, rupees):
    return curves.a * rupees ** curves.b


def check_limits(n, lo, hi):
    if not (0 <= lo <= hi <= 1 and n * lo <= 1 + 1e-9 and n * hi >= 1 - 1e-9):
        raise ValueError("These minimum and maximum shares cannot add up to 100%.")


def optimise(curves, budget, lo=0.05, hi=0.40):
    """Rupees per platform that give the highest total revenue within the limits."""
    check_limits(len(curves), lo, hi)
    a, b = curves.a.to_numpy(), curves.b.to_numpy()

    def spend_at(log_rate):                               # rate = revenue of last rupee
        want = (np.log(a * b) - log_rate) / (1 - b)
        return np.exp(np.minimum(want, 50)).clip(lo * budget, hi * budget)

    low, high = -50.0, 50.0
    for _ in range(200):
        mid = (low + high) / 2
        if spend_at(mid).sum() > budget:
            low = mid
        else:
            high = mid
    return pd.Series(spend_at(high), index=curves.index)


def whole_percent(share):
    """Round shares to whole numbers that still add up to 100."""
    exact = 100 * share / share.sum()
    pct = np.floor(exact + 1e-6).astype(int)
    for name in (exact - pct).sort_values(ascending=False).index[:100 - pct.sum()]:
        pct[name] += 1
    return pct


def score_plan(k, lo=0.05, hi=0.40):
    """Simple rule for comparison: 50% ROAS + 30% CPA + 20% conversion rate."""
    check_limits(len(k), lo, hi)
    inv = 1 / k.CPA
    raw = (0.5 * k.ROAS / k.ROAS.mean() + 0.3 * inv / inv.mean()
           + 0.2 * k["CVR_%"] / k["CVR_%"].mean()) ** 2
    low, high = 0.0, 1 / raw.min()
    for _ in range(100):
        mid = (low + high) / 2
        if (raw * mid).clip(lo, hi).sum() < 1:
            low = mid
        else:
            high = mid
    return (raw * high).clip(lo, hi)


def backtest(df, budget, lo, hi):
    """Learn from Jan-Sep; score every plan on Oct-Dec.

    We cannot replay the past with another split, so this uses the simulation's
    own true curves, set to the revenue level really seen in October-December.
    """
    past = df[df.date < "2025-10-01"]
    s, r = weekly(df)
    test = s.index >= 39
    true_b = pd.Series({n: v["power"] for n, v in PLATFORMS.items()})
    level = r[test].sum() / (s[test] ** true_b).sum()
    kp = kpis(past, "platform").loc[NAMES]
    ps, pr = weekly(past)
    curves = fit_curves(ps, pr)
    plans = {
        "Engine": whole_percent(optimise(curves, budget, lo, hi)) / 100,
        "Simple KPI score": whole_percent(score_plan(kp, lo, hi)) / 100,
        "Old spending pattern": kp.spend / kp.spend.sum(),
        "Equal split": pd.Series(1 / len(kp), kp.index)}
    out = []
    for name, share in plans.items():
        rev = (level * (share * budget) ** true_b).sum()
        out.append(dict(plan=name, revenue_rs=round(rev), ROAS=round(rev / budget, 3),
                        biggest_platform_pct=round(100 * share.max(), 1)))
    return pd.DataFrame(out)


def main(budget, lo, hi):
    df = load()
    k = kpis(df, "platform").loc[NAMES]
    s, r = weekly(df)
    curves = fit_curves(s, r)
    pct = whole_percent(optimise(curves, budget, lo, hi))
    rupees = pct * budget / 100
    rev = revenue_of(curves, rupees)
    rng = np.random.default_rng(1)
    draws = []
    for _ in range(300):
        i = rng.integers(0, len(s), len(s))
        draws.append(100 * optimise(fit_curves(s.iloc[i], r.iloc[i]), budget, lo, hi) / budget)
    draws = pd.DataFrame(draws)
    out = pd.DataFrame({
        "share_%": pct, "low_%": draws.quantile(0.05).round(1),
        "high_%": draws.quantile(0.95).round(1), "budget_rs": rupees,
        "expected_revenue_rs": rev.round(), "old_share_%": (100 * k.spend / k.spend.sum()).round(1),
        "average_ROAS": k.ROAS.round(3), "b": curves.b, "a": curves.a,
        "last_rupee": (curves.b * rev / rupees).round(3)})
    out["true_b"] = [PLATFORMS[n]["power"] for n in out.index]
    out = out.sort_values("share_%", ascending=False)
    out.to_csv(os.path.join(HERE, "results", "recommendation.csv"), index_label="platform")
    old = revenue_of(curves, budget * k.spend / k.spend.sum()).sum()
    test = backtest(df, budget, lo, hi)
    test.to_csv(os.path.join(HERE, "results", "backtest.csv"), index=False)
    sc = []
    for m in (0.5, 1, 2, 3):
        best = optimise(curves, budget * m, lo, hi)
        total = revenue_of(curves, best).sum()
        sc.append(dict(budget_rs=budget * m, revenue_rs=round(total),
                       ROAS=round(total / (budget * m), 3)))
    pd.DataFrame(sc).to_csv(os.path.join(HERE, "results", "scenarios.csv"), index=False)
    json.dump(dict(budget=budget, min_share=lo, max_share=hi, old_revenue=round(old),
                   new_revenue=round(rev.sum())),
              open(os.path.join(HERE, "results", "recommendation.json"), "w"))
    s.stack().rename("spend").to_frame().join(r.stack().rename("revenue")).round(2).to_csv(
        os.path.join(HERE, "results", "weekly.csv"))

    print(f"Recommended split of Rs. {budget:,.0f}\n")
    print(f"{'Platform':<11}{'Share':>6}{'90% range':>12}{'Budget Rs.':>13}"
          f"{'Exp. revenue':>14}{'Old share':>11}{'Last rupee':>12}")
    for n, v in out.iterrows():
        rng_ = f"{v['low_%']:.0f}-{v['high_%']:.0f}%"
        print(f"{n:<11}{v['share_%']:>5.0f}%{rng_:>12}{v.budget_rs:>13,.0f}"
              f"{v.expected_revenue_rs:>14,.0f}{v['old_share_%']:>10.1f}%{v.last_rupee:>12.2f}")
    print(f"\nExpected revenue  Rs. {rev.sum():,.0f}   (old pattern: Rs. {old:,.0f})")
    print(f"\nBack-test on October-December\n{test.to_string(index=False)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=1_000_000)
    ap.add_argument("--min-share", type=float, default=0.05)
    ap.add_argument("--max-share", type=float, default=0.40)
    a = ap.parse_args()
    main(a.budget, a.min_share, a.max_share)
