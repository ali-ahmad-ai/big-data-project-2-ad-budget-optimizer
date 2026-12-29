"""KPIs: CTR, CPC, CPA, conversion rate, ROAS and revenue by every dimension.

Usage:  python src/analysis.py        (reads data/ads_clean.csv)
"""
import os

import pandas as pd

from clean import CLEAN
from generate_data import HERE

METRICS = ["impressions", "clicks", "spend", "conversions", "revenue"]
DIMS = ["platform", "campaign", "age", "gender", "city", "device", "month"]


def kpis(df, by):
    """Add up first, then divide. Averaging each row's ratio would be wrong."""
    t = df.groupby(by, observed=True)[METRICS].sum()
    t["CTR_%"] = 100 * t.clicks / t.impressions
    t["CPC"] = t.spend / t.clicks
    t["CPA"] = t.spend / t.conversions
    t["CVR_%"] = 100 * t.conversions / t.clicks
    t["ROAS"] = t.revenue / t.spend
    return t


def load(path=CLEAN):
    df = pd.read_csv(path)
    df["month"] = df.date.str[:7]
    return df


if __name__ == "__main__":
    df = load()
    show = ["spend", "revenue", "CTR_%", "CPC", "CPA", "CVR_%", "ROAS"]
    for by in DIMS:
        t = kpis(df, by)
        if by != "month":
            t = t.sort_values("ROAS", ascending=False)
        t.round(4).to_csv(os.path.join(HERE, "results", f"kpi_{by}.csv"))
        if by in ("platform", "campaign"):
            v = t[show].copy()
            v[["spend", "revenue"]] /= 1e6
            print(f"KPIs by {by} (spend and revenue in Rs. million)\n"
                  f"{v.round(2).to_string()}\n")
    kpis(df, ["platform", "campaign"]).round(4).to_csv(
        os.path.join(HERE, "results", "kpi_platform_campaign.csv"))
    print("Also saved: age, gender, city, device, month, platform x campaign")
