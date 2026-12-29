"""Build dashboard.html: one file that opens in any browser, also offline."""
import json
import os

import pandas as pd

from analysis import load
from generate_data import AGES, CAMPAIGNS, CITIES, DEVICES, GENDERS, HERE, PLATFORMS

GROUPS = {"Age": ("age", AGES), "City": ("city", CITIES),
          "Device": ("device", DEVICES), "Gender": ("gender", GENDERS)}
METRICS = ["impressions", "clicks", "spend", "conversions", "revenue"]


def build():
    df = load()
    months = sorted(df.month.unique())
    base = dict(platform=list(PLATFORMS), campaign=list(CAMPAIGNS), month=months)
    for c, values in base.items():
        df[c + "_i"] = df[c].map({v: i for i, v in enumerate(values)})
    cubes = {}
    for label, (col, order) in GROUPS.items():
        order = order + ["Unknown"] if (df[col] == "Unknown").any() else order
        df["g"] = df[col].map({v: i for i, v in enumerate(order)})
        t = df.groupby(["platform_i", "campaign_i", "month_i", "g"])[METRICS].sum().round()
        cubes[label] = dict(names=order, rows=t.reset_index().astype(int).to_numpy().tolist())
    rec = pd.read_csv(os.path.join(HERE, "results", "recommendation.csv"), index_col=0)
    rec = rec.loc[list(PLATFORMS)]
    bench = os.path.join(HERE, "results", "benchmark.csv")
    data = dict(base, cubes=cubes, a=rec.a.tolist(), b=rec.b.tolist(),
                old=rec["old_share_%"].tolist(),
                bench=pd.read_csv(bench)[["rows", "engine", "seconds"]].to_dict("records")
                if os.path.exists(bench) else [])
    page = open(os.path.join(HERE, "src", "dashboard_template.html"), encoding="utf-8").read()
    out = os.path.join(HERE, "dashboard.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(page.replace("/*DATA*/null", json.dumps(data, separators=(",", ":"))))
    print(f"Saved dashboard.html ({os.path.getsize(out) / 1e3:.0f} KB)")


if __name__ == "__main__":
    build()
